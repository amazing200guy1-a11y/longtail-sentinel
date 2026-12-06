"""AI Agent synthesis for surviving liquid Solana pools.

Uses Gemini REST API (GEMINI_API_KEY env var, gemini-3-flash-preview with
gemini-3.1-flash-lite-preview fallback) on pools that survive the C++17
deterministic pre-filter, with a 180s cache, 60s 429 cooldown, and
deterministic fallback when no API key is configured or upstream fails.
Tracks estimated LLM tokens saved by not sending rejected/illiquid pools.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any

import httpx

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")
GEMINI_FALLBACK_MODELS = [GEMINI_MODEL, "gemini-3.1-flash-lite-preview"]
EST_TOKENS_PER_POOL = 450

_AI_CACHE: dict[str, tuple[float, list[dict[str, Any]], str]] = {}
_COOLDOWN_UNTIL: float = 0.0


def synthesize_agent_verdict(pool: dict[str, Any]) -> dict[str, Any]:
    """Deterministic fallback verdict when GEMINI_API_KEY is unset or unavailable."""
    name = pool.get("name", "Unknown Pool")
    dex = pool.get("dex", "unknown")
    reserve = float(pool.get("reserve_usd") or pool.get("reserve_in_usd") or 0.0)
    volume_24h = float(pool.get("volume_24h_usd") or 0.0)
    change_24h = float(pool.get("price_change_24h_pct") or 0.0)
    buys = int(pool.get("buys_24h") or 0)
    sells = int(pool.get("sells_24h") or 0)
    impact = float(pool.get("slippage_one_way_pct") or pool.get("est_slippage_pct") or 0.0)

    buy_ratio = (buys / max(1, buys + sells)) * 100.0
    turnover = volume_24h / max(1.0, reserve)

    if impact <= 0.35 and buy_ratio >= 52.0 and change_24h > 0:
        verdict = "EXECUTION_READY"
    elif impact <= 1.0 and turnover >= 0.25:
        verdict = "MONITOR_DEPTH"
    else:
        verdict = "HIGH_SLIPPAGE_CAUTION"

    summary = (
        f"{name} on {dex}: ${reserve:,.0f} TVL, ${volume_24h:,.0f} 24h vol "
        f"({turnover:.2f}x turnover), {buy_ratio:.0f}% buy flow, "
        f"est. {impact:.2f}% impact."
    )
    risk_flag = (
        "Healthy depth & balanced flow"
        if verdict == "EXECUTION_READY"
        else f"Elevated impact ({impact:.2f}%) or uneven order flow ({buy_ratio:.0f}% buys)"
    )

    return {
        "agent_verdict": verdict,
        "agent_summary": summary,
        "risk_flag": risk_flag,
        "ai_engine": "deterministic_fallback",
    }


def _apply_parsed_ai(
    survivors: list[dict[str, Any]],
    parsed: list[dict[str, Any]],
    engine_label: str,
) -> list[dict[str, Any]]:
    by_addr: dict[str, dict[str, Any]] = {}
    for item in parsed:
        if isinstance(item, dict):
            key = str(item.get("pool_address") or item.get("name") or "")
            if key:
                by_addr[key] = item

    out: list[dict[str, Any]] = []
    for pool in survivors:
        addr = str(pool.get("pool_address") or pool.get("address") or pool.get("name") or "")
        ai_item = by_addr.get(addr) or by_addr.get(str(pool.get("name") or ""))
        if ai_item:
            out.append(
                {
                    **pool,
                    "agent_verdict": ai_item.get("agent_verdict", "MONITOR_DEPTH"),
                    "agent_summary": ai_item.get("agent_summary", ""),
                    "risk_flag": ai_item.get("risk_flag", ""),
                    "ai_engine": engine_label,
                }
            )
        else:
            out.append({**pool, **synthesize_agent_verdict(pool)})
    return out


async def analyze_survivors_with_ai(
    survivors: list[dict[str, Any]],
    rejected: list[dict[str, Any]],
    max_ai_pools: int = 8,
) -> dict[str, Any]:
    """Run live Gemini Flash on top surviving pools and compute token savings."""
    global _COOLDOWN_UNTIL

    tokens_saved_est = len(rejected) * EST_TOKENS_PER_POOL
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    enriched: list[dict[str, Any]] = []
    llm_calls_made = 0
    ai_engine = "deterministic_fallback"
    now = time.monotonic()

    if api_key and survivors:
        target_pools = survivors[:max_ai_pools]
        compact_payload = [
            {
                "pool_address": p.get("pool_address") or p.get("address") or p.get("name", ""),
                "name": p.get("name", ""),
                "dex": p.get("dex", ""),
                "reserve_usd": round(float(p.get("reserve_usd") or p.get("reserve_in_usd") or 0.0), 2),
                "volume_24h_usd": round(float(p.get("volume_24h_usd") or 0.0), 2),
                "price_change_24h_pct": round(float(p.get("price_change_24h_pct") or 0.0), 2),
                "est_slippage_pct": round(float(p.get("slippage_one_way_pct") or p.get("est_slippage_pct") or 0.0), 3),
                "buys_24h": int(p.get("buys_24h") or 0),
                "sells_24h": int(p.get("sells_24h") or 0),
            }
            for p in target_pools
        ]

        sig_raw = "|".join(str(x["pool_address"]) for x in compact_payload)
        cache_key = hashlib.blake2b(sig_raw.encode("utf-8"), digest_size=8).hexdigest()
        cached = _AI_CACHE.get(cache_key)

        if cached and (now - cached[0]) < 180.0:
            parsed_cached = cached[1]
            ai_engine = cached[2]
            enriched = _apply_parsed_ai(survivors, parsed_cached, ai_engine)
        elif now >= _COOLDOWN_UNTIL:
            prompt = (
                "You are LongTail Sentinel, a quantitative Solana DEX execution agent. "
                "Analyze these pre-filtered liquid pools and return ONLY a JSON array (no markdown) "
                "where each object has: pool_address, agent_verdict (EXECUTION_READY | MONITOR_DEPTH | "
                "HIGH_SLIPPAGE_CAUTION), agent_summary (max 18 words referencing exact TVL/slippage), "
                "risk_flag (max 10 words).\n"
                f"Pools: {json.dumps(compact_payload)}"
            )

            seen_models: list[str] = []
            for m in GEMINI_FALLBACK_MODELS:
                if m not in seen_models:
                    seen_models.append(m)

            async with httpx.AsyncClient(timeout=12.0) as client:
                for model_name in seen_models:
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/"
                        f"{model_name}:generateContent?key={api_key}"
                    )
                    try:
                        resp = await client.post(
                            url,
                            json={
                                "contents": [{"parts": [{"text": prompt}]}],
                                "generationConfig": {
                                    "temperature": 0.2,
                                    "responseMimeType": "application/json",
                                },
                            },
                        )
                        if resp.status_code == 429:
                            _COOLDOWN_UNTIL = now + 60.0
                            continue
                        if resp.status_code == 200:
                            data = resp.json()
                            text = (
                                data.get("candidates", [{}])[0]
                                .get("content", {})
                                .get("parts", [{}])[0]
                                .get("text", "[]")
                            )
                            parsed = json.loads(text)
                            if isinstance(parsed, list):
                                llm_calls_made = 1
                                ai_engine = f"gemini:{model_name}"
                                _AI_CACHE[cache_key] = (now, parsed, ai_engine)
                                enriched = _apply_parsed_ai(survivors, parsed, ai_engine)
                                break
                    except Exception:
                        continue

    if not enriched:
        for pool in survivors:
            enriched.append({**pool, **synthesize_agent_verdict(pool)})

    return {
        "survivors": enriched,
        "llm_calls_made": llm_calls_made,
        "llm_tokens_saved_est": tokens_saved_est,
        "ai_engine": ai_engine,
    }

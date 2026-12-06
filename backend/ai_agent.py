"""AI Agent synthesis for surviving liquid Solana pools.

Uses Gemini REST API (GEMINI_API_KEY env var, gemini-2.5-flash) on pools that
survive the C++17 deterministic pre-filter, with a deterministic fallback when
no API key is configured or the upstream call fails. Tracks estimated LLM
tokens saved by not sending rejected/illiquid pools to the model.
"""

from __future__ import annotations

import json
import os
from typing import Any

import httpx

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
EST_TOKENS_PER_POOL = 450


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
    turnover = (volume_24h / max(1.0, reserve))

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


async def analyze_survivors_with_ai(
    survivors: list[dict[str, Any]],
    rejected: list[dict[str, Any]],
    max_ai_pools: int = 8,
) -> dict[str, Any]:
    """Run Gemini 2.5 Flash on top surviving pools and compute token savings."""
    tokens_saved_est = len(rejected) * EST_TOKENS_PER_POOL
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    enriched: list[dict[str, Any]] = []
    llm_calls_made = 0
    ai_engine = "deterministic_fallback"

    if api_key and survivors:
        target_pools = survivors[:max_ai_pools]
        compact_payload = [
            {
                "pool_address": p.get("pool_address", ""),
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

        prompt = (
            "You are LongTail Sentinel, a quantitative Solana DEX execution agent. "
            "Analyze these pre-filtered liquid pools and return a JSON array (no markdown) "
            "where each object has: pool_address, agent_verdict (EXECUTION_READY | MONITOR_DEPTH | "
            "HIGH_SLIPPAGE_CAUTION), agent_summary (max 18 words), risk_flag (max 10 words).\n"
            f"Pools: {json.dumps(compact_payload)}"
        )

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{GEMINI_MODEL}:generateContent?key={api_key}"
        )
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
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
                    by_addr = {
                        str(item.get("pool_address", "")): item
                        for item in parsed
                        if isinstance(item, dict)
                    }
                    llm_calls_made = 1
                    ai_engine = f"gemini:{GEMINI_MODEL}"
                    for pool in survivors:
                        addr = str(pool.get("pool_address", ""))
                        ai_item = by_addr.get(addr)
                        if ai_item:
                            merged = {
                                **pool,
                                "agent_verdict": ai_item.get("agent_verdict", "MONITOR_DEPTH"),
                                "agent_summary": ai_item.get("agent_summary", ""),
                                "risk_flag": ai_item.get("risk_flag", ""),
                                "ai_engine": ai_engine,
                            }
                        else:
                            merged = {**pool, **synthesize_agent_verdict(pool)}
                        enriched.append(merged)
        except Exception:
            enriched = []

    if not enriched:
        for pool in survivors:
            enriched.append({**pool, **synthesize_agent_verdict(pool)})

    return {
        "survivors": enriched,
        "llm_calls_made": llm_calls_made,
        "llm_tokens_saved_est": tokens_saved_est,
        "ai_engine": ai_engine,
    }

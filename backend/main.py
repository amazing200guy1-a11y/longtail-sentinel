"""LongTail Sentinel FastAPI Server: Deterministic Pre-Filter + CoinGecko 51M+ Solana Pools."""

from __future__ import annotations

from contextlib import asynccontextmanager
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.ai_agent import analyze_survivors_with_ai, synthesize_agent_verdict
from backend.autonomous_loop import sentinel
from backend.coingecko_client import (
    fetch_solana_pools,
    fetch_token_pools,
    fetch_tokenized_and_major_markets,
)
from backend.cpp_bridge import filter_pools_fast

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_HTML = ROOT_DIR / "frontend" / "index.html"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    sentinel.start()
    try:
        yield
    finally:
        await sentinel.stop()


app = FastAPI(
    title="LongTail Sentinel API",
    description="Deterministic Pre-Filter + AI Agent for CoinGecko's 51M+ Solana Long-Tail Tokens",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
async def serve_home() -> FileResponse:
    return FileResponse(FRONTEND_HTML)


@app.get("/api/health")
async def health() -> dict[str, object]:
    return {
        "status": "ok",
        "service": "longtail-sentinel",
        "tracks": ["AI Agents", "Trading & Financial Markets"],
        "data_provider": "CoinGecko Analyst API (51M+ on-chain tokens)",
    }


@app.get("/api/scan/solana")
async def scan_solana(
    kind: str = Query("trending", pattern="^(trending|new)$"),
    trade_size_usd: float = Query(500.0, gt=0, le=100000),
) -> dict[str, object]:
    try:
        pools = await fetch_solana_pools(kind=kind, limit=20)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"CoinGecko API error: {exc}") from exc

    filtered = filter_pools_fast(pools, trade_size_usd=trade_size_usd)
    ai_res = await analyze_survivors_with_ai(filtered["survivors"], filtered["rejected"])
    filtered["survivors"] = ai_res["survivors"]
    filtered["rejected"] = [{**p, **synthesize_agent_verdict(p)} for p in filtered["rejected"]]
    filtered["llm_calls_made"] = ai_res["llm_calls_made"]
    filtered["llm_tokens_saved_est"] = ai_res["llm_tokens_saved_est"]
    filtered["ai_engine"] = ai_res["ai_engine"]
    return filtered


@app.get("/api/token/{token_address}")
async def inspect_token(
    token_address: str,
    trade_size_usd: float = Query(500.0, gt=0, le=100000),
) -> dict[str, object]:
    try:
        pools = await fetch_token_pools(token_address)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"CoinGecko token lookup failed: {exc}") from exc
    if not pools:
        raise HTTPException(status_code=404, detail="No Solana pools found for token address.")
    filtered = filter_pools_fast(pools, trade_size_usd=trade_size_usd)
    ai_res = await analyze_survivors_with_ai(filtered["survivors"], filtered["rejected"])
    filtered["survivors"] = ai_res["survivors"]
    filtered["rejected"] = [{**p, **synthesize_agent_verdict(p)} for p in filtered["rejected"]]
    filtered["llm_calls_made"] = ai_res["llm_calls_made"]
    filtered["llm_tokens_saved_est"] = ai_res["llm_tokens_saved_est"]
    filtered["ai_engine"] = ai_res["ai_engine"]
    return filtered


@app.get("/api/tokenized-stocks")
async def tokenized_stocks() -> dict[str, object]:
    try:
        items = await fetch_tokenized_and_major_markets()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"CoinGecko markets error: {exc}") from exc
    return {"count": len(items), "assets": items}


@app.get("/api/jupiter/quote")
async def jupiter_quote(
    output_mint: str = Query(..., min_length=32),
    input_mint: str = Query("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"),
    amount: int = Query(100_000_000, gt=0),
    slippage_bps: int = Query(50, ge=1, le=1000),
) -> dict[str, object]:
    """Fetch a live Solana swap route quote from Jupiter Swap API v1."""
    urls = [
        "https://lite-api.jup.ag/swap/v1/quote",
        "https://api.jup.ag/swap/v1/quote",
    ]
    params = {
        "inputMint": input_mint,
        "outputMint": output_mint,
        "amount": str(amount),
        "slippageBps": str(slippage_bps),
    }
    try:
        data = None
        last_status = None
        async with httpx.AsyncClient(timeout=10.0) as client:
            for url in urls:
                for _attempt in range(2):
                    resp = await client.get(url, params=params)
                    last_status = resp.status_code
                    if resp.status_code == 200:
                        data = resp.json()
                        break
                if data is not None:
                    break
        if data is None:
            raise HTTPException(
                status_code=502,
                detail=f"Jupiter quote unavailable ({last_status})",
            )
        return {
            "input_mint": input_mint,
            "output_mint": output_mint,
            "in_amount": data.get("inAmount"),
            "out_amount": data.get("outAmount"),
            "price_impact_pct": data.get("priceImpactPct"),
            "route_plan_steps": len(data.get("routePlan") or []),
            "context_slot": data.get("contextSlot"),
            "slippage_bps": slippage_bps,
            "priority_fee_mode": "dynamic_auto",
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Jupiter quote error: {exc}") from exc


@app.get("/api/benchmark/filter")
async def benchmark_filter(pool_count: int = Query(5000, ge=100, le=20000)) -> dict[str, object]:
    """Benchmark C++17 batch pre-filter vs naive Python loop on synthetic pools."""
    synthetic = [
        {
            "pool_address": f"pool_{i}",
            "name": f"TOKEN_{i}/SOL",
            "dex": "raydium" if i % 2 == 0 else "orca",
            "reserve_usd": float((i % 100) * 400 + 500),
            "volume_24h_usd": float((i % 80) * 600 + 500),
            "fdv_usd": float((i % 100) * 2000 + 50000),
            "buys_24h": 50 + (i % 120),
            "sells_24h": 40 + (i % 100),
            "price_change_24h_pct": float((i % 30) - 10),
        }
        for i in range(pool_count)
    ]

    cpp_res = filter_pools_fast(synthetic, trade_size_usd=500.0)

    t0 = time.perf_counter()
    py_survivors = 0
    for p in synthetic:
        res = float(p["reserve_usd"])
        vol = float(p["volume_24h_usd"])
        if res >= 10000.0 and (500.0 / max(1.0, res * 0.5 + 500.0)) * 100.0 <= 5.0 and vol >= 0:
            py_survivors += 1
    py_elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "pool_count": pool_count,
        "engine": cpp_res["engine"],
        "cpp_elapsed_ms": cpp_res["filter_elapsed_ms"],
        "cpp_elapsed_us": cpp_res["filter_elapsed_us"],
        "python_loop_ms": round(py_elapsed_ms, 3),
        "survivors_count": cpp_res["survivors_count"],
        "rejected_count": cpp_res["rejected_count"],
        "compute_saved_pct": cpp_res["compute_saved_pct"],
    }


@app.get("/api/autonomous/status")
async def autonomous_status() -> dict[str, object]:
    return sentinel.get_status()


@app.post("/api/autonomous/pause")
async def autonomous_pause() -> dict[str, object]:
    sentinel.pause()
    return sentinel.get_status()


@app.post("/api/autonomous/resume")
async def autonomous_resume() -> dict[str, object]:
    sentinel.resume()
    return sentinel.get_status()


@app.post("/api/autonomous/trigger")
async def autonomous_trigger() -> dict[str, object]:
    try:
        entry = await sentinel.run_cycle_once()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Autonomous cycle failed: {exc}") from exc
    return {"entry": entry, "status": sentinel.get_status()}

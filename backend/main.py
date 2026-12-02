"""LongTail Sentinel FastAPI Server: Deterministic Pre-Filter + CoinGecko 51M+ Solana Pools."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.ai_agent import synthesize_agent_verdict
from backend.coingecko_client import (
    fetch_solana_pools,
    fetch_token_pools,
    fetch_tokenized_and_major_markets,
)
from backend.deterministic_filter import run_deterministic_pre_filter

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_HTML = ROOT_DIR / "frontend" / "index.html"

app = FastAPI(
    title="LongTail Sentinel API",
    description="Deterministic Pre-Filter + AI Agent for CoinGecko's 51M+ Solana Long-Tail Tokens",
    version="1.0.0",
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

    filtered = run_deterministic_pre_filter(pools, trade_size_usd=trade_size_usd)
    filtered["survivors"] = [synthesize_agent_verdict(p) for p in filtered["survivors"]]
    filtered["rejected"] = [synthesize_agent_verdict(p) for p in filtered["rejected"]]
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
    filtered = run_deterministic_pre_filter(pools, trade_size_usd=trade_size_usd)
    filtered["survivors"] = [synthesize_agent_verdict(p) for p in filtered["survivors"]]
    filtered["rejected"] = [synthesize_agent_verdict(p) for p in filtered["rejected"]]
    return filtered


@app.get("/api/tokenized-stocks")
async def tokenized_stocks() -> dict[str, object]:
    try:
        items = await fetch_tokenized_and_major_markets()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"CoinGecko markets error: {exc}") from exc
    return {"count": len(items), "assets": items}

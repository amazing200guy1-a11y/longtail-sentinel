"""CoinGecko Analyst / Pro API client for Solana 51M+ on-chain pools & tokenized assets."""

from __future__ import annotations

import os
from typing import Any

import httpx

COINGECKO_BASE = "https://pro-api.coingecko.com/api/v3"
COINGECKO_API_KEY = os.getenv("COINGECKO_API_KEY", "")


def _headers() -> dict[str, str]:
    key = os.getenv("COINGECKO_API_KEY", COINGECKO_API_KEY)
    return {"x-cg-pro-api-key": key} if key else {}


def normalize_pool(item: dict[str, Any]) -> dict[str, Any]:
    """Normalize a CoinGecko Onchain pool object into a flat numeric dict."""
    attrs = item.get("attributes", {})
    vol_obj = attrs.get("volume_usd", {}) or {}
    pc_obj = attrs.get("price_change_percentage", {}) or {}
    rels = item.get("relationships", {}) or {}
    dex_id = (rels.get("dex", {}).get("data", {}) or {}).get("id", "solana-dex")
    base_id = (rels.get("base_token", {}).get("data", {}) or {}).get("id", "")
    base_addr = base_id.replace("solana_", "") if base_id else ""

    return {
        "pool_id": item.get("id", ""),
        "address": attrs.get("address", ""),
        "base_token_address": base_addr,
        "name": attrs.get("name", "UNKNOWN"),
        "dex": dex_id,
        "price_usd": float(attrs.get("base_token_price_usd") or 0.0),
        "fdv_usd": float(attrs.get("fdv_usd") or 0.0),
        "reserve_usd": float(attrs.get("reserve_in_usd") or 0.0),
        "volume_24h_usd": float(vol_obj.get("h24") or 0.0),
        "price_change_24h_pct": float(pc_obj.get("h24") or 0.0),
    }


async def fetch_solana_pools(kind: str = "trending", limit: int = 20) -> list[dict[str, Any]]:
    """Fetch trending or newly created Solana pools via CoinGecko Analyst API."""
    endpoint = "trending_pools" if kind == "trending" else "new_pools"
    url = f"{COINGECKO_BASE}/onchain/networks/solana/{endpoint}"
    async with httpx.AsyncClient(timeout=12.0) as client:
        r = await client.get(url, headers=_headers())
        r.raise_for_status()
        raw = r.json().get("data", [])[:limit]
        return [normalize_pool(item) for item in raw]


async def fetch_token_pools(token_address: str) -> list[dict[str, Any]]:
    """Fetch all Solana DEX pools for any specific token mint address."""
    url = f"{COINGECKO_BASE}/onchain/networks/solana/tokens/{token_address.strip()}/pools"
    async with httpx.AsyncClient(timeout=12.0) as client:
        r = await client.get(url, headers=_headers())
        r.raise_for_status()
        raw = r.json().get("data", [])[:10]
        return [normalize_pool(item) for item in raw]


async def fetch_tokenized_and_major_markets() -> list[dict[str, Any]]:
    """Fetch major coins & tokenized RWA/stock benchmarks from CoinGecko /coins/markets."""
    url = f"{COINGECKO_BASE}/coins/markets"
    params = {
        "vs_currency": "usd",
        "ids": "solana,bitcoin,ethereum,ondo-finance,jupiter-exchange-solana,raydium",
        "order": "market_cap_desc",
    }
    async with httpx.AsyncClient(timeout=12.0) as client:
        r = await client.get(url, headers=_headers(), params=params)
        r.raise_for_status()
        return [
            {
                "id": c.get("id"),
                "symbol": str(c.get("symbol", "")).upper(),
                "name": c.get("name"),
                "price_usd": float(c.get("current_price") or 0.0),
                "market_cap_usd": float(c.get("market_cap") or 0.0),
                "volume_24h_usd": float(c.get("total_volume") or 0.0),
                "change_24h_pct": float(c.get("price_change_percentage_24h") or 0.0),
            }
            for c in r.json()
        ]

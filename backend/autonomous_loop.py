"""Autonomous Sentinel Daemon: continuous Sense -> C++17 Filter -> AI -> Jupiter Verify loop."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime, timezone
import os
from typing import Any

import httpx

from backend.ai_agent import analyze_survivors_with_ai
from backend.coingecko_client import fetch_solana_pools
from backend.cpp_bridge import filter_pools_fast

DEFAULT_INTERVAL_SEC = int(os.getenv("SENTINEL_INTERVAL_SEC", "60"))
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


class AutonomousSentinel:
    """Background autonomous loop that continuously monitors Solana pools."""

    def __init__(self, interval_sec: int = DEFAULT_INTERVAL_SEC) -> None:
        self.interval_sec = max(15, interval_sec)
        self.running = True
        self.cycle_count = 0
        self.total_tokens_saved = 0
        self.last_error: str | None = None
        self.ledger: deque[dict[str, Any]] = deque(maxlen=25)
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    def pause(self) -> None:
        self.running = False

    def resume(self) -> None:
        self.running = True

    async def run_cycle_once(self) -> dict[str, Any]:
        """Execute one full Sense -> Filter -> Reason -> Verify -> Log cycle."""
        self.cycle_count += 1
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        pools = await fetch_solana_pools(kind="trending", limit=20)
        filtered = filter_pools_fast(pools, trade_size_usd=500.0)
        ai_res = await analyze_survivors_with_ai(
            filtered["survivors"], filtered["rejected"]
        )

        survivors = ai_res["survivors"]
        tokens_saved = int(ai_res.get("llm_tokens_saved_est", 0))
        self.total_tokens_saved += tokens_saved

        top_pool = None
        for p in survivors:
            if p.get("agent_verdict") == "EXECUTION_READY":
                top_pool = p
                break
        if top_pool is None and survivors:
            top_pool = survivors[0]

        jupiter_steps = None
        if top_pool and top_pool.get("base_token_address"):
            jupiter_steps = await self._verify_jupiter_route(
                str(top_pool["base_token_address"])
            )

        entry = {
            "cycle": self.cycle_count,
            "timestamp": ts,
            "pools_scanned": filtered["total_scanned"],
            "survivors_count": filtered["survivors_count"],
            "compute_saved_pct": filtered["compute_saved_pct"],
            "tokens_saved": tokens_saved,
            "engine": filtered["engine"],
            "ai_engine": ai_res["ai_engine"],
            "top_pool": top_pool.get("name") if top_pool else "None",
            "top_verdict": top_pool.get("agent_verdict") if top_pool else "NO_SURVIVORS",
            "jupiter_route_steps": jupiter_steps,
        }
        self.ledger.appendleft(entry)
        self.last_error = None
        return entry

    async def _verify_jupiter_route(self, output_mint: str) -> int | None:
        urls = [
            "https://lite-api.jup.ag/swap/v1/quote",
            "https://api.jup.ag/swap/v1/quote",
        ]
        params = {
            "inputMint": USDC_MINT,
            "outputMint": output_mint,
            "amount": "100000000",
            "slippageBps": "50",
        }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                for url in urls:
                    for _attempt in range(2):
                        resp = await client.get(url, params=params)
                        if resp.status_code == 200:
                            data = resp.json()
                            return len(data.get("routePlan") or [])
        except Exception:
            pass
        return None

    async def _run_loop(self) -> None:
        while True:
            if self.running:
                try:
                    await self.run_cycle_once()
                except Exception as exc:
                    self.last_error = str(exc)
            await asyncio.sleep(self.interval_sec)

    def get_status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "interval_sec": self.interval_sec,
            "cycle_count": self.cycle_count,
            "total_tokens_saved": self.total_tokens_saved,
            "last_error": self.last_error,
            "ledger": list(self.ledger),
        }


sentinel = AutonomousSentinel()

"""Stage 1: Sub-millisecond deterministic liquidity & wash-trading pre-filter.

Eliminates thin-liquidity traps & wash-traded pools BEFORE any LLM tokens are spent.
"""

from __future__ import annotations

import time
from typing import Any


def score_pool_deterministic(pool: dict[str, Any], trade_size_usd: float = 500.0) -> dict[str, Any]:
    """Compute real exitable liquidity, slippage impact, and wash-trade risk in O(1)."""
    reserve = max(0.0, float(pool.get("reserve_usd", 0.0)))
    vol = max(0.0, float(pool.get("volume_24h_usd", 0.0)))
    fdv = max(0.0, float(pool.get("fdv_usd", 0.0)))

    # Constant-product AMM price impact for trade_size against half-pool quote depth
    half_depth = max(1.0, reserve * 0.5)
    slippage_one_way_pct = (trade_size_usd / (half_depth + trade_size_usd)) * 100.0
    round_trip_loss_pct = min(99.0, slippage_one_way_pct * 1.95)
    exitable_usd = round(trade_size_usd * (1.0 - round_trip_loss_pct / 100.0), 2)

    vol_to_liq = round(vol / max(1.0, reserve), 2)
    fdv_to_liq = round(fdv / max(1.0, reserve), 2) if fdv > 0 else 0.0

    flags: list[str] = []
    passed = True
    if reserve < 10_000.0:
        flags.append("THIN_LIQUIDITY (<$10k)")
        passed = False
    if slippage_one_way_pct > 5.0:
        flags.append(f"HIGH_SLIPPAGE ({slippage_one_way_pct:.1f}%)")
        passed = False
    if vol_to_liq > 35.0 and reserve < 50_000.0:
        flags.append(f"WASH_VOLUME_RISK ({vol_to_liq:.1f}x)")
        passed = False
    if fdv_to_liq > 150.0 and reserve < 25_000.0:
        flags.append("FAKE_FDV_TRAP")
        passed = False

    if not flags:
        flags.append("HEALTHY_DEPTH")

    health_score = max(
        0,
        min(
            100,
            int(
                100
                - min(50, slippage_one_way_pct * 5.0)
                - (25 if vol_to_liq > 35.0 else 0)
                - (35 if reserve < 10_000.0 else 0)
            ),
        ),
    )

    return {
        **pool,
        "trade_size_usd": trade_size_usd,
        "slippage_one_way_pct": round(slippage_one_way_pct, 2),
        "exitable_usd": exitable_usd,
        "vol_to_liq_ratio": vol_to_liq,
        "fdv_to_liq_ratio": fdv_to_liq,
        "health_score": health_score,
        "passed_filter": passed,
        "flags": flags,
    }


def run_deterministic_pre_filter(
    pools: list[dict[str, Any]],
    trade_size_usd: float = 500.0,
) -> dict[str, Any]:
    """Filter all pools deterministically and measure exact LLM compute saved."""
    t0 = time.perf_counter()
    scored = [score_pool_deterministic(p, trade_size_usd=trade_size_usd) for p in pools]
    survivors = sorted(
        [s for s in scored if s["passed_filter"]],
        key=lambda x: (x["health_score"], x["reserve_usd"]),
        reverse=True,
    )
    rejected = [s for s in scored if not s["passed_filter"]]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    total = len(scored)
    compute_saved_pct = round(((total - len(survivors)) / max(1, total)) * 100.0, 1)
    return {
        "total_scanned": total,
        "survivors_count": len(survivors),
        "rejected_count": len(rejected),
        "compute_saved_pct": compute_saved_pct,
        "filter_elapsed_ms": elapsed_ms,
        "survivors": survivors,
        "rejected": rejected,
    }

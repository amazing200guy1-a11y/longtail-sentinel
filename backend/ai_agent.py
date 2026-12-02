"""Stage 2: Targeted AI Agent reasoning ONLY on pools that pass Stage 1."""

from __future__ import annotations

from typing import Any


def synthesize_agent_verdict(pool: dict[str, Any]) -> dict[str, Any]:
    """Produce concise, actionable trading intelligence for a surviving pool."""
    score = pool.get("health_score", 0)
    slip = pool.get("slippage_one_way_pct", 0.0)
    exitable = pool.get("exitable_usd", 0.0)
    trade_sz = pool.get("trade_size_usd", 500.0)
    chg = pool.get("price_change_24h_pct", 0.0)

    if not pool.get("passed_filter", False):
        verdict = "BLOCKED"
        summary = (
            f"Blocked by deterministic gate ({', '.join(pool.get('flags', []))}). "
            f"A ${trade_sz:.0f} buy would only exit ${exitable:.2f} ({slip:.1f}% impact)."
        )
    elif score >= 85:
        verdict = "HIGH_CONVICTION"
        summary = (
            f"Clean depth (${pool['reserve_usd']:,.0f} reserve, {slip:.2f}% impact). "
            f"24h momentum {chg:+.1f}% with organic volume-to-liquidity ({pool['vol_to_liq_ratio']}x)."
        )
    else:
        verdict = "CAUTIOUS_OK"
        summary = (
            f"Passed liquidity floor (${pool['reserve_usd']:,.0f} reserve, ${exitable:.2f} exitable on ${trade_sz:.0f}). "
            f"Size conservatively due to {slip:.2f}% slippage."
        )

    return {
        **pool,
        "agent_verdict": verdict,
        "agent_summary": summary,
    }

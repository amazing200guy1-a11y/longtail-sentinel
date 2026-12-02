"""Pytest suite for LongTail Sentinel deterministic pre-filter, compute savings & FastAPI routes."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.ai_agent import synthesize_agent_verdict
from backend.deterministic_filter import run_deterministic_pre_filter
from backend.main import app

client = TestClient(app)


def test_deterministic_filter_blocks_thin_and_wash_traps_saving_compute() -> None:
    pools = [
        {"name": "BONK / SOL", "reserve_usd": 450_000.0, "volume_24h_usd": 920_000.0, "fdv_usd": 1_200_000.0, "price_change_24h_pct": 12.4},
        {"name": "RUG / SOL", "reserve_usd": 1_800.0, "volume_24h_usd": 120_000.0, "fdv_usd": 5_000_000.0, "price_change_24h_pct": 400.0},
        {"name": "MICRO / SOL", "reserve_usd": 4_200.0, "volume_24h_usd": 8_000.0, "fdv_usd": 90_000.0, "price_change_24h_pct": -15.0},
    ]
    res = run_deterministic_pre_filter(pools, trade_size_usd=500.0)
    assert res["total_scanned"] == 3
    assert res["survivors_count"] == 1
    assert res["rejected_count"] == 2
    assert res["compute_saved_pct"] > 60.0

    verdict_ok = synthesize_agent_verdict(res["survivors"][0])
    assert verdict_ok["agent_verdict"] == "HIGH_CONVICTION"
    verdict_bad = synthesize_agent_verdict(res["rejected"][0])
    assert verdict_bad["agent_verdict"] == "BLOCKED"


def test_health_and_home_routes() -> None:
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "LongTail Sentinel" in r_home.text

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

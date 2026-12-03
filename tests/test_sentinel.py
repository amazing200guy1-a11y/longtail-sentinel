"""Tests for LongTail Sentinel C++17 bridge, AI agent fallback, and FastAPI routes."""

from fastapi.testclient import TestClient

from backend.cpp_bridge import filter_pools_fast
from backend.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "AI Agents" in body["tracks"]


def test_cpp_bridge_filters_illiquid_pools() -> None:
    pools = [
        {
            "pool_address": "liquid_1",
            "name": "SOL / USDC",
            "dex": "raydium",
            "reserve_usd": 250000.0,
            "volume_24h_usd": 90000.0,
            "fdv_usd": 1000000.0,
            "buys_24h": 120,
            "sells_24h": 80,
            "price_change_24h_pct": 4.5,
        },
        {
            "pool_address": "illiquid_1",
            "name": "RUG / SOL",
            "dex": "pump",
            "reserve_usd": 1200.0,
            "volume_24h_usd": 300.0,
            "fdv_usd": 500000.0,
            "buys_24h": 5,
            "sells_24h": 2,
            "price_change_24h_pct": -15.0,
        },
    ]
    res = filter_pools_fast(pools, trade_size_usd=500.0)
    assert res["total_scanned"] == 2
    assert res["survivors_count"] == 1
    assert res["rejected_count"] == 1
    assert res["compute_saved_pct"] == 50.0


def test_benchmark_endpoint() -> None:
    resp = client.get("/api/benchmark/filter?pool_count=200")
    assert resp.status_code == 200
    body = resp.json()
    assert body["pool_count"] == 200
    assert body["survivors_count"] + body["rejected_count"] == 200


def test_autonomous_status_and_pause_resume() -> None:
    resp = client.get("/api/autonomous/status")
    assert resp.status_code == 200
    assert "running" in resp.json()

    paused = client.post("/api/autonomous/pause")
    assert paused.status_code == 200
    assert paused.json()["running"] is False

    resumed = client.post("/api/autonomous/resume")
    assert resumed.status_code == 200
    assert resumed.json()["running"] is True

"""ctypes bridge to compiled C++17 pool_filter shared library (with clean Python fallback)."""

from __future__ import annotations

import ctypes
import os
import time
from pathlib import Path
from typing import Any

from backend.deterministic_filter import score_pool_deterministic

CPP_DIR = Path(__file__).resolve().parent.parent / "cpp_filter"
LIB_NAME = "pool_filter.dll" if os.name == "nt" else "libpool_filter.so"
LIB_PATH = CPP_DIR / LIB_NAME


class PoolInputC(ctypes.Structure):
    _fields_ = [
        ("reserve_usd", ctypes.c_double),
        ("volume_24h_usd", ctypes.c_double),
        ("fdv_usd", ctypes.c_double),
        ("trade_size_usd", ctypes.c_double),
    ]


class PoolVerdictC(ctypes.Structure):
    _fields_ = [
        ("slippage_one_way_pct", ctypes.c_double),
        ("exitable_usd", ctypes.c_double),
        ("vol_to_liq_ratio", ctypes.c_double),
        ("fdv_to_liq_ratio", ctypes.c_double),
        ("health_score", ctypes.c_int32),
        ("passed_filter", ctypes.c_int32),
        ("flag_bits", ctypes.c_int32),
    ]


def _load_lib():
    if LIB_PATH.exists():
        lib = ctypes.CDLL(str(LIB_PATH))
        lib.score_pools_batch.argtypes = [
            ctypes.POINTER(PoolInputC),
            ctypes.POINTER(PoolVerdictC),
            ctypes.c_int32,
        ]
        lib.score_pools_batch.restype = ctypes.c_double
        return lib
    return None


_CPP_LIB = _load_lib()


def filter_pools_fast(pools: list[dict[str, Any]], trade_size_usd: float = 500.0) -> dict[str, Any]:
    """Run C++17 batch scoring when compiled; otherwise fallback cleanly to Python."""
    n = len(pools)
    if _CPP_LIB is not None and n > 0:
        in_arr = (PoolInputC * n)()
        out_arr = (PoolVerdictC * n)()
        for i, p in enumerate(pools):
            in_arr[i] = PoolInputC(
                reserve_usd=float(p.get("reserve_usd", 0.0)),
                volume_24h_usd=float(p.get("volume_24h_usd", 0.0)),
                fdv_usd=float(p.get("fdv_usd", 0.0)),
                trade_size_usd=float(trade_size_usd),
            )
        elapsed_us = float(_CPP_LIB.score_pools_batch(in_arr, out_arr, n))
        scored = []
        for i, p in enumerate(pools):
            v = out_arr[i]
            flags = []
            if v.flag_bits & 1:
                flags.append("THIN_LIQUIDITY (<$10k)")
            if v.flag_bits & 2:
                flags.append(f"HIGH_SLIPPAGE ({v.slippage_one_way_pct:.1f}%)")
            if v.flag_bits & 4:
                flags.append(f"WASH_VOLUME_RISK ({v.vol_to_liq_ratio:.1f}x)")
            if v.flag_bits & 8:
                flags.append("FAKE_FDV_TRAP")
            if not flags:
                flags.append("HEALTHY_DEPTH")
            scored.append({
                **p,
                "trade_size_usd": trade_size_usd,
                "slippage_one_way_pct": v.slippage_one_way_pct,
                "exitable_usd": v.exitable_usd,
                "vol_to_liq_ratio": v.vol_to_liq_ratio,
                "fdv_to_liq_ratio": v.fdv_to_liq_ratio,
                "health_score": int(v.health_score),
                "passed_filter": bool(v.passed_filter),
                "flags": flags,
            })
        engine = "cpp17_native"
    else:
        t0 = time.perf_counter()
        scored = [score_pool_deterministic(p, trade_size_usd=trade_size_usd) for p in pools]
        elapsed_us = (time.perf_counter() - t0) * 1_000_000.0
        engine = "python_fallback"

    survivors = sorted(
        [s for s in scored if s["passed_filter"]],
        key=lambda x: (x["health_score"], x["reserve_usd"]),
        reverse=True,
    )
    rejected = [s for s in scored if not s["passed_filter"]]
    compute_saved_pct = round(((n - len(survivors)) / max(1, n)) * 100.0, 1)
    return {
        "engine": engine,
        "total_scanned": n,
        "survivors_count": len(survivors),
        "rejected_count": len(rejected),
        "compute_saved_pct": compute_saved_pct,
        "filter_elapsed_ms": round(elapsed_us / 1000.0, 4),
        "filter_elapsed_us": round(elapsed_us, 2),
        "survivors": survivors,
        "rejected": rejected,
    }

# LongTail Sentinel

**C++17 Deterministic Pre-Filter + Gemini AI Agent for CoinGecko's 51M+ Solana Pools**

Built for the **Long Tail Solana Hackathon** (CoinGecko API + Superteam) targeting **AI Agents** and **Trading & Financial Markets**.

## Architecture

1. **C++17 Fast Pool Filter Kernel (`cpp_filter/pool_filter.cpp` + `backend/cpp_bridge.py`):**
   - Compiled with `g++ -O3 -std=c++17 -shared -fPIC` into `libpool_filter.so` and loaded via Python `ctypes`.
   - Scores thousands of CoinGecko Solana pools in microseconds, pruning illiquid/high-slippage pools before any LLM call.
2. **Gemini AI Agent (`backend/ai_agent.py`):**
   - Runs `gemini-2.5-flash` (when `GEMINI_API_KEY` is set, with deterministic fallback) only on surviving liquid pools.
   - Tracks `llm_tokens_saved_est` and `compute_saved_pct`.
3. **Jupiter v6 Live Quote + Tokenized Stocks (`backend/main.py`):**
   - `GET /api/jupiter/quote` fetches live Solana swap routes.
   - `GET /api/tokenized-stocks` surfaces CoinGecko RWA / tokenized equities & majors.
   - `GET /api/benchmark/filter` benchmarks C++17 batch filtering vs Python loop.

## Run Locally

```bash
pip install -r requirements.txt
pytest -v
uvicorn backend.main:app --reload
```

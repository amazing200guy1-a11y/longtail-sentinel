# LongTail Sentinel

> **Cut AI agent LLM costs by 70–90% on Solana:** A compiled **C++17 pre-filter** prunes illiquid & high-slippage pools in microseconds *before* **Gemini AI** reasons and **Jupiter v6** verifies live swap routes.

Built for the **Long Tail Solana Hackathon** (CoinGecko API + Superteam) — **AI Agents** & **Trading & Financial Markets**.

---

## How It Works (Autonomous Loop)

```mermaid
flowchart LR
    A["1. Sense\nCoinGecko 51M+ Solana Pools"] --> B["2. C++17 Pre-Filter (g++ -O3)\nPrunes Illiquid / High-Slippage Pools"]
    B -->|"70-90% Rejected (0 LLM Tokens)"| C["Compute Saved Ledger"]
    B -->|"Liquid Survivors Only"| D["3. Gemini 2.5 Flash\nTrading Thesis & Risk Flags"]
    D --> E["4. Jupiter v6 Quote\nVerify Live On-Chain Route"]
    E --> F["5. Live Decision Ledger\nRepeats Autonomously Every 60s"]
```

---

## Key Features

1. **Autonomous Sentinel Loop (`backend/autonomous_loop.py`)**: Runs continuously in the background (`Sense → C++17 Filter → Gemini AI → Jupiter v6 Verify → Decision Ledger`) with Pause/Resume/Trigger controls.
2. **C++17 Fast Pool Filter Kernel (`cpp_filter/pool_filter.cpp`)**: Compiled with `g++ -O3 -std=c++17` into `libpool_filter.so` and loaded via Python `ctypes` for microsecond batch scoring.
3. **Gemini AI Agent (`backend/ai_agent.py`)**: Evaluates only surviving liquid pools (`gemini-2.5-flash` with deterministic fallback) and tracks `llm_tokens_saved_est`.
4. **3-Tab Gunmetal Titanium UI (`frontend/index.html`)**:
   - **AI Pool Scanner** + **Live Decision Ledger** + **Get Jupiter Quote**
   - **Tokenized Stocks & Majors** (CoinGecko RWA/equities)
   - **C++17 Compute-Savings Lab** (`5,000`-pool live benchmark)

---

## Run Locally

```bash
pip install -r requirements.txt
pytest -v
uvicorn backend.main:app --reload
```

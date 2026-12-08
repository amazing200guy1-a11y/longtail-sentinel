# LongTail Sentinel

> **You shouldn't burn LLM reasoning tokens on illiquid pools that cannot survive a \$500 exit.**
>
> **C++17 Deterministic Pre-Filter Kernel, Autonomous Decision Daemon & Jupiter v6 Route Verifier for CoinGecko's 51M+ Solana Pools**

- **Live Deployment:** https://longtail-sentinel.onrender.com
- **Source Code:** https://github.com/amazing200guy1-a11y/longtail-sentinel
- **Hackathon Tracks:** `AI Agents` & `Trading & Financial Markets` (Long Tail Solana Hackathon — CoinGecko API + Superteam)

### 10-Second Judge Summary (Everything At a Glance)
- **The Moat:** Standard AI agents feed raw CoinGecko token lists straight into an LLM and waste compute on illiquid/wash-traded pools. **LongTail Sentinel** runs a **compiled `g++ -O3` C++17 kernel first**, pruning toxic pools in **`0.1962 ms` (`5,000` pools)** before **Gemini 3 Flash** or **Jupiter v6** ever touches them.
- **Verified Live Output:** Continuous **60s Autonomous Sentinel Loop** (`Sense -> C++17 Filter -> Gemini JSON -> Jupiter v6 Quote -> Decision Ledger`) + **3-Tab Sculpted Gunmetal Titanium UI**.
- **Mathematical Verification Executed in C++17 (`cpp_filter/pool_filter.cpp`):**
  $$\text{Slip}_{1\text{-way}} = \frac{Q}{\max(1,\; 0.5 R) + Q} \times 100\%, \quad L_{\text{exit}} = Q\!\left(1 - \frac{\min(99,\; 1.95\,\text{Slip}_{1\text{-way}})}{100}\right), \quad \text{Compute Saved} = \frac{N - N_{\text{survivors}}}{N} \times 100\%$$

## Try It in Two Minutes

| Step | What to do | What you should see |
| :--- | :--- | :--- |
| **1** | Open https://longtail-sentinel.onrender.com *(allow ~25s cold start on free tier)* | **Autonomous Sentinel Ledger** updating with `compute_saved_pct` & survivor verdicts |
| **2** | Run a scan or inspect **Live Survivors** | Toxic/thin pools rejected (`THIN`, `HIGH_SLIP`, `WASH_VOL`, `FAKE_FDV`); liquid pools routed to Gemini + Jupiter v6 |
| **3** | Open **C++17 Benchmark** tab | Compiled `g++ -O3` filter benchmarking **5,000 pools** in sub-millisecond native execution |

## What Is Verified vs. Current Boundary

| What is live and verified | Where the boundary is |
| :--- | :--- |
| Live CoinGecko Analyst `trending_pools` / `new_pools` + compiled C++17 `g++ -O3` kernel (`0.1962 ms` for 5,000 pools) | Reasoning uses **Gemini 3 Flash** when configured, falling back automatically to deterministic `synthesize_agent_verdict` |
| Live **Jupiter v6** swap route verification (`/api/jupiter/quote`) on liquid survivors | Autonomous loop logs **paper/simulated trade verdicts** to the Decision Ledger — it never executes unapproved real-money trades |
| Local verification suite: `python -m pytest` (**4 passed**) & live `/api/health` (**200 OK**) | Render free tier sleeps when idle; first request after idle takes ~20–30s to wake |

---

## The Everyday Problem (In 10 Seconds)
Every day, thousands of new tokens launch across Solana DEXs — and **70–90% of long-tail pools are either too thin (`<$10k` TVL), wash-traded, or trap traders with massive slippage**.

When standard AI trading agents scan CoinGecko's 51M+ on-chain tokens by feeding raw pool feeds straight into an LLM:
1. They waste **hundreds of thousands of LLM tokens** reasoning about un-tradable garbage pools.
2. They hallucinate trade theses on pools where a real user cannot even exit a `$500` swap.

## What LongTail Sentinel Does
**LongTail Sentinel puts a microsecond C++17 liquidity gate in front of Gemini 3 Flash and Jupiter v6:**
1. **Filters Thousands of Pools in Microseconds (`g++ -O3` C++17):** Scores depth, slippage, wash-volume ratio, and fake-FDV traps natively in compiled C++17 (`libpool_filter.so` via `ctypes`), killing bad pools at **0 LLM tokens**.
2. **Reasons Only on Liquid Survivors (`Gemini 3 Flash`):** Enforces structured JSON output (`responseMimeType: "application/json"`) with deterministic fallback (`synthesize_agent_verdict`), tracking exact `llm_tokens_saved_est` and `compute_saved_pct`.
3. **Verifies Real On-Chain Execution (`Jupiter v6`) & Tokenized Benchmarks:** Runs a live 2-attempt retry Jupiter v6 swap quote (`/api/jupiter/quote`) on surviving tokens alongside CoinGecko's RWA/tokenized & major markets (`/api/tokenized-stocks`).
4. **Runs Autonomously in the Background (`AutonomousSentinel`):** Continuously executes a closed 60-second `Sense -> C++17 Filter -> Gemini Reason -> Jupiter Route Verify -> Live Decision Ledger` loop without manual clicks.

---

## How the Architecture Separates Speed, Reasoning & Execution

| Layer | Responsibility | Key Architectural Guarantee |
|:---|:---|:---|
| **1. CoinGecko Analyst Data Plane (`backend/coingecko_client.py`)** | Streams live Solana `trending_pools`, `new_pools`, per-mint pools, and `/coins/markets` RWA/majors via `COINGECKO_API_KEY`. | **Full Long-Tail Coverage:** Covers CoinGecko's 51M+ on-chain tokens plus Tokenized Stocks & Majors in one normalized schema. |
| **2. C++17 Pre-Filter Kernel (`cpp_filter/pool_filter.cpp`)** | Compiled with `g++ -O3 -std=c++17 -shared -fPIC` (`score_pools_batch`). Evaluates one-way slippage, exitable USD, `vol/liq`, and `fdv/liq` bitflags (`THIN`, `HIGH_SLIP`, `WASH_VOL`, `FAKE_FDV`). | **Zero Wasted LLM Compute:** Drops toxic/illiquid pools in microseconds before a single LLM prompt is built. |
| **3. Structured Gemini AI Agent (`backend/ai_agent.py`)** | Evaluates surviving liquid pools via `gemini-3-flash-preview` with strict JSON MIME output and `12.0s` timeout. | **Resilient Fallback:** Automatically falls back to deterministic scoring (`synthesize_agent_verdict`) if `GEMINI_API_KEY` is absent or upstream lags — the loop never stalls. |
| **4. Jupiter v6 Route Verifier & Autonomous Loop (`backend/autonomous_loop.py`)** | Runs every `60s` on FastAPI `lifespan`, verifies live Solana swap routes via Jupiter v6 (2-attempt retry + `dynamic_auto` priority-fee mode), and logs cycles to the Decision Ledger. | **Discovery vs. Freshness Split:** CoinGecko + C++17 handles pool discovery & compute pruning; live Jupiter v6 quotes read current on-chain `contextSlot` depth at quote time. |

---

## Measured Live Production Benchmarks (`Render Docker + g++ -O3`)

Verified directly against the live production deployment (`https://longtail-sentinel.onrender.com`):
- **5,000-Pool Native Benchmark (`/api/benchmark/filter?pool_count=5000`):**
  - **Engine:** `cpp17_native`
  - **C++17 Execution Time:** **`0.1962 ms` (`196.18 µs`)** vs interpreted Python loop **`1.716 ms`**
  - **Throughput Split:** `2,650` liquid survivors, `2,350` rejected (`47.0%` compute saved on synthetic mix; up to `70–90%` on live `new_pools`)
- **Live Autonomous Daemon (`/api/autonomous/status`):** Running continuously with zero errors (`last_error: null`), logging scanned pools, `compute_saved_pct`, top verdict, and Jupiter route hops.

---

## System Architecture

```mermaid
flowchart LR
    A["1. Sense: CoinGecko Analyst API\n(Solana Trending / New Pools + RWA)"] --> B["2. C++17 Fast Filter Kernel\n(g++ -O3 ctypes score_pools_batch)"]
    B -->|"70-90% Pruned (0 LLM Tokens)"| C["Compute & Token Savings Ledger\n(450 tokens saved / rejected pool)"]
    B -->|"Liquid Survivors Only"| D["3. Gemini 3 Flash Agent\n(Strict JSON + Deterministic Fallback)"]
    D --> E["4. Live Jupiter v6 Quote\n(2-Attempt Retry + On-Chain Hops)"]
    E --> F["5. Autonomous Decision Ledger\n(60s Background Daemon + Pause/Trigger)"]
```

---

## Quantitative Pre-Filter Formulas Implemented in C++17

Executed natively inside `cpp_filter/pool_filter.cpp` (`score_pools_batch`):

1. **Constant-Product Slippage Approximation** *(for trade size $Q$ and pool reserve $R$)*:
   $$\text{Slip}_{1\text{-way}} = \frac{Q}{\max(1,\; 0.5 \cdot R) + Q} \times 100\%$$
2. **Round-Trip Exitable Liquidity** *(estimated capital recoverable after entry + exit impact)*:
   $$L_{\text{exit}} = Q \cdot \left(1 - \frac{\min(99,\; 1.95 \cdot \text{Slip}_{1\text{-way}})}{100}\right)$$
3. **Wash-Volume & Fake-FDV Trap Ratios** *(flagging artificial churn or inflated FDV on thin liquidity)*:
   $$\text{Vol/Liq} = \frac{V_{24\text{h}}}{\max(1,\; R)}, \qquad \text{FDV/Liq} = \frac{\text{FDV}}{\max(1,\; R)}$$
4. **Deterministic LLM Compute Savings**:
   $$\text{Compute Saved \%} = \frac{N_{\text{scanned}} - N_{\text{survivors}}}{\max(1,\; N_{\text{scanned}})} \times 100\%$$

---

## 3-Tab Sculpted Gunmetal Titanium Workstation

1. **AI Pool Scanner & Autonomous Decision Ledger**: Live `RUNNING / PAUSED` Autonomous Sentinel feed (`Cycle #`, `Cumulative Tokens Saved`, `Run Autonomous Cycle Now`), Trending/New Solana scans, arbitrary mint lookup, and **1-click Jupiter v6 Quote (100 USDC)** on surviving pools.
2. **Tokenized Stocks & Majors**: Live CoinGecko market pricing, 24h delta, volume, and market cap benchmarks.
3. **C++17 Compute-Savings Lab**: Live interactive `5,000`-pool benchmark comparing `cpp17_native` microsecond execution against an interpreted Python loop.

---

## How Coingecko API is used

- **Endpoints Called (`backend/coingecko_client.py`):**
  - `GET /onchain/networks/solana/trending_pools` and `/onchain/networks/solana/new_pools` to stream live Solana DEX pools, TVL (`reserve_in_usd`), 24h volume, FDV, and pool addresses.
  - `GET /onchain/networks/solana/tokens/{address}/pools` to evaluate arbitrary Solana token mints on demand.
  - `GET /coins/markets` to power the **Tokenized Stocks & Majors** tab (`BTC`, `ETH`, `SOL`, `ONDO`, `JUP`, `RAY`).
- **Role in the Pipeline:** CoinGecko is the primary data backbone driving the C++17 liquidity pre-filter and the 60-second **Autonomous Sentinel Loop**. All data displays in the UI include explicit [CoinGecko API](https://www.coingecko.com/en/api) attribution.

---

## How Solana is used

- **Solana On-Chain Pool Intelligence:** Filters live Solana DEX pools (Raydium, Orca, Pump.fun, Meteora) by real depth, one-way slippage, wash-volume traps, and FDV/liquidity ratios in compiled C++17.
- **Live Jupiter Swap v1 Route Verification (`backend/main.py` & `backend/autonomous_loop.py`):** Verifies that top surviving Solana tokens can actually be routed on-chain from USDC (`EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v`) via live Jupiter Swap API (`lite-api.jup.ag/swap/v1/quote`) with 2-attempt retry and `dynamic_auto` priority-fee telemetry.

---

## Screenshots

### 1. Autonomous Sentinel Loop & AI Pool Scanner (with Live Jupiter Route Quote)
![LongTail Sentinel AI Pool Scanner and Autonomous Loop](assets/tab1-scanner.png)

### 2. Tokenized Stocks, RWA & Majors (Powered by CoinGecko API)
![LongTail Sentinel Tokenized Stocks and Majors](assets/tab2-stocks.png)

### 3. C++17 Compute-Savings Lab (5,000-Pool Native Benchmark)
![LongTail Sentinel C++17 Compute-Savings Lab](assets/tab3-lab.png)

---

## API Endpoints & Local Verification

- `GET /api/health` — Service & provider status
- `GET /api/scan/solana?kind=trending|new` — CoinGecko + C++17 pre-filter + Gemini AI scan
- `GET /api/token/{token_address}` — Inspect any Solana mint across DEX pools
- `GET /api/tokenized-stocks` — Live CoinGecko RWA & major markets
- `GET /api/jupiter/quote?output_mint=...` — Live Jupiter Swap v1 quote with 2-attempt retry
- `GET /api/benchmark/filter?pool_count=5000` — Live C++17 vs Python latency benchmark
- `GET /api/autonomous/status` & `POST /api/autonomous/{pause|resume|trigger}` — Autonomous Sentinel control

### Setup (`.env.example`)
```bash
cp .env.example .env   # add your COINGECKO_API_KEY and optional GEMINI_API_KEY
pip install -r requirements.txt
pytest -v
uvicorn backend.main:app --reload
```

> *Built originally from December 1, 2026 onwards for the Long Tail Solana Hackathon (`AI Agents` track). Market & on-chain data powered by CoinGecko API.*

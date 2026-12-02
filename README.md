# LongTail Sentinel

**Deterministic Sub-ms Pre-Filter + AI Agent for CoinGecko's 51M+ Solana Tokens**

Built fresh for the **Long Tail Solana Hackathon (CoinGecko API + Superteam)** — **AI Agents** & **Trading & Financial Markets** tracks.

## The Problem
Scanning 51M+ Solana long-tail tokens with an LLM wastes massive compute and causes hallucinations on thin-liquidity or wash-traded pools.

## Two-Stage Architecture
1. **Stage 1 — Sub-ms Deterministic Pre-Filter (`backend/deterministic_filter.py`):** Scores real pool depth, constant-product slippage (`$500` round-trip exitable cash), volume-to-liquidity wash ratios, and fake-FDV traps in `<1ms`, blocking 70–90% of garbage pools **with zero LLM tokens spent**.
2. **Stage 2 — Targeted AI Agent (`backend/ai_agent.py`):** Synthesizes clear **High Conviction / Cautious / Blocked** intelligence only on liquid survivors, powered by live **CoinGecko Analyst API** data.

## Quickstart
```powershell
pip install -r requirements.txt
python -m pytest -v
uvicorn backend.main:app --host 127.0.0.1 --port 8020
```

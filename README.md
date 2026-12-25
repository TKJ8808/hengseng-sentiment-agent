# HengSeng & KRX Sentiment Price Prediction Agent

[![CI](https://github.com/TKJ8808/hengseng-sentiment-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/TKJ8808/hengseng-sentiment-agent/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-57%20passing-10b981)
![License](https://img.shields.io/badge/license-All%20Rights%20Reserved-5750f1)

A Python-based multi-source equity sentiment & `n+1` price prediction pipeline covering **5 HKEX (Hang Seng)** and **5 KRX (KOSPI)** blue-chip stocks — built with strict UTC causal alignment, multilingual extraction (Cantonese/ZH, KO, EN), Smart Money Structure (SMC), Macro/Geopolitics & Events, Crowd Entropy/Herding, Economic Knowledge Graph contagion, Adversarial Bull vs. Bear Debate, **TradingAgents-inspired 3-Voice Risk Committee & Fund Manager Trade Ticket** (2-round cross-examination, Entry/Stop/Target/R:R, numbered footnotes), Quant Lab (Meta-Labeling, Split Conformal 90% bounds, Brier Calibration, Event-Study CAR, Live KRX Smart-Money flows), and Institutional Execution Audit (DSR, Beta-Neutral Alpha, `N_eff`).

> **Key Docs:** [Research Memo (`docs/RESEARCH_MEMO.md`)](docs/RESEARCH_MEMO.md) · [UI Research (`docs/UI_ENHANCEMENT_RESEARCH.md`)](docs/UI_ENHANCEMENT_RESEARCH.md) · [Interactive Report (`reports/report.html`)](reports/report.html) · [License (`LICENSE`)](LICENSE)
>
> **Author & Provenance:** Copyright © 2026 **Tarun Kumar Jain** (`TKJ8808`) · `sha256:75c830b2a4f3dc2bf6c323ea37bd202682dbaea5a49ee47f67d51e9ef620e6a0`

---

## Architecture

```mermaid
flowchart LR
    subgraph Ingest["1. Ingestion (Apify + Exa + Market)"]
        HK["HKEX: LIHKG + AAStocks (+ Telegram)"]
        KR["KRX: Naver Finance + Daum Finance (+ Telegram)"]
        EXA["Exa.com (primary) / Tavily (fallback)"]
        PX["Yahoo Finance OHLCV (1h / 1d)"]
    end

    subgraph Clean["2. Hygiene & UTC Alignment"]
        UTC["Strict UTC Causal Bucketing"]
        DEDUP["Dedup + Spam/Shill Filter"]
        ENG["Log-Scaled Engagement Weighting"]
    end

    subgraph Agents["3. Extraction & Technicals"]
        EXT["Multilingual Sentiment / Position / Catalyst / Price-Target Extractor"]
        SR["Pivot + Fractal S/R + Crowd Targets + RSI/ATR"]
    end

    subgraph Model["4. Validation & Forecast"]
        WF["Purged Expanding-Window Walk-Forward CV"]
        ABL["Ablation: Naive vs Technical vs Tech+Sentiment"]
        PRED["n+1 Forecast + 90% Residual Interval"]
    end

    subgraph Out["5. Visual Reports"]
        HTML["reports/report.html (Interactive Offline)"]
        MD["reports/report.md + PNG charts"]
        EXP["summary.csv / summary.json / run_manifest.json"]
    end

    HK & KR --> DEDUP --> ENG --> UTC
    EXA --> UTC
    PX --> UTC
    UTC --> EXT & SR
    EXT & SR --> WF --> ABL --> PRED --> HTML & MD & EXP
```

---

## Universe & Sources (2+ Primary Social Sources per Exchange)

| Exchange | Assets (5 each) | Primary Social Sources (Apify) | Optional Source | News Source |
|---|---|---|---|---|
| **HKEX (Hang Seng)** | `0700.HK` Tencent, `9988.HK` Alibaba, `3690.HK` Meituan, `1810.HK` Xiaomi, `0005.HK` HSBC | **LIHKG** + **AAStocks** | Public **Telegram** HK channels | **Exa.com** (Tavily fallback) |
| **KRX (KOSPI)** | `005930.KS` Samsung Elec., `000660.KS` SK hynix, `035420.KS` NAVER, `005380.KS` Hyundai Motor, `373220.KS` LG Energy Solution | **Naver Finance (`종목토론실`)** + **Daum Finance** | Public **Telegram** KR channels | **Exa.com** (Tavily fallback) |

---

## Apify Actor IDs (Reproducibility Manifest)

| Source Key | Actor ID | Purpose |
|---|---|---|
| `lihkg` | `apify/playwright-scraper` | JS-rendered LIHKG Finance (`cat_id=15`) & ticker search threads |
| `aastocks` | `apify/playwright-scraper` | AJAX-rendered AAStocks comment boards (`/tc/` & `/en/`) |
| `naver_finance` | `apify/cheerio-scraper` | Static EUC-KR HTML tables on Naver Finance `종목토론실` |
| `daum_finance` | `apify/playwright-scraper` | Daum Finance `#talks` discussion tab & metadata |
| `telegram` *(optional)* | `tri_angle/telegram-scraper` | Public HK/KR finance Telegram channels |

You can also print this table anytime via:

```bash
python -m sentiment_agent.cli actors
```

*(Every pipeline run also records the exact executed actor IDs and item counts in `reports/run_manifest.json`.)*

---

## Key Engineering Highlights (What Goes Beyond the Baseline)

1. **Zero Look-Ahead Leakage (Strict Causal UTC Alignment):** Every post/news timestamp (HKT `UTC+8`, KST `UTC+9`, or epoch) is normalized to UTC and bucketed strictly into the **first trading bar closing at or after the post timestamp**. Weekend and after-hours chatter automatically rolls forward to the next open bar instead of leaking backward into closed bars.
2. **Spam, Shill & Duplicate Filtering:** Filters `리딩방`/`加群`/`free signal` scam spam, repeated-author flooding, and duplicate reposts, while smoothly log-weighting credible high-engagement authors (`likes`, `reposts`, `replies`, `views`, `author_followers`).
3. **Multilingual Extraction + Optional LLM Mode:** Built-in English + HK Traditional Chinese/Cantonese (`破頂`, `揸實`, `止蝕`, `南水`, `派貨`) + Korean retail slang (`쌍끌이`, `가즈아`, `물타기`, `손절`, `서프라이즈`) extractor, plus optional `--use-llm` structured JSON extraction via Gemini or OpenAI-compatible APIs.
4. **Smart Price-Target Extraction:** Extracts crowd-mentioned target/S-R levels while filtering out ticker codes (`00700`, `005930`), years, and percentages by validating against `[0.65×, 1.45×]` of the reference price.
5. **Derived Alpha Features:** Sentiment velocity (48h vs prior window), retail-vs-news divergence (contrarian/confirmation signal), buzz z-score, bull/bear imbalance, and a composite **Euphoria/Panic Index (0–100)**.
6. **Honest Out-of-Sample Validation & Ablation:** Because 10 daily bars is too small to train ML models reliably without severe overfitting, the pipeline uses **1h intraday bars across a pooled 10-asset panel** with **purged expanding-window walk-forward CV (1-bar embargo)**, comparing:
   - Naive (Random Walk)
   - Technical Only (Ridge)
   - Tech + Sentiment (Ridge)
   - Tech + Sentiment (Ridge + HistGradientBoosting Ensemble)
   and reports `MAPE`, `MAE`, `RMSE`, `Directional Accuracy`, `Spearman IC`, and conservative `sqrt(time)`-scaled 90% conformal residual intervals for the `n+1` daily forecast.

---

## Quickstart

### 1. Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

*(Note: Core offline demo mode and stdlib REST clients work even without installing `apify-client`, `exa-py`, or `yfinance` — the SDKs are used automatically when present.)*

### 2. Run Offline Verification Demo (No API Keys Required)

```bash
python -m sentiment_agent.cli demo
```

Outputs generated in `reports/`:
- `reports/report.html` — self-contained interactive visual dashboard (exchange filter tabs, sorting by mentions/sentiment/forecast/euphoria, sparklines, S/R ladders, crowd targets, ablation table)
- `reports/report.md` — executive summary with embedded dark-theme Matplotlib PNGs (`reports/assets/`)
- `reports/summary.csv` & `reports/summary.json` — structured per-ticker exports
- `reports/run_manifest.json` — reproducible actor & validation manifest

### 3. Run Live Pipeline (Apify + Exa / Tavily)

```bash
copy .env.example .env   # Fill in APIFY_TOKEN and EXA_API_KEY (or TAVILY_API_KEY)
python -m sentiment_agent.cli run
# Optional flags:
#   --use-llm            Use Gemini/OpenAI structured JSON extraction
#   --include-telegram   Add public Telegram finance channels as a 3rd source
```

### 4. Run Tests

```bash
python -m unittest discover -s tests -v
```

---

## Security & Submission Checklist

- **NEVER commit `.env` or API tokens to GitHub/GitLab.** `.gitignore` excludes `.env`, `*.key`, and `data/cache/`.
- Before emailing `gilad@crowdwisdomtrading.com`:
  1. Push this repository (without `.env`) to GitHub/GitLab.
  2. In the submission email, include the repository URL, the Apify Actor IDs above (also in `reports/run_manifest.json`), and your scoped/expiring Apify & Exa/Tavily tokens.
  3. Attach or mention `reports/report.html` (generated from a live run once keys are added) for immediate visual review.

---

## Known Limitations & Honest Caveats

- **Short Window Variance:** A 10-day social window contains limited regime diversity; walk-forward directional accuracy and IC should be interpreted with caution before live capital deployment.
- **Dynamic Forum Selectors:** LIHKG, AAStocks, and Daum Finance periodically update CSS classes or anti-bot protections; selectors in `hkex_sources.py` / `krx_sources.py` are isolated cleanly for fast updates.
- **Not Financial Advice:** Built strictly as an AI-agent engineering and quantitative research prototype.

<!-- crafted-by: Tarun Kumar Jain | @TKJ8808 -->

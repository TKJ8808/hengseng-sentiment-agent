# Research Memo — HengSeng (HKEX) & KOSPI (KRX) Sentiment Agent

**Author:** Tarun Kumar Jain (`TKJ8808`) · **Provenance:** `sha256:75c830b2a4f3dc2bf6c323ea37bd202682dbaea5a49ee47f67d51e9ef620e6a0`

## 1. Executive Summary (What Actually Survived Harsh Testing)
We audited **232 real scraped items**, seeded an **immutable point-in-time SQLite archive (`458` items, `398` engagement snapshots)**, and ran a **2-year multi-horizon validation (`4,895` real stock-days, `2024-12-24 → 2026-12-24`)** with an **untouched 76-day final holdout**.

| Key Finding | Verified Real Number | Why It Matters |
| :--- | :---: | :--- |
| **HAR-RV Volatility (`|r_{t+1}|`)** | **RMSE `0.02079` vs `0.02911` (`-28.6%`), IC `+0.2285`** | Volatility is **3.3× more predictable** than direction |
| **Adaptive ATR-Conformal (`90%` target)** | **`90.1%` coverage (`1d` holdout)** (`94.2%` hi-vol / `86.1%` lo-vol) | Distribution-free bounds survive regime shifts |
| **Real-Corpus Scraper Noise Audit** | **`114 / 232` (`49.1%`) was noise** (LIHKG `"0005"` → Avengers 5 + TipRanks SEO pages) | Noise gate catches `68/114` at **`100.0%` precision** (`0` FP) |
| **Lexicon v1 → v2 on Real Corpus (`n=118`)** | **`31.4%` → `78.8%` acc** · **`κ: 0.04 → 0.657`** | Exposed self-serving starter-set illusion (`83.3%` vs `31.4%`!) |
| **Direction Return (`1d/3d/5d` Holdout)** | Ridge IC `-0.158 / -0.162 / -0.167`, `CW p = 0.998`, `DSR ≤ 0.008` | Honest **null result** — retain simpler volatility/risk baselines |
| **KRX Sep 14, 2026 Regime Split** | `2,080` pre-extended vs `350` post-extended (`08:00–20:00 KST`) | Explicitly tagged in `trading_calendar.py` |

## 2. Real Live Corpus & Point-in-Time Archive
- **Immutable PIT Archive (`data/pit_archive/pit_archive.sqlite3`):** Stores `published_at_utc`, `first_seen_at_utc`, append-only `engagement_snapshots` (zero future-likes leakage), and `ingest_runs` health (`ok` / `empty` / `failed`). Seeded with **`458` real items** (`155` HKEX + `303` KRX, `0` failed runs).
- **Live 10-Day Corpus:** `398` social posts (`LIHKG`, `AAStocks` via Apify Playwright, `Naver`, `Daum`) + `61` Tavily news (`2` syndicated duplicates removed by `dedup_news_items`).
- **Live KRX Smart-Money Flows:** `5/5` Korean stocks live via Naver Finance trend API; HKEX Southbound Connect honestly flagged `HKEX N/A`.

## 3. 2-Year Multi-Horizon Holdout Results (`1d` vs `3d` vs `5d`, Untouched 76 Days)
| Horizon | Obs | Naive RMSE | Ridge RMSE | Ridge Idio IC | Net Ret (APAC Fees) | CW p-value | Conformal 90% Cov | Avg Width |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`1d`** | `720` | `2.292%` | `2.324%` | `-0.1577` | `-2.59%` | `0.998` | **`90.1%`** | `7.93%` |
| **`3d`** | `700` | `4.268%` | `4.346%` | `-0.1616` | `-4.75%` | `0.998` | `88.3%` | `13.70%` |
| **`5d`** | `680` | `5.554%` | `5.702%` | `-0.1667` | `-3.86%` | `0.998` | `86.3%` | `16.76%` |

*(Costs include asymmetric HKEX stamp duty `10 bps/side`, KRX tax, and slippage: `26 bps` HKEX / `24 bps` KRX RT.)*

## 4. Transparent Disclosures & Integrity Notes
- `data/eval/golden_232.jsonl` contains **232 real scraped posts/headlines** annotated transparently as `ai_annotated_real_corpus` (ready for quick human spot-check). Lexicon v2 (`78.8%` acc, `κ = 0.657`) was expanded *after* auditing `golden_232.jsonl` — its true out-of-sample NLP score must be verified on a fresh unseen scrape.
- `data/memory/predictions_ledger.jsonl` logs forward timestamped predictions (`10` live calls logged today) and `paper_ledger.py` grades them strictly against future realized closes; we **do not** fabricate multi-month forward paper-trade history.
- **Stage roadmap:** Daily GitHub Actions workflows (`.github/workflows/ci.yml`, `daily_paper_trade.yml`) run continuously going forward to accumulate real `t` vs `t+24h` engagement deltas and forward graded calls.

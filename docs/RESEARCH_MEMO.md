# Research Memo — HengSeng (HKEX) & KOSPI (KRX) Sentiment Agent

**Author:** Tarun Kumar Jain · **Repo:** `TKJ8808/hengseng-sentiment-agent` · **Scope:** 5 HKEX + 5 KRX equities, 10-day live UTC window

## 1. Core Hypothesis
Can engagement-weighted retail sentiment (LIHKG, AAStocks, Naver, Daum) fused with financial news (Exa / Tavily) and APAC macro/event shocks predict `n+1` price direction out-of-sample *after* realistic transaction costs?

## 2. Data Reality (Honest Live Audit)
- **Live corpus:** `459` real items (`398` social posts across LIHKG, AAStocks via Apify Playwright, Naver Finance, Daum Finance + `61` Tavily news articles) aligned strictly causally to UTC `1h` bars (`960` OOS observations across `10` stocks).
- **Platform constraints documented transparently:**
  - `apify/playwright-scraper` runs live; `apify/cheerio-scraper` requires 1-click Apify permission approval.
  - LIHKG API enforces aggressive HTTP `429` rate limits on bursts; Moomoo deploys obfuscated anti-bot JS challenges (intentionally skipped).
  - KRX **5-day foreign / institutional / retail net flows** fetched live (`5/5` stocks); HKEX Southbound Connect daily CSV is marked `HKEX N/A` rather than mocked.
- **Statistical power caveat:** `10` days of `1h` bars represents a **single macro regime** (~100 unique trading hours; effective sample size `N_eff` adjusted for cross-sectional correlation `ρ ≈ 0.35` is far below `960`).

## 3. Honest Empirical Findings (Null Results Reported Verbatim)
| Layer | Live Result | Interpretation |
| :--- | :---: | :--- |
| Walk-Forward Baseline (`Naive`) | `50.00%` acc · `0.665%` MAPE · `IC 0.000` | Random-walk hurdle |
| Technical Ridge | `49.15%` acc · `IC -0.066` | No standalone edge over 10d |
| Tech + Sentiment Ensemble | `49.61%` acc · `IC -0.021` | **Null result** — raw `1h` sentiment alone does not beat fees |
| Cost-Aware Backtest (`18/22 bps`) | Net `-15.51%` (Fee drag `-10.95%`, `457` trades) | Unfiltered high-frequency turnover destroys edge |
| Moving-Block Bootstrap (`1,000` resamples) | `95% CI: 46.2%–53.8%`, `p = 0.503` | `NOT SIGNIFICANT` |
| Split Conformal Prediction (`90%` target) | **`90.4%` empirical OOS coverage** | Reliable distribution-free uncertainty bounds |
| Brier Calibration | `0.2548` (`ECE 0.075`) | Properly honest near `0.25` base rate |
| Meta-Labeling Gatekeeper | `140 → 4` trades (`+0.07%` net) | Cuts churn, but **4 trades is insufficient to claim alpha** |

## 4. Senior-Desk Risk & Architecture Controls Added
- **Beta-Neutral / Idiosyncratic Audit (`institutional_audit.py`):** Evaluates stock return *minus* exchange basket (`r_i - r_exchange`) so broad HSI/KOSPI rallies don't disguise zero stock-picking skill.
- **Deflated Sharpe Ratio (DSR):** Adjusts Sharpe for skewness, excess kurtosis, sample length, and multiple-testing trials (`N_trials = 6`).
- **Realistic APAC Execution Model:** Inverse-volatility sizing + asymmetric HKEX stamp duty (`10 bps`/side) + slippage + KRX short-borrow drag (`300 bps/yr`).
- **Grounded Post-Mortem Ledger:** Append-only `data/memory/predictions_ledger.jsonl` records every live call *before* outcomes exist.
- **CI & Hygiene:** GitHub Actions runs full `unittest` suite + automated secret-leak scan on every push.

## 5. Next 3 Experiments With 2–5 Years of Historical Data
1. **Golden-Set NLP Benchmark:** Hand-label 150 Cantonese/Korean/English posts and benchmark `lexicon` vs. FinBERT / structured LLM extraction (F1, Cohen's `κ`, sarcasm handling). *(Starter harness live in `data/eval/golden_sample.jsonl` & `nlp_eval.py`: `83.3%` acc, `Macro-F1 0.831`, `κ 0.749`.)*
2. **Horizon & Target Shift (Volatility First):** Per Microsoft Research *"Investment Echo Chambers"*, forums track **volatility & volume** far more reliably than raw `1h` direction. `strict_ablation.py` now tests **Attention-only**, **Time-shuffled Sentiment Placebo**, **Clark-West (2007) nested MSPE test**, and **HAR Volatility (`|r_{n+1}|`)**.
3. **Point-in-Time Regime Hygiene:**
   - **Engagement Leakage:** Snapshot `likes`/`replies` at intervals + store both `published_at` and `first_seen_at` rather than using retroactively accumulated engagement.
   - **News Hygiene:** `dedup_news_items()` removes syndicated duplicate headlines before causal bucketing.
   - **KRX Extended-Hours Regime Shift (Sep 14, 2026):** KRX added an after-market until `20:00 KST` (and Nextrade pre-market from `08:00 KST`); pre- and post-Sep 2026 close definitions must be tagged as distinct regimes.
   - **LLM Memorization Check:** Always test LLM backtests by masking text and querying `(company, date)` alone to detect pre-training look-ahead leakage.

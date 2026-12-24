# HengSeng & KRX Sentiment Price Prediction — Executive Report

- **Generated (UTC):** 2026-12-24 17:37:41 UTC
- **Mode:** LIVE (Apify + Exa/Tavily)
- **Assets:** 10 (5 HKEX Hang Seng + 5 KRX KOSPI)
- **Interactive Visual Report:** `reports/report.html`

![Sentiment Ranking](assets/sentiment_ranking.png)

## HKEX (Hang Seng) — Ranked by Combined Sentiment

| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |
|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `0700.HK` | Tencent Holdings | HK$359.00 | 10 | +0.12 | +0.23 | **BULLISH** | UNKNOWN | HK$357.30 / HK$363.20 | HK$359.52 (+0.14%) | HK$347.57 – HK$374.80 |
| 2 | `1810.HK` | Xiaomi Corporation | HK$25.28 | 10 | +0.08 | +0.10 | **NEUTRAL** | UNKNOWN | HK$24.36 / HK$25.49 | HK$25.33 (+0.19%) | HK$24.49 – HK$26.40 |
| 3 | `3690.HK` | Meituan | HK$71.35 | 10 | +0.07 | +0.07 | **NEUTRAL** | UNKNOWN | HK$67.81 / HK$72.42 | HK$71.29 (-0.09%) | HK$68.91 – HK$74.33 |
| 4 | `9988.HK` | Alibaba Group | HK$83.75 | 10 | +0.07 | +0.05 | **NEUTRAL** | UNKNOWN | HK$83.07 / HK$86.21 | HK$83.73 (-0.02%) | HK$80.95 – HK$87.30 |
| 5 | `0005.HK` | HSBC Holdings | HK$123.40 | 43 | +0.03 | +0.09 | **NEUTRAL** | UNKNOWN | HK$120.00 / HK$124.45 | HK$123.31 (-0.08%) | HK$119.20 – HK$128.56 |

## KRX (KOSPI) — Ranked by Combined Sentiment

| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |
|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `373220.KS` | LG Energy Solution | ₩338,500 | 55 | +0.23 | +0.20 | **BULLISH** | SHORT | ₩330,000 / ₩344,167 | ₩336,780 (-0.51%) | ₩325,509 – ₩351,186 |
| 2 | `005380.KS` | Hyundai Motor | ₩326,500 | 56 | +0.14 | +0.00 | **BULLISH** | SHORT | ₩308,556 / ₩327,250 | ₩324,704 (-0.55%) | ₩313,832 – ₩338,600 |
| 3 | `000660.KS` | SK hynix | ₩1,178,000 | 58 | +0.13 | +0.38 | **BULLISH** | SHORT | ₩1,170,139 / ₩1,216,333 | ₩1,178,201 (+0.02%) | ₩1,138,976 – ₩1,228,336 |
| 4 | `005930.KS` | Samsung Electronics | ₩183,700 | 51 | +0.08 | +0.25 | **NEUTRAL** | SHORT | ₩178,640 / ₩187,580 | ₩183,780 (+0.04%) | ₩177,663 – ₩191,598 |
| 5 | `035420.KS` | NAVER Corp | ₩158,500 | 51 | +0.01 | +0.04 | **NEUTRAL** | UNKNOWN | ₩155,040 / ₩158,700 | ₩158,088 (-0.26%) | ₩152,810 – ₩164,834 |

## Walk-Forward Out-of-Sample Validation & Ablation

> Walk-forward CV evaluates next 1h bar returns (strict UTC embargo) to avoid small-sample overfitting from 10 daily bars; daily n+1 prices use conservative damped projection with sqrt(time)-scaled conformal residual 90% intervals.

![Model Ablation](assets/model_ablation.png)

| Model | OOS Bars | MAPE % | MAE | RMSE | Dir. Acc % | Spearman IC | Avg Hit Ret % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Naive (Random Walk) | 960 | 0.664% | 1978.45 | 6506.57 | **50.00%** | +0.0000 | +0.0000% |
| Technical Only (Ridge) | 960 | 0.682% | 2017.74 | 6611.15 | **49.15%** | -0.0661 | -0.0833% |
| Tech + Sentiment (Ridge) | 960 | 0.687% | 2032.13 | 6593.45 | **48.25%** | -0.0507 | -0.0853% |
| Tech + Sentiment (Ensemble) | 960 | 0.681% | 2012.18 | 6541.25 | **49.94%** | -0.0248 | -0.0348% |

![Price Forecast Showcase](assets/price_forecast_showcase.png)

## Apify Actors Used

| Source | Actor ID | Description |
|---|---|---|
| `lihkg` | `apify/playwright-scraper` | Scrapes LIHKG Finance forum threads and replies (JS-rendered SPA with x-li-* headers) |
| `aastocks` | `apify/playwright-scraper` | Scrapes AAStocks HK equity comment boards and sentiment tags (AJAX-rendered) |
| `telegram` | `tri_angle/telegram-scraper` | Optional bonus scraper for public Hong Kong and Korean finance Telegram channels |
| `naver_finance` | `apify/cheerio-scraper` | Scrapes Naver Finance Stock Discussion Boards (종목토론실, static EUC-KR HTML tables) |
| `daum_finance` | `apify/playwright-scraper` | Scrapes Daum Finance stock quote discussion tabs (#talks) and reaction counts |

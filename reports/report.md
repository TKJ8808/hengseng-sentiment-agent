# HengSeng & KRX Sentiment Price Prediction — Executive Report

- **Generated (UTC):** 2026-12-24 13:13:16 UTC
- **Mode:** LIVE (Apify + Exa/Tavily)
- **Assets:** 10 (5 HKEX Hang Seng + 5 KRX KOSPI)
- **Interactive Visual Report:** `reports/report.html`

![Sentiment Ranking](assets/sentiment_ranking.png)

## HKEX (Hang Seng) — Ranked by Combined Sentiment

| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |
|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `0700.HK` | Tencent Holdings | HK$359.00 | 10 | +0.15 | +0.23 | **BULLISH** | SHORT | HK$357.30 / HK$363.20 | HK$359.55 (+0.15%) | HK$347.60 – HK$374.83 |
| 2 | `1810.HK` | Xiaomi Corporation | HK$25.28 | 10 | +0.11 | +0.10 | **BULLISH** | SHORT | HK$24.36 / HK$25.49 | HK$25.33 (+0.18%) | HK$24.48 – HK$26.40 |
| 3 | `0005.HK` | HSBC Holdings | HK$123.40 | 10 | +0.11 | +0.09 | **BULLISH** | SHORT | HK$120.00 / HK$124.45 | HK$123.38 (-0.02%) | HK$119.27 – HK$128.63 |
| 4 | `3690.HK` | Meituan | HK$71.35 | 10 | +0.11 | +0.07 | **BULLISH** | SHORT | HK$67.81 / HK$72.42 | HK$71.29 (-0.09%) | HK$68.91 – HK$74.32 |
| 5 | `9988.HK` | Alibaba Group | HK$83.75 | 10 | +0.10 | +0.05 | **BULLISH** | SHORT | HK$83.07 / HK$86.21 | HK$83.69 (-0.07%) | HK$80.90 – HK$87.26 |

## KRX (KOSPI) — Ranked by Combined Sentiment

| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |
|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `373220.KS` | LG Energy Solution | ₩338,500 | 51 | +0.25 | +0.20 | **BULLISH** | SHORT | ₩330,000 / ₩344,167 | ₩338,433 (-0.02%) | ₩327,168 – ₩352,839 |
| 2 | `005380.KS` | Hyundai Motor | ₩326,500 | 52 | +0.15 | +0.00 | **BULLISH** | SHORT | ₩308,556 / ₩327,250 | ₩324,569 (-0.59%) | ₩313,704 – ₩338,465 |
| 3 | `000660.KS` | SK hynix | ₩1,178,000 | 57 | +0.14 | +0.38 | **BULLISH** | SHORT | ₩1,170,139 / ₩1,216,333 | ₩1,178,698 (+0.06%) | ₩1,139,498 – ₩1,228,836 |
| 4 | `005930.KS` | Samsung Electronics | ₩183,700 | 52 | +0.11 | +0.25 | **BULLISH** | SHORT | ₩178,640 / ₩187,580 | ₩183,830 (+0.07%) | ₩177,717 – ₩191,648 |
| 5 | `035420.KS` | NAVER Corp | ₩158,500 | 50 | +0.01 | +0.04 | **NEUTRAL** | LONG | ₩155,040 / ₩158,700 | ₩157,915 (-0.37%) | ₩152,641 – ₩164,661 |

## Walk-Forward Out-of-Sample Validation & Ablation

> Walk-forward CV evaluates next 1h bar returns (strict UTC embargo) to avoid small-sample overfitting from 10 daily bars; daily n+1 prices use conservative damped projection with sqrt(time)-scaled conformal residual 90% intervals.

![Model Ablation](assets/model_ablation.png)

| Model | OOS Bars | MAPE % | MAE | RMSE | Dir. Acc % | Spearman IC | Avg Hit Ret % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Naive (Random Walk) | 960 | 0.664% | 1978.45 | 6506.57 | **50.00%** | +0.0000 | +0.0000% |
| Technical Only (Ridge) | 960 | 0.682% | 2017.74 | 6611.15 | **49.15%** | -0.0661 | -0.0833% |
| Tech + Sentiment (Ridge) | 960 | 0.682% | 2023.82 | 6590.76 | **48.82%** | -0.0487 | -0.0813% |
| Tech + Sentiment (Ensemble) | 960 | 0.680% | 2009.98 | 6540.45 | **49.61%** | -0.0215 | -0.0470% |

![Price Forecast Showcase](assets/price_forecast_showcase.png)

## Apify Actors Used

| Source | Actor ID | Description |
|---|---|---|
| `lihkg` | `apify/playwright-scraper` | Scrapes LIHKG Finance forum threads and replies (JS-rendered SPA with x-li-* headers) |
| `aastocks` | `apify/playwright-scraper` | Scrapes AAStocks HK equity comment boards and sentiment tags (AJAX-rendered) |
| `telegram` | `tri_angle/telegram-scraper` | Optional bonus scraper for public Hong Kong and Korean finance Telegram channels |
| `naver_finance` | `apify/cheerio-scraper` | Scrapes Naver Finance Stock Discussion Boards (종목토론실, static EUC-KR HTML tables) |
| `daum_finance` | `apify/playwright-scraper` | Scrapes Daum Finance stock quote discussion tabs (#talks) and reaction counts |

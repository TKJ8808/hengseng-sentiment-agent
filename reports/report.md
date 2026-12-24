# HengSeng & KRX Sentiment Price Prediction — Executive Report

- **Generated (UTC):** 2026-12-24 18:09:20 UTC
- **Mode:** LIVE (Apify + Exa/Tavily)
- **Assets:** 10 (5 HKEX Hang Seng + 5 KRX KOSPI)
- **Interactive Visual Report:** `reports/report.html`

![Sentiment Ranking](assets/sentiment_ranking.png)

## HKEX (Hang Seng) — Ranked by Combined Sentiment

| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |
|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `0700.HK` | Tencent Holdings | HK$359.00 | 13 | +0.11 | +0.23 | **BULLISH** | UNKNOWN | HK$357.30 / HK$363.20 | HK$359.63 (+0.18%) | HK$347.65 – HK$374.89 |
| 2 | `1810.HK` | Xiaomi Corporation | HK$25.28 | 13 | +0.07 | +0.10 | **NEUTRAL** | UNKNOWN | HK$24.36 / HK$25.49 | HK$25.25 (-0.12%) | HK$24.41 – HK$26.32 |
| 3 | `3690.HK` | Meituan | HK$71.35 | 12 | +0.07 | +0.07 | **NEUTRAL** | UNKNOWN | HK$67.81 / HK$72.42 | HK$71.30 (-0.07%) | HK$68.92 – HK$74.33 |
| 4 | `9988.HK` | Alibaba Group | HK$83.75 | 10 | +0.07 | +0.05 | **NEUTRAL** | UNKNOWN | HK$83.07 / HK$86.21 | HK$83.71 (-0.04%) | HK$80.92 – HK$87.27 |
| 5 | `0005.HK` | HSBC Holdings | HK$123.40 | 43 | +0.03 | +0.09 | **NEUTRAL** | UNKNOWN | HK$120.00 / HK$124.45 | HK$123.33 (-0.05%) | HK$119.22 – HK$128.58 |

## KRX (KOSPI) — Ranked by Combined Sentiment

| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |
|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `373220.KS` | LG Energy Solution | ₩338,500 | 55 | +0.23 | +0.20 | **BULLISH** | SHORT | ₩330,000 / ₩344,167 | ₩337,313 (-0.35%) | ₩326,015 – ₩351,697 |
| 2 | `005380.KS` | Hyundai Motor | ₩326,500 | 56 | +0.14 | +0.00 | **BULLISH** | SHORT | ₩308,556 / ₩327,250 | ₩324,651 (-0.57%) | ₩313,754 – ₩338,526 |
| 3 | `000660.KS` | SK hynix | ₩1,178,000 | 58 | +0.13 | +0.38 | **BULLISH** | SHORT | ₩1,170,139 / ₩1,216,333 | ₩1,178,199 (+0.02%) | ₩1,138,881 – ₩1,228,259 |
| 4 | `005930.KS` | Samsung Electronics | ₩183,700 | 51 | +0.09 | +0.25 | **NEUTRAL** | SHORT | ₩178,640 / ₩187,580 | ₩183,749 (+0.03%) | ₩177,618 – ₩191,556 |
| 5 | `035420.KS` | NAVER Corp | ₩158,500 | 51 | +0.01 | +0.04 | **NEUTRAL** | UNKNOWN | ₩155,040 / ₩158,700 | ₩158,256 (-0.15%) | ₩152,965 – ₩164,991 |

## Walk-Forward Out-of-Sample Validation & Ablation

> Walk-forward CV evaluates next 1h bar returns (strict UTC embargo) to avoid small-sample overfitting from 10 daily bars; daily n+1 prices use conservative damped projection with sqrt(time)-scaled conformal residual 90% intervals.

![Model Ablation](assets/model_ablation.png)

| Model | OOS Bars | MAPE % | MAE | RMSE | Dir. Acc % | Spearman IC | Avg Hit Ret % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Naive (Random Walk) | 960 | 0.664% | 1978.45 | 6506.57 | **50.00%** | +0.0000 | +0.0000% |
| Technical Only (Ridge) | 960 | 0.682% | 2017.74 | 6611.15 | **49.15%** | -0.0661 | -0.0833% |
| Tech + Sentiment (Ridge) | 960 | 0.695% | 2043.92 | 6602.93 | **48.25%** | -0.0562 | -0.0900% |
| Tech + Sentiment (Ensemble) | 960 | 0.687% | 2021.04 | 6545.04 | **50.06%** | -0.0338 | -0.0390% |

![Price Forecast Showcase](assets/price_forecast_showcase.png)

## Apify Actors Used

| Source | Actor ID | Description |
|---|---|---|
| `lihkg` | `apify/playwright-scraper` | Scrapes LIHKG Finance forum threads and replies (JS-rendered SPA with x-li-* headers) |
| `aastocks` | `apify/playwright-scraper` | Scrapes AAStocks HK equity comment boards and sentiment tags (AJAX-rendered) |
| `telegram` | `tri_angle/telegram-scraper` | Optional bonus scraper for public Hong Kong and Korean finance Telegram channels |
| `naver_finance` | `apify/cheerio-scraper` | Scrapes Naver Finance Stock Discussion Boards (종목토론실, static EUC-KR HTML tables) |
| `daum_finance` | `apify/playwright-scraper` | Scrapes Daum Finance stock quote discussion tabs (#talks) and reaction counts |

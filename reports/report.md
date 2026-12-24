# HengSeng & KRX Sentiment Price Prediction — Executive Report

- **Generated (UTC):** 2026-12-24 11:44:12 UTC
- **Mode:** OFFLINE DEMO (Synthetic Data)
- **Assets:** 10 (5 HKEX Hang Seng + 5 KRX KOSPI)
- **Interactive Visual Report:** `reports/report.html`

![Sentiment Ranking](assets/sentiment_ranking.png)

## HKEX (Hang Seng) — Ranked by Combined Sentiment

| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |
|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `1810.HK` | Xiaomi Corporation | HK$49.04 | 193 | +0.50 | +0.99 | **BULLISH** | LONG | HK$46.64 / HK$50.29 | HK$48.98 (-0.12%) | HK$46.51 – HK$51.39 |
| 2 | `0700.HK` | Tencent Holdings | HK$455.76 | 206 | +0.41 | +1.00 | **BULLISH** | LONG | HK$437.43 / HK$479.52 | HK$457.20 (+0.32%) | HK$434.26 – HK$479.57 |
| 3 | `3690.HK` | Meituan | HK$170.26 | 150 | +0.22 | +0.40 | **BULLISH** | LONG | HK$167.88 / HK$175.32 | HK$170.01 (-0.14%) | HK$161.44 – HK$178.37 |
| 4 | `0005.HK` | HSBC Holdings | HK$63.09 | 120 | +0.09 | +0.20 | **NEUTRAL** | LONG | HK$62.62 / HK$64.71 | HK$63.24 (+0.24%) | HK$60.06 – HK$66.34 |
| 5 | `9988.HK` | Alibaba Group | HK$56.94 | 164 | -0.07 | -0.00 | **NEUTRAL** | LONG | HK$56.38 / HK$59.34 | HK$56.85 (-0.16%) | HK$53.98 – HK$59.64 |

## KRX (KOSPI) — Ranked by Combined Sentiment

| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |
|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `000660.KS` | SK hynix | ₩202,903 | 250 | +0.43 | +0.75 | **BULLISH** | LONG | ₩194,810 / ₩206,546 | ₩203,453 (+0.27%) | ₩193,239 – ₩213,412 |
| 2 | `035420.KS` | NAVER Corp | ₩245,913 | 171 | +0.38 | +1.00 | **BULLISH** | LONG | ₩240,296 / ₩247,934 | ₩247,144 (+0.50%) | ₩234,766 – ₩259,215 |
| 3 | `005380.KS` | Hyundai Motor | ₩183,646 | 161 | -0.17 | -0.25 | **BEARISH** | SHORT | ₩183,351 / ₩183,668 | ₩182,553 (-0.60%) | ₩173,309 – ₩191,567 |
| 4 | `005930.KS` | Samsung Electronics | ₩52,872 | 242 | -0.25 | +0.00 | **BEARISH** | SHORT | ₩51,979 / ₩53,048 | ₩52,873 (+0.00%) | ₩50,211 – ₩55,468 |
| 5 | `373220.KS` | LG Energy Solution | ₩291,941 | 225 | -0.60 | -0.99 | **BEARISH** | SHORT | ₩283,879 / ₩298,554 | ₩292,497 (+0.19%) | ₩277,802 – ₩306,827 |

## Walk-Forward Out-of-Sample Validation & Ablation

> Walk-forward CV evaluates next 1h bar returns (strict UTC embargo) to avoid small-sample overfitting from 10 daily bars; daily n+1 prices use conservative damped projection with sqrt(time)-scaled conformal residual 90% intervals.

![Model Ablation](assets/model_ablation.png)

| Model | OOS Bars | MAPE % | MAE | RMSE | Dir. Acc % | Spearman IC | Avg Hit Ret % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Naive (Random Walk) | 775 | 1.015% | 1167.26 | 2149.50 | **50.00%** | +0.0000 | +0.0000% |
| Technical Only (Ridge) | 775 | 1.018% | 1176.29 | 2169.50 | **49.81%** | -0.0452 | -0.0601% |
| Tech + Sentiment (Ridge) | 775 | 1.019% | 1182.86 | 2177.97 | **52.65%** | +0.0595 | +0.0968% |
| Tech + Sentiment (Ensemble) | 775 | 1.019% | 1179.56 | 2168.93 | **51.88%** | +0.0625 | +0.0803% |

![Price Forecast Showcase](assets/price_forecast_showcase.png)

## Apify Actors Used

| Source | Actor ID | Description |
|---|---|---|
| `lihkg` | `apify/playwright-scraper` | Scrapes LIHKG Finance forum threads and replies (JS-rendered SPA with x-li-* headers) |
| `aastocks` | `apify/playwright-scraper` | Scrapes AAStocks HK equity comment boards and sentiment tags (AJAX-rendered) |
| `telegram` | `tri_angle/telegram-scraper` | Optional bonus scraper for public Hong Kong and Korean finance Telegram channels |
| `naver_finance` | `apify/cheerio-scraper` | Scrapes Naver Finance Stock Discussion Boards (종목토론실, static EUC-KR HTML tables) |
| `daum_finance` | `apify/playwright-scraper` | Scrapes Daum Finance stock quote discussion tabs (#talks) and reaction counts |

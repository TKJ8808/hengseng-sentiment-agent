"""
Strict causal (leak-free) feature engineering aligning UTC social/news extractions
to OHLCV trading bars for multi-asset cross-sectional prediction.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

from sentiment_agent.agents.technicals import compute_atr, compute_rsi
from sentiment_agent.models import PostExtraction, PriceBar, SocialPost
from sentiment_agent.utils.time_align import bucket_events_by_bar

TECHNICAL_FEATURES = [
    "ret_lag1",
    "ret_lag3",
    "ret_lag6",
    "vol_6",
    "rsi_14_norm",
    "atr_pct",
    "volume_z",
    "range_pct",
    "exchange_is_krx",
]

SENTIMENT_FEATURES = [
    "sent_social_w",
    "sent_social_ma3",
    "sent_velocity",
    "sent_news",
    "retail_news_div",
    "buzz_z",
    "bull_bear_imbalance",
    "log_post_count",
]

ALL_FEATURES = TECHNICAL_FEATURES + SENTIMENT_FEATURES


def build_ticker_feature_frame(
    ticker: str,
    exchange: str,
    bars: List[PriceBar],
    social_posts: List[SocialPost],
    social_extractions: Dict[str, PostExtraction],
    news_extractions: List[PostExtraction],
) -> pd.DataFrame:
    """
    Build a time-ordered feature dataframe where EVERY feature at row `t` uses
    ONLY data strictly available at or before `bar[t].timestamp_utc`.
    Target `target_ret_next` is `(close[t+1] / close[t]) - 1` (NaN on the latest bar,
    which becomes the inference row for the `n+1` forecast).
    """
    bars_sorted = sorted(bars, key=lambda b: b.timestamp_utc)
    if len(bars_sorted) < 10:
        return pd.DataFrame()

    df = pd.DataFrame([b.model_dump() for b in bars_sorted])
    bar_closes = list(df["timestamp_utc"])

    # Causal bucketing: post/news timestamp <= bar_close[t]
    social_buckets = bucket_events_by_bar(
        [(p.timestamp_utc, p) for p in social_posts],
        bar_closes,
    )
    news_buckets = bucket_events_by_bar(
        [(n.timestamp_utc, n) for n in news_extractions],
        bar_closes,
    )

    n = len(df)
    sent_w = np.zeros(n)
    post_cnt = np.zeros(n)
    bull_cnt = np.zeros(n)
    bear_cnt = np.zeros(n)
    news_s = np.zeros(n)
    news_cnt = np.zeros(n)

    for idx, bucket in social_buckets.items():
        weights = []
        scores = []
        for p in bucket:
            assert isinstance(p, SocialPost)
            ext = social_extractions.get(p.post_id)
            if ext is None:
                continue
            w = max(0.05, float(p.engagement_weight))
            weights.append(w)
            scores.append(ext.sentiment_score)
            if ext.direction == "BULLISH":
                bull_cnt[idx] += 1
            elif ext.direction == "BEARISH":
                bear_cnt[idx] += 1
        post_cnt[idx] = len(scores)
        if weights:
            sent_w[idx] = float(np.average(scores, weights=weights))

    for idx, bucket in news_buckets.items():
        nscores = [x.sentiment_score for x in bucket if isinstance(x, PostExtraction)]
        news_cnt[idx] = len(nscores)
        if nscores:
            news_s[idx] = float(np.mean(nscores))

    # Price / Technical features (strictly causal)
    close = df["close"].astype(float)
    df["ret_lag1"] = close.pct_change(1).fillna(0.0)
    df["ret_lag3"] = close.pct_change(3).fillna(0.0)
    df["ret_lag6"] = close.pct_change(6).fillna(0.0)
    df["vol_6"] = df["ret_lag1"].rolling(6, min_periods=2).std().fillna(df["ret_lag1"].std() or 0.01)
    df["rsi_14_norm"] = (compute_rsi(close, 14) - 50.0) / 50.0
    atr = compute_atr(df, 14)
    df["atr_pct"] = (atr / close.replace(0.0, np.nan)).fillna(0.01)
    vol_mean = df["volume"].rolling(12, min_periods=3).mean()
    vol_std = df["volume"].rolling(12, min_periods=3).std().replace(0.0, np.nan)
    df["volume_z"] = ((df["volume"] - vol_mean) / vol_std).fillna(0.0).clip(-4.0, 4.0)
    df["range_pct"] = ((df["high"] - df["low"]) / close.replace(0.0, np.nan)).fillna(0.0)
    df["exchange_is_krx"] = 1.0 if exchange == "KRX" else 0.0

    # Sentiment features (carry news smoothly with exponential decay; causal rolling only)
    df["post_count"] = post_cnt
    df["log_post_count"] = np.log1p(post_cnt)
    df["sent_social_raw"] = sent_w
    # Smooth bar-level social score so zero-post quiet bars decay smoothly instead of jumping to 0
    s_series = pd.Series(sent_w)
    df["sent_social_w"] = s_series.ewm(halflife=2, adjust=False).mean()
    df["sent_social_ma3"] = s_series.rolling(3, min_periods=1).mean()
    prior_ma = s_series.shift(3).rolling(6, min_periods=1).mean().fillna(0.0)
    df["sent_velocity"] = df["sent_social_ma3"] - prior_ma

    # Forward-decayed news sentiment (news stays relevant for ~1 trading day)
    decayed_news = np.zeros(n)
    cur_n = 0.0
    for i in range(n):
        if news_cnt[i] > 0:
            cur_n = 0.55 * news_s[i] + 0.45 * cur_n
        else:
            cur_n *= 0.88
        decayed_news[i] = cur_n
    df["sent_news"] = decayed_news
    df["retail_news_div"] = df["sent_social_w"] - df["sent_news"]

    pc_s = pd.Series(post_cnt)
    pc_mu = pc_s.rolling(12, min_periods=3).mean()
    pc_sd = pc_s.rolling(12, min_periods=3).std().replace(0.0, np.nan)
    df["buzz_z"] = ((pc_s - pc_mu) / pc_sd).fillna(0.0).clip(-4.0, 4.0)
    denom = bull_cnt + bear_cnt + 1.0
    df["bull_bear_imbalance"] = (bull_cnt - bear_cnt) / denom

    # Target: next bar return (strictly future relative to row t)
    df["target_ret_next"] = close.shift(-1) / close - 1.0
    df["ticker"] = ticker
    df["exchange"] = exchange
    return df

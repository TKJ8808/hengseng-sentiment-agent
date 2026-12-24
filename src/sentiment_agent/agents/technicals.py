"""Technical indicators and hybrid (market + crowd-mentioned) support/resistance levels."""

from __future__ import annotations

from typing import List, Optional

import numpy as np
import pandas as pd

from sentiment_agent.models import PriceBar, SupportResistance


def compute_rsi(closes: pd.Series, period: int = 14) -> pd.Series:
    delta = closes.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=1).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=1).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(50.0).clip(0.0, 100.0)


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=1).mean()


def _cluster_levels(levels: List[float], ref_price: float, tol_pct: float = 0.012) -> List[float]:
    if not levels:
        return []
    levels_sorted = sorted(levels)
    clusters: List[List[float]] = [[levels_sorted[0]]]
    for lvl in levels_sorted[1:]:
        if abs(lvl - clusters[-1][-1]) <= ref_price * tol_pct:
            clusters[-1].append(lvl)
        else:
            clusters.append([lvl])
    # Sort clusters by touch count desc, return centroids
    clusters.sort(key=len, reverse=True)
    return [float(np.mean(c)) for c in clusters]


def compute_support_resistance(
    bars: List[PriceBar],
    crowd_mentioned_prices: Optional[List[float]] = None,
    currency: str = "HKD",
) -> SupportResistance:
    """
    Combine classic Floor Pivot Points (from recent range), fractal swing highs/lows,
    and retail crowd-mentioned target prices into unified Support/Resistance levels.
    """
    if not bars:
        return SupportResistance()

    digits = 0 if currency == "KRW" else 2
    df = pd.DataFrame([b.model_dump() for b in bars]).sort_values("timestamp_utc").reset_index(drop=True)
    cur_price = float(df["close"].iloc[-1])

    # Use last ~1-2 trading days for classic Pivot calculation
    recent = df.tail(min(len(df), 12))
    r_high = float(recent["high"].max())
    r_low = float(recent["low"].min())
    r_close = float(recent["close"].iloc[-1])
    pivot = (r_high + r_low + r_close) / 3.0
    r1 = 2.0 * pivot - r_low
    s1 = 2.0 * pivot - r_high
    r2 = pivot + (r_high - r_low)
    s2 = pivot - (r_high - r_low)

    # Swing highs/lows across full window (fractal order 2)
    window = df.tail(min(len(df), 120)).reset_index(drop=True)
    swings_low: List[float] = []
    swings_high: List[float] = []
    for i in range(2, len(window) - 2):
        lo = float(window["low"].iloc[i])
        hi = float(window["high"].iloc[i])
        if lo <= float(window["low"].iloc[i - 2 : i + 3].min()):
            swings_low.append(lo)
        if hi >= float(window["high"].iloc[i - 2 : i + 3].max()):
            swings_high.append(hi)

    support_candidates = [v for v in (swings_low + [s1, s2]) if v < cur_price]
    resistance_candidates = [v for v in (swings_high + [r1, r2]) if v > cur_price]

    supports = sorted(_cluster_levels(support_candidates, cur_price), reverse=True)[:3]
    resistances = sorted(_cluster_levels(resistance_candidates, cur_price))[:3]

    # Fallbacks when price is at exact new high/low
    atr_series = compute_atr(df, period=14)
    atr_val = float(atr_series.iloc[-1]) if len(atr_series) else cur_price * 0.015
    rsi_val = float(compute_rsi(df["close"], period=14).iloc[-1])

    if not supports:
        supports = [cur_price - atr_val * 1.5, cur_price - atr_val * 3.0]
    if not resistances:
        resistances = [cur_price + atr_val * 1.5, cur_price + atr_val * 3.0]

    crowd = [p for p in (crowd_mentioned_prices or []) if cur_price * 0.65 <= p <= cur_price * 1.45]
    c_low = round(float(np.percentile(crowd, 15)), digits) if len(crowd) >= 3 else (round(min(crowd), digits) if crowd else None)
    c_med = round(float(np.median(crowd)), digits) if crowd else None
    c_high = round(float(np.percentile(crowd, 85)), digits) if len(crowd) >= 3 else (round(max(crowd), digits) if crowd else None)

    return SupportResistance(
        support_levels=[round(v, digits) for v in supports],
        resistance_levels=[round(v, digits) for v in resistances],
        pivot=round(pivot, digits),
        r1=round(r1, digits),
        s1=round(s1, digits),
        r2=round(r2, digits),
        s2=round(s2, digits),
        crowd_target_low=c_low,
        crowd_target_high=c_high,
        crowd_target_median=c_med,
        atr_14=round(atr_val, digits),
        rsi_14=round(rsi_val, 2),
    )

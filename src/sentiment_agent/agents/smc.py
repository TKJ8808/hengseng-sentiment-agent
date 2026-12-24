"""
Smart Money Concepts (SMC) structural analysis engine.

Detects strictly causal (no look-ahead) institutional market structure primitives:
- Fractal swing highs / lows (HH, HL, LH, LL)
- Break of Structure (BOS) & Change of Character (CHoCH) with volume confirmation
- Bullish & Bearish Order Blocks (OB) with mitigation & time-decay strength scoring
- Fair Value Gaps (FVG) with fill/mitigation %
- Equal Highs / Equal Lows (EQH / EQL) liquidity pools
- Premium / Equilibrium / Discount dealing range mapping
"""

from __future__ import annotations

from typing import List, Tuple

import numpy as np
import pandas as pd

from sentiment_agent.agents.technicals import compute_atr
from sentiment_agent.models import PriceBar, SMCAnalysis, SMCZone, StructureEvent


def _round_px(val: float, digits: int) -> float:
    return round(float(val), digits)


def _find_swings(df: pd.DataFrame, order: int = 2) -> Tuple[List[Tuple[int, float]], List[Tuple[int, float]]]:
    """Return confirmed fractal (bar_idx, price) lists for swing highs and swing lows."""
    highs: List[Tuple[int, float]] = []
    lows: List[Tuple[int, float]] = []
    n = len(df)
    if n < 2 * order + 1:
        return highs, lows

    h_arr = df["high"].to_numpy(dtype=float)
    l_arr = df["low"].to_numpy(dtype=float)
    for i in range(order, n - order):
        if h_arr[i] >= np.max(h_arr[i - order : i + order + 1]) and h_arr[i] > h_arr[i - 1]:
            highs.append((i, float(h_arr[i])))
        if l_arr[i] <= np.min(l_arr[i - order : i + order + 1]) and l_arr[i] < l_arr[i - 1]:
            lows.append((i, float(l_arr[i])))
    return highs, lows


def _detect_structure_events(
    df: pd.DataFrame,
    swing_highs: List[Tuple[int, float]],
    swing_lows: List[Tuple[int, float]],
    digits: int,
) -> Tuple[List[StructureEvent], str]:
    """
    Walk forward bar-by-bar using ONLY already-confirmed swings (confirmed after `order=2`
    subsequent bars) to detect BOS and CHoCH strictly without look-ahead bias.
    """
    n = len(df)
    closes = df["close"].to_numpy(dtype=float)
    vols = df["volume"].to_numpy(dtype=float)
    ts_list = list(df["timestamp_utc"])
    vol_ma = pd.Series(vols).rolling(20, min_periods=5).mean().to_numpy(dtype=float)

    # Index confirmed swings by the bar at which they become known (swing_idx + 2)
    confirm_h: dict[int, Tuple[int, float]] = {idx + 2: (idx, px) for idx, px in swing_highs if idx + 2 < n}
    confirm_l: dict[int, Tuple[int, float]] = {idx + 2: (idx, px) for idx, px in swing_lows if idx + 2 < n}

    last_sh: Tuple[int, float] | None = None
    last_sl: Tuple[int, float] | None = None
    broken_sh: set[int] = set()
    broken_sl: set[int] = set()
    trend = "RANGING"
    events: List[StructureEvent] = []

    for i in range(n):
        if i in confirm_h:
            last_sh = confirm_h[i]
        if i in confirm_l:
            last_sl = confirm_l[i]

        vol_ratio = vols[i] / vol_ma[i] if (vol_ma[i] > 0 and not np.isnan(vol_ma[i])) else 1.0
        vol_ok = bool(vol_ratio >= 1.15)

        if last_sh is not None and last_sh[0] not in broken_sh and closes[i] > last_sh[1]:
            ev_type = "CHoCH" if trend == "BEARISH" else "BOS"
            broken_sh.add(last_sh[0])
            trend = "BULLISH"
            events.append(
                StructureEvent(
                    event_type=ev_type,
                    direction="BULLISH",
                    price=_round_px(last_sh[1], digits),
                    timestamp_utc=ts_list[i],
                    vol_confirmed=vol_ok,
                    volume_ratio=round(float(vol_ratio), 2),
                )
            )

        if last_sl is not None and last_sl[0] not in broken_sl and closes[i] < last_sl[1]:
            ev_type = "CHoCH" if trend == "BULLISH" else "BOS"
            broken_sl.add(last_sl[0])
            trend = "BEARISH"
            events.append(
                StructureEvent(
                    event_type=ev_type,
                    direction="BEARISH",
                    price=_round_px(last_sl[1], digits),
                    timestamp_utc=ts_list[i],
                    vol_confirmed=vol_ok,
                    volume_ratio=round(float(vol_ratio), 2),
                )
            )

    return events, trend


def _detect_order_blocks(
    df: pd.DataFrame,
    atr: np.ndarray,
    digits: int,
) -> List[SMCZone]:
    """
    Detect Bullish & Bearish Order Blocks:
    - Bullish OB: last down-close candle preceding a sharp upside displacement (> 1.15*ATR)
    - Bearish OB: last up-close candle preceding a sharp downside displacement (> 1.15*ATR)
    Tracks mitigation (whether subsequent close violated the zone) and time-decayed strength.
    """
    n = len(df)
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    vols = df["volume"].to_numpy(dtype=float)
    ts_list = list(df["timestamp_utc"])
    vol_ma = float(np.nanmedian(vols)) if n else 1.0

    obs: List[SMCZone] = []
    for i in range(1, n - 2):
        ref_atr = max(1e-6, float(atr[i]))
        move_up = closes[i + 1] - opens[i + 1]
        move_dn = opens[i + 1] - closes[i + 1]
        # Strong 2-bar follow-through displacement counts as well
        imp_up = max(move_up, closes[i + 2] - opens[i + 1])
        imp_dn = max(move_dn, opens[i + 1] - closes[i + 2])

        if closes[i] < opens[i] and imp_up >= 1.25 * ref_atr and closes[i + 1] > highs[i]:
            z_lo, z_hi = float(lows[i]), float(highs[i])
            mitigated = bool(np.any(closes[i + 2 :] < z_lo))
            fill_pct = 100.0 if mitigated else (
                round(min(100.0, max(0.0, (z_hi - float(np.min(lows[i + 2 :]))) / max(1e-6, z_hi - z_lo) * 100.0)), 1)
                if i + 2 < n else 0.0
            )
            age = max(0, n - 1 - i)
            vol_boost = min(25.0, (vols[i] / max(1.0, vol_ma)) * 12.0)
            imp_boost = min(35.0, (imp_up / ref_atr) * 14.0)
            decay = float(np.exp(-age / 90.0))
            strength = round(min(100.0, (40.0 + vol_boost + imp_boost) * decay * (0.45 if mitigated else 1.0)), 1)
            obs.append(
                SMCZone(
                    zone_type="OB",
                    direction="BULLISH",
                    low=_round_px(z_lo, digits),
                    high=_round_px(z_hi, digits),
                    timestamp_utc=ts_list[i],
                    mitigated=mitigated,
                    fill_pct=fill_pct,
                    strength=strength,
                )
            )
        elif closes[i] > opens[i] and imp_dn >= 1.25 * ref_atr and closes[i + 1] < lows[i]:
            z_lo, z_hi = float(lows[i]), float(highs[i])
            mitigated = bool(np.any(closes[i + 2 :] > z_hi))
            fill_pct = 100.0 if mitigated else (
                round(min(100.0, max(0.0, (float(np.max(highs[i + 2 :])) - z_lo) / max(1e-6, z_hi - z_lo) * 100.0)), 1)
                if i + 2 < n else 0.0
            )
            age = max(0, n - 1 - i)
            vol_boost = min(25.0, (vols[i] / max(1.0, vol_ma)) * 12.0)
            imp_boost = min(35.0, (imp_dn / ref_atr) * 14.0)
            decay = float(np.exp(-age / 90.0))
            strength = round(min(100.0, (40.0 + vol_boost + imp_boost) * decay * (0.45 if mitigated else 1.0)), 1)
            obs.append(
                SMCZone(
                    zone_type="OB",
                    direction="BEARISH",
                    low=_round_px(z_lo, digits),
                    high=_round_px(z_hi, digits),
                    timestamp_utc=ts_list[i],
                    mitigated=mitigated,
                    fill_pct=fill_pct,
                    strength=strength,
                )
            )

    # Prefer active (unmitigated) zones sorted by strength descending, keep recent cap
    active = sorted([z for z in obs if not z.mitigated], key=lambda z: z.strength, reverse=True)
    mit = sorted([z for z in obs if z.mitigated], key=lambda z: z.timestamp_utc, reverse=True)
    return (active[:6] + mit[:2])


def _detect_fvgs(df: pd.DataFrame, atr: np.ndarray, digits: int) -> List[SMCZone]:
    """Detect 3-candle Fair Value Gaps (imbalances) with mitigation/fill %."""
    n = len(df)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    ts_list = list(df["timestamp_utc"])
    fvgs: List[SMCZone] = []

    for i in range(2, n):
        min_gap = max(1e-6, float(atr[i]) * 0.20)
        # Bullish FVG: bar[i].low > bar[i-2].high
        if lows[i] - highs[i - 2] >= min_gap:
            g_lo, g_hi = float(highs[i - 2]), float(lows[i])
            if i + 1 < n:
                min_after = float(np.min(lows[i + 1 :]))
                fill_pct = max(0.0, min(100.0, (g_hi - min_after) / max(1e-6, g_hi - g_lo) * 100.0))
            else:
                fill_pct = 0.0
            mitigated = bool(fill_pct >= 99.0)
            age = max(0, n - 1 - i)
            strength = round(min(100.0, (1.0 - fill_pct / 120.0) * 100.0 * float(np.exp(-age / 75.0))), 1)
            fvgs.append(
                SMCZone(
                    zone_type="FVG",
                    direction="BULLISH",
                    low=_round_px(g_lo, digits),
                    high=_round_px(g_hi, digits),
                    timestamp_utc=ts_list[i],
                    mitigated=mitigated,
                    fill_pct=round(fill_pct, 1),
                    strength=strength,
                )
            )
        # Bearish FVG: bar[i].high < bar[i-2].low
        elif lows[i - 2] - highs[i] >= min_gap:
            g_lo, g_hi = float(highs[i]), float(lows[i - 2])
            if i + 1 < n:
                max_after = float(np.max(highs[i + 1 :]))
                fill_pct = max(0.0, min(100.0, (max_after - g_lo) / max(1e-6, g_hi - g_lo) * 100.0))
            else:
                fill_pct = 0.0
            mitigated = bool(fill_pct >= 99.0)
            age = max(0, n - 1 - i)
            strength = round(min(100.0, (1.0 - fill_pct / 120.0) * 100.0 * float(np.exp(-age / 75.0))), 1)
            fvgs.append(
                SMCZone(
                    zone_type="FVG",
                    direction="BEARISH",
                    low=_round_px(g_lo, digits),
                    high=_round_px(g_hi, digits),
                    timestamp_utc=ts_list[i],
                    mitigated=mitigated,
                    fill_pct=round(fill_pct, 1),
                    strength=strength,
                )
            )

    active = sorted([z for z in fvgs if not z.mitigated], key=lambda z: z.strength, reverse=True)
    return active[:6]


def _detect_liquidity_pools(
    swing_highs: List[Tuple[int, float]],
    swing_lows: List[Tuple[int, float]],
    ref_price: float,
    digits: int,
    tol_pct: float = 0.0038,
) -> Tuple[List[float], List[float]]:
    """Cluster nearby swing highs (EQH) and lows (EQL) representing resting stop liquidity."""
    def _cluster(pts: List[Tuple[int, float]]) -> List[float]:
        vals = sorted(p for _, p in pts)
        if len(vals) < 2:
            return []
        clusters: List[List[float]] = [[vals[0]]]
        for v in vals[1:]:
            if abs(v - clusters[-1][-1]) <= ref_price * tol_pct:
                clusters[-1].append(v)
            else:
                clusters.append([v])
        pools = [float(np.mean(c)) for c in clusters if len(c) >= 2]
        return [_round_px(p, digits) for p in pools]

    eqh = sorted(_cluster(swing_highs), reverse=True)[:3]
    eql = sorted(_cluster(swing_lows))[:3]
    return eqh, eql


def compute_smc_analysis(bars: List[PriceBar], currency: str = "HKD") -> SMCAnalysis:
    """Run complete Smart Money Concepts analysis on a ticker's UTC-sorted OHLCV bars."""
    if len(bars) < 12:
        return SMCAnalysis()

    digits = 0 if currency == "KRW" else 2
    df = pd.DataFrame([b.model_dump() for b in bars]).sort_values("timestamp_utc").reset_index(drop=True)
    # Use recent ~120 bars for clean, relevant institutional structure
    df = df.tail(min(len(df), 120)).reset_index(drop=True)

    cur_price = float(df["close"].iloc[-1])
    atr = compute_atr(df, period=14).to_numpy(dtype=float)

    swing_h, swing_l = _find_swings(df, order=2)
    events, trend = _detect_structure_events(df, swing_h, swing_l, digits)
    order_blocks = _detect_order_blocks(df, atr, digits)
    fvgs = _detect_fvgs(df, atr, digits)
    eqh, eql = _detect_liquidity_pools(swing_h, swing_l, cur_price, digits)

    # Premium / Discount dealing range from recent 60 bars
    rng_df = df.tail(min(len(df), 60))
    r_high = float(rng_df["high"].max())
    r_low = float(rng_df["low"].min())
    eq = (r_high + r_low) / 2.0
    pos_pct = ((cur_price - r_low) / max(1e-6, r_high - r_low)) * 100.0
    pos_pct = max(0.0, min(100.0, pos_pct))
    if pos_pct >= 62.0:
        zone_lbl = "PREMIUM"
    elif pos_pct <= 38.0:
        zone_lbl = "DISCOUNT"
    else:
        zone_lbl = "EQUILIBRIUM"

    active_bull_obs = [z for z in order_blocks if not z.mitigated and z.direction == "BULLISH" and z.high <= cur_price * 1.01]
    active_bear_obs = [z for z in order_blocks if not z.mitigated and z.direction == "BEARISH" and z.low >= cur_price * 0.99]

    # Map SMC structure bias cleanly
    if trend == "BULLISH" and zone_lbl != "PREMIUM":
        bias = "BULLISH"
    elif trend == "BEARISH" and zone_lbl != "DISCOUNT":
        bias = "BEARISH"
    else:
        bias = trend if trend in ("BULLISH", "BEARISH") else "RANGING"

    return SMCAnalysis(
        structure_bias=bias,
        range_low=_round_px(r_low, digits),
        range_high=_round_px(r_high, digits),
        equilibrium=_round_px(eq, digits),
        price_zone=zone_lbl,
        range_position_pct=round(pos_pct, 1),
        order_blocks=order_blocks,
        fair_value_gaps=fvgs,
        structure_events=events[-6:],
        eqh_liquidity=eqh,
        eql_liquidity=eql,
        nearest_bull_ob=max(active_bull_obs, key=lambda z: z.high, default=None),
        nearest_bear_ob=min(active_bear_obs, key=lambda z: z.low, default=None),
    )

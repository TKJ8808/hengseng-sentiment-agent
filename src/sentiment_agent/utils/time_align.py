"""UTC timestamp normalization and leak-free alignment to HKEX/KRX price bars."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from typing import Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

import pandas as pd

from sentiment_agent.config import ExchangeConfig


def to_utc(dt: datetime | str | int | float, source_tz: str = "UTC") -> datetime:
    """Convert any datetime, ISO string, or unix timestamp to timezone-aware UTC."""
    if isinstance(dt, (int, float)):
        # Handle millisecond epoch timestamps
        if dt > 1e12:
            dt = dt / 1000.0
        return datetime.fromtimestamp(float(dt), tz=timezone.utc)
    if isinstance(dt, str):
        raw = dt.strip().replace("Z", "+00:00")
        # Handle Naver style "2026.12.24 14:35" or "2026.12.24"
        raw_norm = raw.replace(".", "-") if "." in raw[:10] else raw
        try:
            parsed = datetime.fromisoformat(raw_norm)
        except ValueError:
            parsed = pd.to_datetime(raw_norm, utc=False).to_pydatetime()
        dt = parsed
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ZoneInfo(source_tz)).astimezone(timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_hhmm(value: str) -> time:
    hh, mm = value.split(":")
    return time(int(hh), int(mm))


def is_market_open_utc(ts_utc: datetime, exchange_cfg: ExchangeConfig) -> bool:
    """Return True if UTC timestamp falls inside an exchange's regular trading session."""
    local_dt = ts_utc.astimezone(ZoneInfo(exchange_cfg.timezone))
    if local_dt.weekday() >= 5:  # Sat/Sun
        return False
    cur_t = local_dt.time()
    for start_str, end_str in exchange_cfg.sessions:
        start_t = _parse_hhmm(start_str)
        end_t = _parse_hhmm(end_str)
        if start_t <= cur_t < end_t:
            return True
    return False


def generate_trading_bar_closes_utc(
    exchange_cfg: ExchangeConfig,
    end_utc: datetime,
    lookback_days: int = 10,
    interval: str = "1h",
) -> List[datetime]:
    """Generate realistic trading bar close timestamps in UTC for an exchange."""
    tz = ZoneInfo(exchange_cfg.timezone)
    end_local = end_utc.astimezone(tz)
    step = timedelta(hours=1) if interval == "1h" else timedelta(days=1)

    bars: List[datetime] = []
    # Walk back enough calendar days to guarantee >= lookback_days trading days
    start_date = end_local.date() - timedelta(days=int(lookback_days * 1.7) + 4)
    day = start_date
    while day <= end_local.date():
        if day.weekday() < 5:
            if interval == "1d":
                close_str = exchange_cfg.sessions[-1][1]
                close_dt = datetime.combine(day, _parse_hhmm(close_str), tzinfo=tz).astimezone(timezone.utc)
                if close_dt <= end_utc:
                    bars.append(close_dt)
            else:
                for start_s, end_s in exchange_cfg.sessions:
                    s_dt = datetime.combine(day, _parse_hhmm(start_s), tzinfo=tz)
                    e_dt = datetime.combine(day, _parse_hhmm(end_s), tzinfo=tz)
                    cur = s_dt + step
                    while cur <= e_dt:
                        cur_utc = cur.astimezone(timezone.utc)
                        if cur_utc <= end_utc:
                            bars.append(cur_utc)
                        cur += step
                    # Partial trailing bar (e.g., 11:30-12:00 HKT)
                    if (cur - step) < e_dt:
                        e_utc = e_dt.astimezone(timezone.utc)
                        if e_utc <= end_utc:
                            bars.append(e_utc)
        day += timedelta(days=1)

    bars = sorted(set(bars))
    # Keep last lookback_days worth of trading dates
    unique_dates = sorted({b.astimezone(tz).date() for b in bars})
    keep_dates = set(unique_dates[-lookback_days:])
    return [b for b in bars if b.astimezone(tz).date() in keep_dates]


def align_event_to_next_bar_idx(
    event_ts_utc: datetime,
    sorted_bar_closes_utc: List[datetime],
) -> Optional[int]:
    """
    Leak-free causal alignment:
    Assigns an event (post or news item) strictly to the FIRST bar close >= event_ts_utc.
    Events posted after close / over weekends automatically roll forward into the next
    trading session bar, preventing look-ahead leakage into already-closed bars.
    Returns None if the event occurred after the last available bar.
    """
    if not sorted_bar_closes_utc:
        return None
    ts = to_utc(event_ts_utc)
    # Binary search for first bar_close >= ts
    lo, hi = 0, len(sorted_bar_closes_utc)
    while lo < hi:
        mid = (lo + hi) // 2
        if sorted_bar_closes_utc[mid] < ts:
            lo = mid + 1
        else:
            hi = mid
    if lo >= len(sorted_bar_closes_utc):
        return None
    return lo


def next_trading_day_label(last_bar_utc: datetime, exchange_cfg: ExchangeConfig) -> str:
    """Compute the next weekday trading date label in the exchange's local timezone."""
    tz = ZoneInfo(exchange_cfg.timezone)
    d = last_bar_utc.astimezone(tz).date() + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return f"{d.isoformat()} ({exchange_cfg.timezone.split('/')[-1]} close)"


def bucket_events_by_bar(
    events: Iterable[Tuple[datetime, object]],
    sorted_bar_closes_utc: List[datetime],
) -> dict[int, list[object]]:
    """Group arbitrary (timestamp_utc, payload) events by causal bar index."""
    buckets: dict[int, list[object]] = {}
    for ts, payload in events:
        idx = align_event_to_next_bar_idx(ts, sorted_bar_closes_utc)
        if idx is not None:
            buckets.setdefault(idx, []).append(payload)
    return buckets

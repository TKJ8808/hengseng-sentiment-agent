"""
Session-Aware APAC Trading Calendar (HKEX & KRX / Nextrade).

Explicitly handles:
- HKEX regular sessions: 09:30–12:00 HKT, LUNCH BREAK 12:00–13:00 HKT, 13:00–16:00 HKT.
- KRX regime shift on 2026-09-14:
  - `pre_2026_09_14_regular`: 09:00–15:30 KST
  - `post_2026_09_14_extended`: Nextrade pre-market 08:00–08:50 + KRX regular 09:00–15:30
    + KRX after-market through 20:00 KST (primary cash close anchored at 15:30 KST).
- Weekend & major 2025–2026 HK/KR holiday roll-forward so after-hours chatter ALWAYS
  maps causally to the next open trading session.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Dict, Set, Tuple

HKT = timezone(timedelta(hours=8))
KST = timezone(timedelta(hours=9))
KRX_EXTENDED_START = date(2026, 9, 14)

HKEX_HOLIDAYS: Set[date] = {
    date(2025, 1, 1), date(2025, 1, 29), date(2025, 1, 30), date(2025, 1, 31),
    date(2025, 4, 4), date(2025, 4, 18), date(2025, 4, 21), date(2025, 5, 1),
    date(2025, 5, 5), date(2025, 7, 1), date(2025, 10, 1), date(2025, 10, 7),
    date(2025, 10, 29), date(2025, 12, 25), date(2025, 12, 26),
    date(2026, 1, 1), date(2026, 2, 17), date(2026, 2, 18), date(2026, 2, 19),
    date(2026, 4, 3), date(2026, 4, 6), date(2026, 5, 1), date(2026, 5, 25),
    date(2026, 6, 19), date(2026, 7, 1), date(2026, 10, 1), date(2026, 10, 19),
    date(2026, 12, 25),
}

KRX_HOLIDAYS: Set[date] = {
    date(2025, 1, 1), date(2025, 1, 28), date(2025, 1, 29), date(2025, 1, 30),
    date(2025, 3, 3), date(2025, 5, 5), date(2025, 5, 6), date(2025, 6, 6),
    date(2025, 8, 15), date(2025, 10, 3), date(2025, 10, 6), date(2025, 10, 7),
    date(2025, 10, 8), date(2025, 10, 9), date(2025, 12, 25), date(2025, 12, 31),
    date(2026, 1, 1), date(2026, 2, 16), date(2026, 2, 17), date(2026, 2, 18),
    date(2026, 3, 2), date(2026, 5, 5), date(2026, 5, 25), date(2026, 8, 17),
    date(2026, 9, 24), date(2026, 9, 25), date(2026, 10, 5), date(2026, 10, 9),
    date(2026, 12, 25), date(2026, 12, 31),
}


def is_trading_day(d: date, exchange: str) -> bool:
    if d.weekday() >= 5:
        return False
    hols = HKEX_HOLIDAYS if exchange.upper() == "HKEX" else KRX_HOLIDAYS
    return d not in hols


def next_trading_date(d: date, exchange: str) -> date:
    cur = d
    while not is_trading_day(cur, exchange):
        cur += timedelta(days=1)
    return cur


def krx_regime_tag(d: date) -> str:
    return "post_2026_09_14_extended" if d >= KRX_EXTENDED_START else "pre_2026_09_14_regular"


def classify_session_state(ts_utc: datetime, exchange: str) -> Dict[str, str]:
    """Classify a UTC timestamp into session phase & regime tag."""
    dt = ts_utc if ts_utc.tzinfo is not None else ts_utc.replace(tzinfo=timezone.utc)
    ex = exchange.upper()
    if ex == "HKEX":
        loc = dt.astimezone(HKT)
        d, t = loc.date(), loc.time()
        if not is_trading_day(d, ex):
            phase = "HOLIDAY_OR_WEEKEND"
        elif time(9, 30) <= t < time(12, 0):
            phase = "REGULAR_AM"
        elif time(12, 0) <= t < time(13, 0):
            phase = "LUNCH_BREAK"
        elif time(13, 0) <= t <= time(16, 0):
            phase = "REGULAR_PM"
        elif t < time(9, 30):
            phase = "PRE_OPEN"
        else:
            phase = "AFTER_CLOSE"
        return {"exchange": ex, "local_date": d.isoformat(), "phase": phase, "regime": "hkex_standard"}

    loc = dt.astimezone(KST)
    d, t = loc.date(), loc.time()
    regime = krx_regime_tag(d)
    if not is_trading_day(d, ex):
        phase = "HOLIDAY_OR_WEEKEND"
    elif time(9, 0) <= t <= time(15, 30):
        phase = "REGULAR"
    elif d >= KRX_EXTENDED_START and time(8, 0) <= t < time(9, 0):
        phase = "NEXTRADE_PRE_MARKET"
    elif d >= KRX_EXTENDED_START and time(15, 30) < t <= time(20, 0):
        phase = "KRX_AFTER_MARKET"
    elif t < time(9, 0):
        phase = "PRE_OPEN"
    else:
        phase = "AFTER_CLOSE"
    return {"exchange": ex, "local_date": d.isoformat(), "phase": phase, "regime": regime}


def assign_causal_target_close_date(ts_utc: datetime, exchange: str) -> Tuple[str, str]:
    """
    Map any timestamp causally to the FIRST regular cash-session close date (`YYYY-MM-DD`)
    whose close occurs strictly AFTER the timestamp, returning `(target_date, regime_tag)`.
    """
    dt = ts_utc if ts_utc.tzinfo is not None else ts_utc.replace(tzinfo=timezone.utc)
    ex = exchange.upper()
    loc = dt.astimezone(HKT if ex == "HKEX" else KST)
    close_t = time(16, 0) if ex == "HKEX" else time(15, 30)
    cand = loc.date()
    if is_trading_day(cand, ex) and loc.time() < close_t:
        target = cand
    else:
        target = next_trading_date(cand + timedelta(days=1), ex)
    regime = "hkex_standard" if ex == "HKEX" else krx_regime_tag(target)
    return target.isoformat(), regime

"""Tests for UTC alignment and zero look-ahead leakage."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.config import load_universe
from sentiment_agent.utils.time_align import (
    align_event_to_next_bar_idx,
    generate_trading_bar_closes_utc,
    is_market_open_utc,
    to_utc,
)


class TestTimeAlign(unittest.TestCase):
    def setUp(self) -> None:
        self.universe = load_universe(Path(__file__).resolve().parents[1] / "config" / "universe.yaml")

    def test_naver_kst_timestamp_conversion(self) -> None:
        # 2026-12-24 10:30 KST (UTC+9) == 01:30 UTC
        dt = to_utc("2026.12.24 10:30", source_tz="Asia/Seoul")
        self.assertEqual(dt, datetime(2026, 12, 24, 1, 30, tzinfo=timezone.utc))

    def test_hkex_hkt_lunch_break_closed(self) -> None:
        hkex = self.universe.exchanges["HKEX"]
        # 12:30 HKT on Thursday 2026-12-24 is 04:30 UTC (lunch break)
        lunch_utc = datetime(2026, 12, 24, 4, 30, tzinfo=timezone.utc)
        self.assertFalse(is_market_open_utc(lunch_utc, hkex))
        # 10:00 HKT is 02:00 UTC (morning session open)
        open_utc = datetime(2026, 12, 24, 2, 0, tzinfo=timezone.utc)
        self.assertTrue(is_market_open_utc(open_utc, hkex))

    def test_causal_roll_forward_no_leakage(self) -> None:
        hkex = self.universe.exchanges["HKEX"]
        bars = generate_trading_bar_closes_utc(
            hkex, end_utc=datetime(2026, 12, 24, 9, 0, tzinfo=timezone.utc), lookback_days=5, interval="1h"
        )
        self.assertGreater(len(bars), 10)
        # An event posted 1 minute AFTER bar[3] must map to bar[4], NEVER bar[3]
        after_b3 = bars[3].replace(minute=bars[3].minute + 1) if bars[3].minute < 59 else bars[3]
        if after_b3 > bars[3]:
            idx = align_event_to_next_bar_idx(after_b3, bars)
            self.assertEqual(idx, 4)
        # Exact boundary event maps to that bar close
        self.assertEqual(align_event_to_next_bar_idx(bars[2], bars), 2)
        # Event after last available bar returns None
        self.assertIsNone(align_event_to_next_bar_idx(datetime(2027, 1, 1, tzinfo=timezone.utc), bars))


if __name__ == "__main__":
    unittest.main()

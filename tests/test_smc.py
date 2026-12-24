"""Unit tests for Smart Money Concepts (SMC) Order Blocks, FVG, BOS/CHoCH, and liquidity pools."""

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.smc import compute_smc_analysis
from sentiment_agent.models import PriceBar


def _make_bars(ohlcv_list):
    base = datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc)
    return [
        PriceBar(
            ticker="TEST.HK",
            exchange="HKEX",
            timestamp_utc=base + timedelta(hours=i),
            open=o, high=h, low=l, close=c, volume=v, interval="1h",
        )
        for i, (o, h, l, c, v) in enumerate(ohlcv_list)
    ]


class TestSMCAnalysis(unittest.TestCase):
    def test_detects_bullish_ob_fvg_and_bos(self) -> None:
        # Build a clean base, swing high, pullback, bearish OB candle, then strong bullish impulse creating FVG + BOS
        rows = [
            (100, 102, 99, 101, 1000),
            (101, 103, 100, 102, 1000),
            (102, 106, 101, 105, 1100),  # swing high ~106
            (105, 105.5, 102, 103, 950),
            (103, 103.5, 100, 101, 900),
            (101, 102, 98.5, 99, 920),   # swing low ~98.5
            (99, 101, 98.8, 100.5, 950),
            (100.5, 102, 100, 101, 980),
            (101, 102.5, 100.5, 101.5, 1000),
            # Bearish candle right before institutional displacement (Bullish OB candidate)
            (102, 102.5, 99.5, 100, 1800),
            # Huge bullish impulse bar
            (100.2, 109.5, 100.1, 109, 3200),
            # Continuation leaving Bullish FVG between bar[9].high=102.5 and bar[11].low=106.5
            (109, 112, 106.5, 111.5, 2200),
            (111.5, 113, 109, 112, 1600),
            (112, 114, 110.5, 113.5, 1500),
        ]
        smc = compute_smc_analysis(_make_bars(rows), currency="HKD")
        self.assertEqual(smc.structure_bias, "BULLISH")
        self.assertTrue(any(e.direction == "BULLISH" for e in smc.structure_events))
        self.assertTrue(any(z.zone_type == "OB" and z.direction == "BULLISH" and not z.mitigated for z in smc.order_blocks))
        self.assertTrue(any(z.zone_type == "FVG" and z.direction == "BULLISH" and not z.mitigated for z in smc.fair_value_gaps))
        self.assertEqual(smc.price_zone, "PREMIUM")
        self.assertGreater(smc.range_high, smc.equilibrium)
        self.assertLess(smc.range_low, smc.equilibrium)

    def test_detects_eqh_liquidity_pool(self) -> None:
        rows = [
            (100, 101, 99, 100.5, 1000),
            (100.5, 102, 100, 101.5, 1000),
            (101.5, 110.0, 101, 108, 1200),  # swing high 110.0
            (108, 108.5, 103, 104, 1000),
            (104, 104.5, 101, 102, 1000),
            (102, 103, 100.5, 102.5, 1000),
            (102.5, 106, 102, 105.5, 1000),
            (105.5, 110.2, 105, 107, 1300),  # equal high ~110.2 (0.18% diff)
            (107, 107.5, 104, 105, 1000),
            (105, 105.5, 102, 103, 1000),
            (103, 104, 101, 102, 1000),
            (102, 103, 100.5, 101.5, 1000),
        ]
        smc = compute_smc_analysis(_make_bars(rows), currency="HKD")
        self.assertTrue(len(smc.eqh_liquidity) >= 1)
        self.assertAlmostEqual(smc.eqh_liquidity[0], 110.1, delta=0.3)

    def test_short_series_returns_default_safe(self) -> None:
        smc = compute_smc_analysis(_make_bars([(10, 11, 9, 10.5, 100)] * 5), currency="HKD")
        self.assertEqual(smc.structure_bias, "RANGING")
        self.assertEqual(smc.order_blocks, [])


if __name__ == "__main__":
    unittest.main()

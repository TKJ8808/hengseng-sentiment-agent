"""Unit tests for news deduplication, Clark-West test, placebo & HAR volatility ablation."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.modeling.strict_ablation import (
    clark_west_test,
    dedup_news_items,
    run_strict_ablation,
)


class TestStrictAblation(unittest.TestCase):
    def test_dedup_news_removes_syndicated_duplicates(self) -> None:
        items = [
            {"title": "Tencent announces $1B share buyback plan today in HK"},
            {"title": "Tencent announces $1B share buyback plan today in HK (Reuters)"},
            {"title": "Samsung HBM3E passes qualification test"},
        ]
        kept, removed = dedup_news_items(items)
        self.assertEqual(len(kept), 2)
        self.assertEqual(removed, 1)

    def test_clark_west_detects_nested_improvement(self) -> None:
        rng = np.random.default_rng(4)
        sig = rng.normal(0.0, 0.01, 200)
        y = sig + rng.normal(0.0, 0.004, 200)
        p_rest = np.zeros_like(y)
        p_unrest = 0.9 * sig
        cw = clark_west_test(y, p_rest, p_unrest)
        self.assertTrue(cw.significant_p05)
        self.assertLess(cw.p_value_one_sided, 0.05)

    def test_run_strict_ablation_all_rows_and_volatility(self) -> None:
        rng = np.random.default_rng(11)
        ts_list = pd.date_range("2026-12-01", periods=40, freq="h", tz="UTC")
        rows = []
        for ts in ts_list:
            for tk, ex in [("0700.HK", "HKEX"), ("005930.KS", "KRX")]:
                sent = float(rng.normal(0.0, 0.4))
                cnt = float(max(0, int(abs(sent) * 10 + rng.integers(0, 4))))
                ret = float(rng.normal(0.0, 0.004 + 0.0012 * cnt))
                rows.append(
                    {
                        "timestamp_utc": ts,
                        "ticker": tk,
                        "exchange": ex,
                        "target_ret_next": ret,
                        "pred_tech": float(rng.normal(0.0, 0.002)),
                        "pred_sent_ensemble": float(rng.normal(0.0, 0.002)),
                        "sent_social_raw": sent,
                        "post_count": cnt,
                    }
                )
        df = pd.DataFrame(rows)
        rep = run_strict_ablation(df, df)
        self.assertEqual(len(rep.direction_rows), 5)
        self.assertEqual(len(rep.volatility_rows), 2)
        self.assertIn("CW=", rep.clark_west_sent_vs_tech.interpretation)


if __name__ == "__main__":
    unittest.main()

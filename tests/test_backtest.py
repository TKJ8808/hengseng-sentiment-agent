"""Unit tests for cost-aware OOS backtesting & moving-block bootstrap significance."""

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.modeling.backtest import run_cost_aware_backtest


class TestBacktest(unittest.TestCase):
    def _make_oos(self, edge: float = 0.004, n_bars: int = 60) -> pd.DataFrame:
        rng = np.random.default_rng(123)
        base = datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc)
        rows = []
        for i in range(n_bars):
            for tkr, ex in [("0700.HK", "HKEX"), ("005930.KS", "KRX")]:
                sig = 1.0 if (i % 3 != 0) else -1.0
                pred = sig * 0.002
                realized = sig * edge + rng.normal(0, 0.003)
                rows.append(
                    {
                        "timestamp_utc": base + timedelta(hours=i),
                        "ticker": tkr,
                        "exchange": ex,
                        "close": 100.0,
                        "target_ret_next": realized,
                        "pred_sent_ensemble": pred,
                    }
                )
        return pd.DataFrame(rows)

    def test_fees_reduce_net_below_gross_and_drawdown_non_positive(self) -> None:
        df = self._make_oos(edge=0.003, n_bars=60)
        bt = run_cost_aware_backtest(df, n_bootstrap=300, seed=7)
        self.assertGreater(bt.gross_return_pct, bt.net_return_pct)
        self.assertGreater(bt.total_fees_pct, 0.0)
        self.assertLessEqual(bt.max_drawdown_pct, 0.0)
        self.assertGreater(bt.trade_count, 0)
        self.assertEqual(len(bt.fee_sensitivity), 6)
        self.assertIsNotNone(bt.bootstrap)
        self.assertLessEqual(bt.bootstrap.dir_acc_ci95_low, bt.bootstrap.dir_acc_ci95_high)

    def test_strong_edge_is_statistically_significant(self) -> None:
        df = self._make_oos(edge=0.012, n_bars=80)
        bt = run_cost_aware_backtest(df, n_bootstrap=400, seed=7)
        self.assertGreater(bt.bootstrap.obs_dir_acc_pct, 75.0)
        self.assertLess(bt.bootstrap.p_value_dir_acc, 0.05)
        self.assertIn("SIGNIFICANT", bt.bootstrap.verdict)

    def test_fee_sweep_is_monotonically_non_increasing(self) -> None:
        df = self._make_oos(edge=0.001, n_bars=40)
        bt = run_cost_aware_backtest(df, n_bootstrap=200, seed=7)
        rets = [r["net_return_pct"] for r in bt.fee_sensitivity]
        for a, b in zip(rets, rets[1:]):
            self.assertGreaterEqual(a, b)


if __name__ == "__main__":
    unittest.main()

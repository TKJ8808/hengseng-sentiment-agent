"""Unit tests for institutional audit (DSR, beta-neutral alpha, APAC execution, data quality)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.modeling.institutional_audit import (
    _deflated_sharpe_ratio,
    run_institutional_audit,
)


class TestInstitutionalAudit(unittest.TestCase):
    def test_dsr_rewards_consistent_edge_and_penalizes_noise(self) -> None:
        rng = np.random.default_rng(1)
        noise = rng.normal(0.0, 0.01, size=200)
        edge = rng.normal(0.004, 0.005, size=200)
        _, dsr_noise, _, _ = _deflated_sharpe_ratio(noise, n_trials=6)
        _, dsr_edge, _, _ = _deflated_sharpe_ratio(edge, n_trials=6)
        self.assertGreater(dsr_edge, dsr_noise)
        self.assertGreaterEqual(dsr_edge, 0.90)

    def test_full_audit_runs_and_penalizes_realistic_friction(self) -> None:
        rng = np.random.default_rng(9)
        ts_list = pd.date_range("2026-12-01", periods=30, freq="h", tz="UTC")
        rows = []
        for ts in ts_list:
            mkt = float(rng.normal(0.0, 0.006))
            for tk, ex in [("0700.HK", "HKEX"), ("9988.HK", "HKEX"), ("005930.KS", "KRX"), ("000660.KS", "KRX")]:
                p = float(rng.normal(0.0, 0.003))
                rows.append(
                    {
                        "timestamp_utc": ts,
                        "ticker": tk,
                        "exchange": ex,
                        "close": 100.0,
                        "target_ret_next": mkt + float(rng.normal(0.0, 0.008)),
                        "pred_sent_ensemble": p,
                        "sent_social_raw": float(rng.normal(0.0, 0.3)),
                    }
                )
        df = pd.DataFrame(rows)
        audit = run_institutional_audit(df, df, n_trials=6)
        self.assertTrue(audit.data_quality.passed)
        self.assertEqual(len(audit.ticker_alpha), 4)
        self.assertEqual(len(audit.execution_models), 2)
        self.assertGreater(audit.execution_models[1].total_cost_pct, audit.execution_models[0].total_cost_pct)
        self.assertLess(audit.data_quality.effective_sample_size_est, audit.data_quality.total_rows)


if __name__ == "__main__":
    unittest.main()

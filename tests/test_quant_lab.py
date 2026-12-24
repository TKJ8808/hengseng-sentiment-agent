"""Unit tests for Quant Lab (meta-labeling, conformal, Brier, post-mortem, CAR) & Smart-Money divergence."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.ingestion.smart_money import _classify_divergence, build_smart_money_flows
from sentiment_agent.modeling.quant_lab import build_quant_lab


def _make_synthetic_frames(n_ts: int = 36) -> tuple[pd.DataFrame, pd.DataFrame, list]:
    rng = np.random.default_rng(7)
    ts_list = pd.date_range("2026-12-01", periods=n_ts, freq="h", tz="UTC")
    rows = []
    for ts in ts_list:
        for tk, ex in [("0700.HK", "HKEX"), ("005930.KS", "KRX"), ("000660.KS", "KRX")]:
            sent = float(rng.normal(0.0, 0.35))
            ret = 0.012 * sent + float(rng.normal(0.0, 0.008))
            rows.append(
                {
                    "timestamp_utc": ts,
                    "ticker": tk,
                    "exchange": ex,
                    "close": 100.0 if ex == "HKEX" else 50000.0,
                    "target_ret_next": ret,
                    "pred_tech": 0.004 * sent + float(rng.normal(0.0, 0.004)),
                    "pred_sent_ridge": 0.009 * sent,
                    "pred_sent_ensemble": 0.010 * sent + float(rng.normal(0.0, 0.002)),
                    "sent_social_raw": sent,
                }
            )
    panel = pd.DataFrame(rows)
    oos = panel[panel["timestamp_utc"] >= ts_list[12]].copy()
    summaries = [
        SimpleNamespace(
            ticker="0700.HK",
            local_code="0700",
            exchange="HKEX",
            current_price=400.0,
            weighted_sentiment=-0.30,
            prediction=SimpleNamespace(predicted_return_pct=0.45, predicted_direction="BULLISH"),
        ),
        SimpleNamespace(
            ticker="005930.KS",
            local_code="005930",
            exchange="KRX",
            current_price=60000.0,
            weighted_sentiment=0.35,
            prediction=SimpleNamespace(predicted_return_pct=-0.25, predicted_direction="BEARISH"),
        ),
        SimpleNamespace(
            ticker="000660.KS",
            local_code="000660",
            exchange="KRX",
            current_price=190000.0,
            weighted_sentiment=-0.25,
            prediction=SimpleNamespace(predicted_return_pct=0.60, predicted_direction="BULLISH"),
        ),
    ]
    return panel, oos, summaries


class TestQuantLabAndSmartMoney(unittest.TestCase):
    def test_quant_lab_all_five_layers(self) -> None:
        panel, oos, summaries = _make_synthetic_frames()
        events = [
            {
                "category": "TARIFF_SANCTIONS",
                "ticker": "000660.KS",
                "direction": "BEARISH",
                "timestamp_utc": "2026-12-01T10:00:00Z",
            },
            {
                "category": "PRODUCT_LAUNCH",
                "ticker": "0700.HK",
                "direction": "BULLISH",
                "timestamp_utc": "2026-12-01T14:00:00Z",
            },
        ]
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "predictions_ledger.jsonl"
            ql = build_quant_lab(panel, oos, summaries, macro_events=events, ledger_path=ledger)

            # 1. Meta-labeling
            self.assertTrue(ql.meta_enabled)
            self.assertGreater(ql.meta_baseline_trades, 0)
            self.assertIn("0700.HK", ql.meta_ticker_probs)

            # 2. Conformal prediction
            self.assertEqual(len(ql.conformal_bands), 3)
            self.assertGreater(ql.conformal_avg_width_pct, 0.0)
            for b in ql.conformal_bands:
                self.assertLessEqual(b.conf_low_price, b.conf_high_price)

            # 3. Brier calibration
            self.assertGreaterEqual(ql.brier_score, 0.0)
            self.assertLessEqual(ql.brier_score, 1.0)
            self.assertGreaterEqual(len(ql.reliability_bins), 1)

            # 4. Post-mortem & ledger persistence
            self.assertEqual(ql.ledger_total_logged, 3)
            self.assertTrue(ledger.exists())
            self.assertGreaterEqual(len(ql.pillar_scores), 3)
            self.assertEqual(len(ql.recent_postmortems), 10)

            # 5. Event-study CAR
            self.assertGreaterEqual(len(ql.event_study), 1)
            for es in ql.event_study:
                self.assertEqual(len(es.offsets), len(es.car_pct))

    def test_smart_money_divergence_and_offline_honesty(self) -> None:
        spread, tag = _classify_divergence(0.45, -0.30)
        self.assertEqual(tag, "SMART_ACCUMULATION")
        self.assertGreater(spread, 0.5)

        spread2, tag2 = _classify_divergence(-0.40, 0.35)
        self.assertEqual(tag2, "CROWD_EUPHORIA_TRAP")
        self.assertLess(spread2, -0.5)

        _, _, summaries = _make_synthetic_frames(20)
        res = build_smart_money_flows(summaries, cache_dir=None, live=False)
        self.assertEqual(len(res), 3)
        self.assertTrue(all(x.status == "unavailable" for x in res))


if __name__ == "__main__":
    unittest.main()

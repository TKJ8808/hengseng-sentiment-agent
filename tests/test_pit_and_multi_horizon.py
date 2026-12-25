"""Unit tests for PIT archive (no engagement leakage), trading calendar, paper ledger & noise gate."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.modeling.multi_horizon import PRICE_2Y_DIR, run_multi_horizon_validation
from sentiment_agent.storage.paper_ledger import grade_ledger_against_closes
from sentiment_agent.storage.pit_archive import PointInTimeArchive
from sentiment_agent.utils.text_clean import is_seo_or_offtopic_noise
from sentiment_agent.utils.trading_calendar import (
    assign_causal_target_close_date,
    classify_session_state,
    krx_regime_tag,
)


class TestPitCalendarAndMultiHorizon(unittest.TestCase):
    def test_pit_archive_blocks_future_engagement_leakage(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            arch = PointInTimeArchive(Path(td) / "pit.sqlite3")
            post_t0 = {
                "post_id": "p1",
                "source": "lihkg",
                "exchange": "HKEX",
                "ticker": "0700.HK",
                "timestamp_utc": "2026-12-20T02:00:00Z",
                "text": "Tencent buyback looks strong",
                "likes": 5,
                "reposts": 1,
            }
            arch.record_items([post_t0], "social", snapshot_at_utc="2026-12-20T03:00:00Z")
            # Later snapshot after price moved: likes jumped from 5 -> 500
            post_t1 = {**post_t0, "likes": 500, "reposts": 80}
            arch.record_items([post_t1], "social", snapshot_at_utc="2026-12-21T03:00:00Z")
            arch.record_ingest_run("lihkg", "HKEX", "0700.HK", "failed", 0, "HTTP 429")

            # Replay as of 2026-12-20T04:00:00Z MUST see likes=5, NOT 500
            snap_early = arch.replay_as_of("2026-12-20T04:00:00Z", ticker="0700.HK")
            self.assertEqual(len(snap_early), 1)
            self.assertEqual(snap_early[0]["likes"], 5)

            # Replay as of 2026-12-21T04:00:00Z sees likes=500
            snap_late = arch.replay_as_of("2026-12-21T04:00:00Z", ticker="0700.HK")
            self.assertEqual(snap_late[0]["likes"], 500)

            # Replay BEFORE first_seen_at returns empty
            self.assertEqual(len(arch.replay_as_of("2026-12-20T02:30:00Z")), 0)
            self.assertEqual(arch.get_stats().failed_runs, 1)

    def test_trading_calendar_lunch_and_krx_2026_09_14_regime(self) -> None:
        # 04:30 UTC == 12:30 HKT (HKEX lunch break)
        hk_lunch = classify_session_state(datetime(2026, 12, 22, 4, 30, tzinfo=timezone.utc), "HKEX")
        self.assertEqual(hk_lunch["phase"], "LUNCH_BREAK")

        # KRX regime boundary on 2026-09-14
        self.assertEqual(krx_regime_tag(date(2026, 9, 11)), "pre_2026_09_14_regular")
        self.assertEqual(krx_regime_tag(date(2026, 9, 14)), "post_2026_09_14_extended")

        # 09:00 UTC == 18:00 KST (KRX after-market post Sep 14, 2026 -> rolls next trading day)
        kr_after = classify_session_state(datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc), "KRX")
        self.assertEqual(kr_after["phase"], "KRX_AFTER_MARKET")
        tgt_date, regime = assign_causal_target_close_date(datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc), "KRX")
        self.assertEqual(tgt_date, "2026-12-23")
        self.assertEqual(regime, "post_2026_09_14_extended")

    def test_paper_ledger_grader(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            lp = Path(td) / "ledger.jsonl"
            gp = Path(td) / "graded.jsonl"
            entries = [
                {"logged_at_utc": "2026-12-22T10:00:00Z", "ticker": "0700.HK", "spot_price": 400.0, "predicted_return_pct": 1.0, "predicted_direction": "BULLISH", "prob_up": 0.65, "conf_low_price": 392.0, "conf_high_price": 412.0},
                {"logged_at_utc": "2026-12-22T10:00:00Z", "ticker": "005930.KS", "spot_price": 60000.0, "predicted_return_pct": -0.5, "predicted_direction": "BEARISH", "prob_up": 0.40, "conf_low_price": 58000.0, "conf_high_price": 62000.0},
            ]
            lp.write_text("\n".join(json.dumps(x) for x in entries) + "\n", encoding="utf-8")
            closes = {"0700.HK": {"2026-12-23": 408.0}, "005930.KS": {"2026-12-23": 61200.0}}
            res = grade_ledger_against_closes(closes, ledger_path=lp, graded_path=gp)
            self.assertEqual(res.total_graded, 2)
            self.assertEqual(res.total_pending, 0)
            self.assertEqual(res.hit_rate_pct, 50.0)
            self.assertEqual(res.conformal_coverage_pct, 100.0)

    def test_seo_and_offtopic_noise_gate(self) -> None:
        self.assertTrue(is_seo_or_offtopic_noise("HSBC Holdings (0005) Stock Price, Chart & News"))
        self.assertTrue(is_seo_or_offtopic_noise("復仇者聯盟5編劇給dinesy玩死"))
        self.assertFalse(is_seo_or_offtopic_noise("HSBC HOLDINGS Repurchases 930,000 Shares Yesterday"))

    def test_multi_horizon_uses_real_2y_cache_if_present(self) -> None:
        if not (PRICE_2Y_DIR / "IDX_HSI.json").exists():
            self.skipTest("2y cache not present in CI")
        rep = run_multi_horizon_validation(PRICE_2Y_DIR)
        self.assertEqual(rep.n_tickers, 10)
        self.assertGreater(rep.total_stock_days, 4000)
        self.assertEqual(len(rep.horizons), 3)
        self.assertTrue(rep.har_volatility.har_beats_naive)


if __name__ == "__main__":
    unittest.main()

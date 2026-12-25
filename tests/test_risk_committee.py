"""Unit tests for TradingAgents-inspired 3-Voice Risk Committee & Fund Manager Trade Ticket."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.risk_committee import build_trade_ticket


class TestRiskCommittee(unittest.TestCase):
    def test_rejects_unvalidated_low_conviction_setup(self) -> None:
        summary = {
            "ticker": "000660.KS",
            "exchange": "KRX",
            "current_price": 190000.0,
            "sr_levels": {"support_levels": [182000.0], "resistance_levels": [202000.0]},
            "prediction": {"predicted_close_n1": 191000.0, "predicted_direction": "NEUTRAL"},
        }
        debate = {
            "preferred_stance": "NEUTRAL",
            "conviction_score": 32.0,
            "arbiter_verdict": "AVOID",
            "bull_case": [{"role": "BULL", "citation": "news:ai-fund", "claim": "AI fund"}],
            "bear_case": [{"role": "BEAR", "citation": "macro:tariff", "claim": "Tariff risk"}],
        }
        t = build_trade_ticket(summary, debate=debate, cw_significant=False, dsr_significant=False)
        self.assertEqual(t.decision, "REJECT")
        self.assertEqual(t.action, "FLAT")
        self.assertEqual(t.max_position_pct, 0.0)
        self.assertEqual(len(t.guardian_votes), 3)
        self.assertIn("Rebuts", t.rebuttal_bull_to_bear)
        self.assertGreaterEqual(len(t.footnotes), 3)

    def test_approves_validated_high_conviction_bullish(self) -> None:
        summary = {
            "ticker": "0700.HK",
            "exchange": "HKEX",
            "current_price": 400.0,
            "sr_levels": {"support_levels": [390.0], "resistance_levels": [425.0]},
            "prediction": {"predicted_close_n1": 420.0, "predicted_direction": "BULLISH"},
        }
        debate = {
            "preferred_stance": "BULLISH",
            "conviction_score": 76.0,
            "arbiter_verdict": "HIGH_CONVICTION",
            "bull_case": [{"role": "BULL", "citation": "aastocks:buyback", "claim": "Buyback"}],
            "bear_case": [],
        }
        t = build_trade_ticket(
            summary, debate=debate, global_regime="RISK-ON", cw_significant=True, dsr_significant=True
        )
        self.assertEqual(t.decision, "APPROVE")
        self.assertEqual(t.action, "LONG")
        self.assertGreater(t.max_position_pct, 1.0)
        self.assertGreater(t.risk_reward_ratio, 1.5)


if __name__ == "__main__":
    unittest.main()

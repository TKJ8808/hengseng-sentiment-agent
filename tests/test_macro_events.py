"""Unit tests for Macro, Geopolitics & Corporate Event Shock Engine."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.macro_events import build_macro_context, classify_event_text
from sentiment_agent.config import load_universe
from sentiment_agent.models import NewsItem


class TestMacroEvents(unittest.TestCase):
    def test_ceo_resign_and_war_tariff_are_bearish_high_severity(self) -> None:
        now = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)
        evs1 = classify_event_text("CEO resigns amid board shakeup and probe", "0700.HK", "tavily", now)
        self.assertTrue(any(e.category == "BOARD_INSIDER_CEO" and e.direction == "BEARISH" and e.severity >= 5 for e in evs1))

        evs2 = classify_event_text("New US tariff and semiconductor export ban escalate trade war", "000660.KS", "tavily", now)
        cats = {e.category for e in evs2}
        self.assertTrue("WAR_GEOPOLITICS" in cats or "TARIFF_SANCTIONS" in cats)
        self.assertTrue(all(e.impact_score < 0 for e in evs2))

    def test_fed_rate_cut_and_product_launch_are_bullish(self) -> None:
        now = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)
        evs_cb = classify_event_text("Federal Reserve delivers rate cut and China announces stimulus", "MACRO", "tavily", now)
        self.assertTrue(any(e.category == "CENTRAL_BANK_MACRO" and e.direction == "BULLISH" for e in evs_cb))

        evs_prod = classify_event_text("SK hynix launches next-gen HBM4 flagship chip mass production", "000660.KS", "tavily", now)
        self.assertTrue(any(e.category == "PRODUCT_LAUNCH" and e.direction == "BULLISH" for e in evs_prod))

    def test_korean_and_chinese_event_detection(self) -> None:
        now = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)
        evs_ko = classify_event_text("현대차 미국 관세 우려와 대규모 감원 발표", "005380.KS", "naver", now)
        self.assertTrue(any(e.direction == "BEARISH" for e in evs_ko))
        evs_zh = classify_event_text("騰訊宣布大規模回購派息，業績超預期", "0700.HK", "lihkg", now)
        self.assertTrue(any(e.category in ("BUYBACK_DIVIDEND", "EARNINGS_GUIDANCE") for e in evs_zh))

    def test_build_macro_context_offline(self) -> None:
        u = load_universe(Path(__file__).resolve().parents[1] / "config" / "universe.yaml")
        now = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)
        news = {
            "005380.KS": [
                NewsItem(
                    news_id="n1", exchange="KRX", ticker="005380.KS", provider="tavily",
                    timestamp_utc=now, title="Hyundai faces US tariff risk", snippet="Auto duty concerns",
                )
            ]
        }
        ctx = build_macro_context(u, {}, news, live=False, cache_dir=Path("data/cache_nonexistent"))
        self.assertEqual(len(ctx.ticker_macro_risk), 10)
        hy = next(t for t in ctx.ticker_macro_risk if t.ticker == "005380.KS")
        self.assertEqual(hy.key_risk_tag, "US Tariff / FX Sensitive")
        self.assertLess(hy.event_shock_score, 0.0)
        # Ensure 1% Korea revenue on HSBC does NOT trigger Domestic Korea tag
        hsbc = next(t for t in ctx.ticker_macro_risk if t.ticker == "0005.HK")
        self.assertEqual(hsbc.key_risk_tag, "Globally Diversified")
        nv = next(t for t in ctx.ticker_macro_risk if t.ticker == "035420.KS")
        self.assertEqual(nv.key_risk_tag, "Domestic Korea / BoK Sensitive")


if __name__ == "__main__":
    unittest.main()

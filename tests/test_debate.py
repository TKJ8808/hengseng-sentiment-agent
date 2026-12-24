"""Unit tests for the adversarial Bull vs. Bear Debate + Risk Arbiter module."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.debate import (
    DebateArgument,
    TickerDebate,
    run_ticker_debate,
)
from sentiment_agent.models import (
    NewsItem,
    SMCAnalysis,
    SMCZone,
    SocialPost,
    StructureEvent,
    TickerMacroRisk,
)


def _ts(hour: int = 12) -> datetime:
    return datetime(2026, 12, 20, hour, 0, tzinfo=timezone.utc)


class TestTickerDebate(unittest.TestCase):
    def test_aligned_bullish_setup_high_conviction(self) -> None:
        summary = {
            "ticker": "0700.HK",
            "current_price": 400.0,
            "weighted_sentiment": 0.48,
            "news_sentiment": 0.36,
            "combined_sentiment": 0.42,
            "sentiment_velocity": 0.18,
            "retail_news_divergence": 0.12,
            "prediction": {
                "current_price": 400.0,
                "predicted_close_n1": 409.0,
                "predicted_return_pct": 2.25,
                "lower_90_pct_price": 398.0,
                "upper_90_pct_price": 418.0,
                "predicted_direction": "BULLISH",
                "model_used": "ridge_ensemble",
            },
        }
        posts = [
            SocialPost(
                post_id="p-101",
                exchange="HKEX",
                ticker="0700.HK",
                source="lihkg",
                actor_id="u1",
                timestamp_utc=_ts(10),
                text="Strong buyback surge and breakout earnings beat — bullish long!",
                engagement_weight=2.1,
            )
        ]
        news = [
            NewsItem(
                news_id="n-201",
                exchange="HKEX",
                ticker="0700.HK",
                provider="exa",
                source_domain="reuters.com",
                timestamp_utc=_ts(11),
                title="Tencent beats estimates with record gaming growth and buyback",
                snippet="Margins expanded sharply on AI ad recovery.",
            )
        ]
        smc = SMCAnalysis(
            structure_bias="BULLISH",
            price_zone="DISCOUNT",
            range_position_pct=28.0,
            nearest_bull_ob=SMCZone(
                zone_type="OB",
                direction="BULLISH",
                low=390.0,
                high=396.0,
                timestamp_utc=_ts(8),
                mitigated=False,
            ),
            structure_events=[
                StructureEvent(
                    event_type="BOS",
                    direction="BULLISH",
                    price=402.0,
                    timestamp_utc=_ts(9),
                )
            ],
        )
        macro_risk = TickerMacroRisk(
            ticker="0700.HK",
            asset_name="Tencent",
            exchange="HKEX",
            macro_fit_score=42.0,
            event_shock_score=0.25,
            key_risk_tag="China Stimulus Tailwind",
        )
        contagion = {
            "net_contagion": 0.22,
            "top_drivers": ["HUB_CHINA_STIM"],
        }
        entropy = {
            "herding_score": 38.0,
            "herding_label": "BALANCED",
            "contrarian_warning": False,
            "burst_detected": False,
        }

        debate = run_ticker_debate(
            summary=summary,
            posts=posts,
            news=news,
            smc=smc,
            entropy=entropy,
            contagion=contagion,
            macro_risk=macro_risk,
            global_regime="RISK-ON",
        )

        self.assertIsInstance(debate, TickerDebate)
        self.assertEqual(debate.ticker, "0700.HK")
        self.assertEqual(debate.preferred_stance, "BULLISH")
        self.assertIn(debate.arbiter_verdict, ("HIGH_CONVICTION", "MODERATE"))
        self.assertGreaterEqual(debate.conviction_score, 72.0)
        self.assertLessEqual(debate.conviction_score, 100.0)
        self.assertGreaterEqual(len(debate.bull_case), 1)
        self.assertLessEqual(len(debate.bull_case), 3)
        self.assertTrue(len(debate.rationale) > 20)

        for arg in debate.bull_case + debate.bear_case:
            self.assertIsInstance(arg, DebateArgument)
            self.assertTrue(arg.citation.strip(), f"Missing citation on: {arg}")
            self.assertGreaterEqual(arg.weight, 0.0)
            self.assertLessEqual(arg.weight, 1.0)

    def test_conflicted_contrarian_risk_off_premium_caution_or_avoid(self) -> None:
        summary = {
            "ticker": "005380.KS",
            "current_price": 250000.0,
            "weighted_sentiment": 0.62,
            "news_sentiment": 0.10,
            "sentiment_velocity": 0.20,
            "retail_news_divergence": 0.52,
            "prediction": {
                "current_price": 250000.0,
                "predicted_close_n1": 252000.0,
                "predicted_return_pct": 0.80,
                "lower_90_pct_price": 236000.0,
                "upper_90_pct_price": 264000.0,
                "predicted_direction": "BULLISH",
                "model_used": "xgb_ensemble",
            },
        }
        posts = [
            {
                "post_id": "kr-1",
                "source": "naver_finance",
                "timestamp_utc": _ts(9),
                "text": "Massive rally, buy now!",
                "sentiment_score": 0.85,
            },
            {
                "post_id": "kr-2",
                "source": "daum_finance",
                "timestamp_utc": _ts(10),
                "text": "US auto tariff warning could crush export margins",
                "sentiment_score": -0.78,
            },
        ]
        news = [
            {
                "news_id": "n-tariff",
                "source_domain": "bloomberg.com",
                "timestamp_utc": _ts(11),
                "title": "Auto tariffs raise downside risk for Korean exporters",
                "sentiment_score": -0.60,
            }
        ]
        smc = {
            "structure_bias": "BULLISH",
            "price_zone": "PREMIUM",
            "range_position_pct": 88.0,
            "nearest_bear_ob": {
                "zone_type": "OB",
                "direction": "BEARISH",
                "low": 249000.0,
                "high": 255000.0,
                "mitigated": False,
            },
            "structure_events": [
                {
                    "event_type": "CHoCH",
                    "direction": "BEARISH",
                    "price": 248000.0,
                }
            ],
        }
        entropy = {
            "herding_score": 81.0,
            "herding_label": "EXTREME_BULL_HERD",
            "contrarian_warning": True,
            "burst_detected": True,
        }
        macro_risk = {
            "macro_fit_score": -35.0,
            "event_shock_score": -0.45,
            "key_risk_tag": "Auto Tariff Headwind",
        }
        contagion = {
            "net_contagion": -0.28,
            "top_drivers": ["HUB_US_TARIFF"],
        }

        debate = run_ticker_debate(
            summary=summary,
            posts=posts,
            news=news,
            smc=smc,
            entropy=entropy,
            contagion=contagion,
            macro_risk=macro_risk,
            global_regime="RISK-OFF",
        )

        self.assertIn(debate.arbiter_verdict, ("CAUTION", "AVOID"))
        self.assertLess(debate.conviction_score, 54.0)
        self.assertEqual(len(debate.bear_case), 3)
        self.assertGreaterEqual(len(debate.bull_case), 1)
        self.assertLessEqual(len(debate.bull_case), 3)

        bear_citations = " ".join(a.citation for a in debate.bear_case)
        self.assertIn("entropy:", bear_citations)
        for arg in debate.bull_case + debate.bear_case:
            self.assertTrue(arg.citation.strip())

    def test_citations_present_on_every_argument(self) -> None:
        summary = {
            "ticker": "000660.KS",
            "current_price": 180000.0,
            "weighted_sentiment": -0.35,
            "news_sentiment": -0.28,
            "sentiment_velocity": 0.12,
            "retail_news_divergence": -0.22,
            "prediction": {
                "current_price": 180000.0,
                "predicted_close_n1": 175000.0,
                "predicted_return_pct": -2.78,
                "lower_90_pct_price": 168000.0,
                "upper_90_pct_price": 185000.0,
                "predicted_direction": "BEARISH",
            },
        }
        posts = [
            {
                "post_id": "p-pos",
                "source": "telegram",
                "timestamp_utc": "2026-12-20T05:00:00Z",
                "text": "HBM4 demand still strong",
                "sentiment_score": 0.55,
            },
            {
                "post_id": "p-neg",
                "source": "naver_finance",
                "timestamp_utc": "2026-12-20T06:00:00Z",
                "text": "Export ban worries pulling shares down",
                "sentiment_score": -0.72,
            },
        ]
        debate = run_ticker_debate(summary=summary, posts=posts, news=[])
        all_args = debate.bull_case + debate.bear_case
        self.assertGreaterEqual(len(all_args), 2)
        for arg in all_args:
            self.assertIn(arg.role, ("BULL", "BEAR"))
            self.assertTrue(len(arg.claim.strip()) > 5)
            self.assertTrue(len(arg.citation.strip()) > 3)
            self.assertGreaterEqual(arg.weight, 0.0)
            self.assertLessEqual(arg.weight, 1.0)
        self.assertTrue(any("p-pos" in a.citation for a in debate.bull_case))
        self.assertTrue(any("p-neg" in a.citation for a in debate.bear_case))

    def test_empty_posts_and_news_safe(self) -> None:
        debate = run_ticker_debate(
            summary={"ticker": "9988.HK"},
            posts=[],
            news=[],
            smc=None,
            entropy=None,
            contagion=None,
            macro_risk=None,
            global_regime="MIXED",
        )
        self.assertIsInstance(debate, TickerDebate)
        self.assertEqual(debate.ticker, "9988.HK")
        self.assertEqual(debate.preferred_stance, "NEUTRAL")
        self.assertEqual(debate.arbiter_verdict, "CAUTION")
        self.assertEqual(debate.bull_case, [])
        self.assertEqual(debate.bear_case, [])
        self.assertGreaterEqual(debate.conviction_score, 0.0)
        self.assertLessEqual(debate.conviction_score, 100.0)
        self.assertTrue(debate.rationale.strip())
        self.assertTrue(debate.mode.strip())

    def test_duplicate_and_spam_posts_ignored(self) -> None:
        debate = run_ticker_debate(
            summary={"ticker": "3690.HK"},
            posts=[
                {
                    "post_id": "spam-1",
                    "source": "telegram",
                    "timestamp_utc": _ts(1),
                    "text": "Guaranteed 10x breakout buy buy buy",
                    "sentiment_score": 0.99,
                    "spam_score": 0.9,
                },
                {
                    "post_id": "dup-1",
                    "source": "lihkg",
                    "timestamp_utc": _ts(2),
                    "text": "Crash plunge sell",
                    "sentiment_score": -0.95,
                    "is_duplicate": True,
                },
            ],
            news=[],
        )
        self.assertEqual(debate.bull_case, [])
        self.assertEqual(debate.bear_case, [])


if __name__ == "__main__":
    unittest.main()

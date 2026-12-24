"""Unit tests for behavioral entropy, herding, burst detection, and lead-lag signals."""

import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.entropy import EntropyProfile, compute_entropy_profile
from sentiment_agent.models import NewsItem, SocialPost

BASE_TS = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)


def _make_post(
    post_id: str,
    minutes: int,
    text: str = "Solid earnings outlook ahead",
    ticker: str = "0700.HK",
) -> SocialPost:
    return SocialPost(
        post_id=post_id,
        exchange="HKEX",
        ticker=ticker,
        source="lihkg",
        actor_id=f"user_{post_id}",
        timestamp_utc=BASE_TS + timedelta(minutes=minutes),
        text=text,
    )


def _make_news(news_id: str, minutes: int, title: str = "Earnings update") -> NewsItem:
    return NewsItem(
        news_id=news_id,
        exchange="HKEX",
        ticker="0700.HK",
        provider="exa",
        timestamp_utc=BASE_TS + timedelta(minutes=minutes),
        title=title,
        snippet="Market coverage.",
    )


class TestEntropyProfile(unittest.TestCase):
    def test_uniform_bull_herding_triggers_contrarian_warning(self) -> None:
        posts = [_make_post(f"p{i}", minutes=i * 120, text=f"Distinct bull thesis #{i}") for i in range(6)]
        sentiments = {f"p{i}": 0.55 for i in range(6)}

        result = compute_entropy_profile("0700.HK", posts, [], sentiments)
        # Validate JSON serializability and schema compliance
        json.dumps(result)
        model = EntropyProfile(**result)

        self.assertEqual(model.ticker, "0700.HK")
        self.assertEqual(model.n_posts, 6)
        self.assertEqual(model.normalized_entropy, 0.0)
        self.assertEqual(model.disagreement_std, 0.0)
        self.assertGreaterEqual(model.herding_score, 62.0)
        self.assertEqual(model.herding_label, "EXTREME_BULL_HERD")
        self.assertTrue(model.contrarian_warning)
        self.assertFalse(model.burst_detected)
        self.assertEqual(model.max_posts_1h, 1)
        self.assertEqual(model.lead_lag_label, "QUIET")
        self.assertTrue(model.interpretation)

    def test_uniform_bear_herding(self) -> None:
        posts = [_make_post(f"b{i}", minutes=i * 90, text=f"Bearish view #{i}") for i in range(5)]
        sentiments = {f"b{i}": -0.50 for i in range(5)}

        result = compute_entropy_profile("005930.KS", posts, [], sentiments)
        self.assertEqual(result["normalized_entropy"], 0.0)
        self.assertEqual(result["herding_label"], "EXTREME_BEAR_HERD")
        self.assertTrue(result["contrarian_warning"])

    def test_balanced_fragmented_mood_high_entropy(self) -> None:
        # Equal split of BULLISH, BEARISH, NEUTRAL => normalized Shannon entropy = 1.0
        scores = [0.5, 0.4, -0.5, -0.4, 0.0, 0.05]
        posts = [_make_post(f"m{i}", minutes=i * 120, text=f"Mixed take #{i}") for i in range(len(scores))]
        sentiments = {f"m{i}": s for i, s in enumerate(scores)}

        result = compute_entropy_profile("9988.HK", posts, [], sentiments)
        self.assertAlmostEqual(result["normalized_entropy"], 1.0, places=3)
        self.assertGreater(result["disagreement_std"], 0.3)
        self.assertLess(result["herding_score"], 20.0)
        self.assertEqual(result["herding_label"], "FRAGMENTED")
        self.assertFalse(result["contrarian_warning"])

    def test_burst_detection_by_time_window(self) -> None:
        # 4 distinct posts within 45 minutes
        posts = [
            _make_post(f"t{i}", minutes=i * 15, text=f"Different post content alpha {i}")
            for i in range(4)
        ]
        sentiments = {f"t{i}": 0.2 for i in range(4)}

        result = compute_entropy_profile("0700.HK", posts, [], sentiments)
        self.assertTrue(result["burst_detected"])
        self.assertEqual(result["max_posts_1h"], 4)

    def test_burst_detection_by_near_duplicate_stems(self) -> None:
        # 3 posts spread across 110 minutes (< 2h), never >= 4 in 1h, same opening stem
        posts = [
            _make_post("d1", minutes=0, text="Buy Tencent breakout now target 500"),
            _make_post("d2", minutes=55, text="Buy Tencent breakout now target 510"),
            _make_post("d3", minutes=105, text="Buy Tencent breakout now target 525"),
        ]
        sentiments = {"d1": 0.4, "d2": 0.4, "d3": 0.4}

        result = compute_entropy_profile("0700.HK", posts, [], sentiments)
        self.assertTrue(result["burst_detected"])
        self.assertEqual(result["max_posts_1h"], 2)

    def test_burst_ignores_duplicate_post_ids(self) -> None:
        posts = [
            _make_post("dup", minutes=0, text="One unique post"),
            _make_post("dup", minutes=5, text="One unique post"),
            _make_post("dup", minutes=10, text="One unique post"),
            _make_post("dup", minutes=15, text="One unique post"),
        ]
        sentiments = {"dup": 0.1}

        result = compute_entropy_profile("0700.HK", posts, [], sentiments)
        self.assertFalse(result["burst_detected"])
        self.assertEqual(result["max_posts_1h"], 1)

    def test_empty_inputs_safe(self) -> None:
        result = compute_entropy_profile("3690.HK", [], [], {})
        self.assertEqual(result["ticker"], "3690.HK")
        self.assertEqual(result["n_posts"], 0)
        self.assertEqual(result["normalized_entropy"], 1.0)
        self.assertEqual(result["disagreement_std"], 0.0)
        self.assertEqual(result["herding_score"], 0.0)
        self.assertEqual(result["herding_label"], "BALANCED")
        self.assertFalse(result["contrarian_warning"])
        self.assertFalse(result["burst_detected"])
        self.assertEqual(result["max_posts_1h"], 0)
        self.assertEqual(result["lead_lag_label"], "QUIET")
        self.assertEqual(result["sentiment_acceleration"], 0.0)

    def test_lead_lag_news_social_and_sync(self) -> None:
        # NEWS_LED: news at t=0, social burst at t=120..135
        social_late = [_make_post(f"sl{i}", minutes=120 + i * 5, text=f"Late reaction {i}") for i in range(4)]
        news_early = [_make_news("n1", minutes=0), _make_news("n2", minutes=10)]
        res_news = compute_entropy_profile(
            "0700.HK", social_late, news_early, {f"sl{i}": 0.3 for i in range(4)}
        )
        self.assertEqual(res_news["lead_lag_label"], "NEWS_LED")

        # SOCIAL_LED: social burst at t=0..15, news at t=120
        social_early = [_make_post(f"se{i}", minutes=i * 5, text=f"Early chatter {i}") for i in range(4)]
        news_late = [_make_news("n3", minutes=120)]
        res_social = compute_entropy_profile(
            "0700.HK", social_early, news_late, {f"se{i}": 0.3 for i in range(4)}
        )
        self.assertEqual(res_social["lead_lag_label"], "SOCIAL_LED")

        # SYNC: within 20 minutes
        social_sync = [_make_post(f"sy{i}", minutes=i * 4, text=f"Sync chatter {i}") for i in range(4)]
        news_sync = [_make_news("n4", minutes=5)]
        res_sync = compute_entropy_profile(
            "0700.HK", social_sync, news_sync, {f"sy{i}": 0.2 for i in range(4)}
        )
        self.assertEqual(res_sync["lead_lag_label"], "SYNC")

    def test_dict_inputs_and_sentiment_acceleration(self) -> None:
        # Three 48h buckets relative to ref=120h:
        # b2 (24h): mean = 0.0
        # b1 (72h): mean = 0.1  => v_prior = +0.1
        # b0 (120h): mean = 0.5 => v_recent = +0.4
        # acceleration = 0.4 - 0.1 = +0.3
        posts = [
            {"post_id": "a1", "timestamp_utc": (BASE_TS + timedelta(hours=24)).isoformat().replace("+00:00", "Z"), "text": "Early neutral"},
            {"post_id": "a2", "timestamp_utc": (BASE_TS + timedelta(hours=72)).isoformat(), "text": "Mid mild bull"},
            {"post_id": "a3", "timestamp_utc": (BASE_TS + timedelta(hours=120)).isoformat(), "text": "Recent strong bull"},
        ]
        news = [{"news_id": "nd1", "timestamp_utc": (BASE_TS + timedelta(hours=10)).isoformat(), "title": "Init news"}]
        sentiments = {"a1": 0.0, "a2": 0.1, "a3": 0.5}

        result = compute_entropy_profile("000660.KS", posts, news, sentiments)
        self.assertAlmostEqual(result["sentiment_acceleration"], 0.3, places=3)
        self.assertEqual(result["lead_lag_label"], "NEWS_LED")


if __name__ == "__main__":
    unittest.main()

"""Tests for multilingual extraction, spam filtering, and price-target safety."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.extractor import SentimentExtractor
from sentiment_agent.models import SocialPost
from sentiment_agent.utils.text_clean import clean_social_posts


class TestExtractorAndCleaning(unittest.TestCase):
    def setUp(self) -> None:
        self.extractor = SentimentExtractor(use_llm=False)

    def _post(self, pid: str, text: str, ticker: str = "0700.HK", ex: str = "HKEX") -> SocialPost:
        return SocialPost(
            post_id=pid,
            exchange=ex,
            ticker=ticker,
            source="lihkg" if ex == "HKEX" else "naver_finance",
            actor_id="apify/playwright-scraper",
            timestamp_utc=datetime(2026, 12, 24, 3, 0, tzinfo=timezone.utc),
            text=text,
            author="user1",
            likes=10,
            views=200,
        )

    def test_cantonese_bullish_and_price_target_filters_ticker_code(self) -> None:
        p = self._post("1", "騰訊 00700 突破阻力位，目標睇 455，已經加倉坐穩！破頂有望")
        ext = self.extractor.extract_post_lexicon(p, ref_price=420.0, local_code="00700")
        self.assertGreater(ext.sentiment_score, 0.4)
        self.assertEqual(ext.direction, "BULLISH")
        self.assertEqual(ext.position, "LONG")
        self.assertIn(455.0, ext.mentioned_prices)
        self.assertNotIn(700.0, ext.mentioned_prices)

    def test_korean_bearish_and_short_position(self) -> None:
        p = self._post("2", "삼성전자(005930) 음봉 위험! 손절 고민중, 하단 52,000 열어둬야.", ticker="005930.KS", ex="KRX")
        ext = self.extractor.extract_post_lexicon(p, ref_price=56500.0, local_code="005930")
        self.assertLess(ext.sentiment_score, -0.3)
        self.assertEqual(ext.direction, "BEARISH")
        self.assertEqual(ext.position, "SHORT")
        self.assertIn(52000.0, ext.mentioned_prices)
        self.assertNotIn(5930.0, ext.mentioned_prices)

    def test_korean_selling_pressure_absorbed_not_short(self) -> None:
        # "매도세 소화 끝나고" means selling pressure absorbed (bullish/hold), NOT a short position
        p = self._post("3", "오늘 SK하이닉스 수급 미쳤다. 매도세 소화 끝나고 190,000 돌파 시도할 듯, 보유 중.", ticker="000660.KS", ex="KRX")
        ext = self.extractor.extract_post_lexicon(p, ref_price=178000.0, local_code="000660")
        self.assertEqual(ext.direction, "BULLISH")
        self.assertEqual(ext.position, "HOLD")

    def test_english_short_term_not_short_position(self) -> None:
        p = self._post("4", "Bullish breakout on Tencent; short-term volatility expected.")
        ext = self.extractor.extract_post_lexicon(p, ref_price=420.0, local_code="00700")
        self.assertEqual(ext.direction, "BULLISH")
        self.assertNotEqual(ext.position, "SHORT")

    def test_dedup_and_spam_filter(self) -> None:
        posts = [
            self._post("a", "Tencent 00700 breakout looks bullish!"),
            self._post("b", "Tencent 00700 breakout looks bullish!"),  # duplicate
            self._post("c", "加群免費貼士 必賺穩賺不賠 聯繫微信 https://a.invalid https://b.invalid 💰💰💰"),
        ]
        valid, n_dup, n_spam = clean_social_posts(posts)
        self.assertEqual(len(valid), 1)
        self.assertEqual(n_dup, 1)
        self.assertEqual(n_spam, 1)


if __name__ == "__main__":
    unittest.main()

"""Unit tests for regulatory filings, evasiveness detector & NLP golden benchmark."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.earnings_filings import analyze_evasiveness, fetch_regulatory_filings
from sentiment_agent.modeling.nlp_eval import run_nlp_benchmark


class TestFrontierTools(unittest.TestCase):
    def test_evasiveness_detects_multilingual_hedges(self) -> None:
        rep = analyze_evasiveness(
            "005930.KS",
            [
                "Management remains cautious amid volatile fluid environment and will monitor headwinds.",
                "公司態度審慎，市場變數較多，維持觀望。",
                "경영진은 불확실한 변동성에 신중하게 관망 중이다.",
            ],
        )
        self.assertGreater(rep.evasiveness_score, 45.0)
        self.assertIn(rep.tone_label, ("CAUTIOUS", "EVASIVE"))
        self.assertGreaterEqual(rep.hedge_hits, 5)

        clean = analyze_evasiveness("0700.HK", ["Record quarterly revenue beat expectations."])
        self.assertEqual(clean.tone_label, "CLEAR")

    def test_filings_honest_when_key_missing(self) -> None:
        items = fetch_regulatory_filings("005930.KS", "005930", "KRX", dart_api_key="")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].status, "needs_api_key")

    def test_nlp_golden_benchmark_runs(self) -> None:
        gold = Path(__file__).resolve().parents[1] / "data" / "eval" / "golden_sample.jsonl"
        rep = run_nlp_benchmark(gold)
        self.assertEqual(rep.n_samples, 18)
        self.assertGreaterEqual(rep.accuracy_pct, 65.0)
        self.assertGreaterEqual(rep.macro_f1, 0.55)


if __name__ == "__main__":
    unittest.main()

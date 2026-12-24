"""End-to-end smoke test verifying demo pipeline produces all report artifacts."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.orchestrator import run_pipeline
from sentiment_agent.config import RuntimeSettings, load_universe


class TestPipelineE2E(unittest.TestCase):
    def test_demo_run_generates_all_artifacts(self) -> None:
        root = Path(__file__).resolve().parents[1]
        universe = load_universe(root / "config" / "universe.yaml")
        settings = RuntimeSettings()
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            res = run_pipeline(universe, settings, mode="demo", output_dir=out_dir)

            self.assertEqual(len(res["summaries"]), 10)
            self.assertTrue((out_dir / "report.html").exists())
            self.assertTrue((out_dir / "report.md").exists())
            self.assertTrue((out_dir / "summary.csv").exists())
            self.assertTrue((out_dir / "summary.json").exists())
            self.assertTrue((out_dir / "run_manifest.json").exists())
            self.assertTrue((out_dir / "assets" / "sentiment_ranking.png").exists())

            html = (out_dir / "report.html").read_text(encoding="utf-8")
            for marker in [
                "0700.HK",
                "005930.KS",
                "apify/cheerio-scraper",
                "exSelector",
                "sourcePills",
                "dateStart",
                "bubbleChart",
                "overlayChart",
                "sourceDivergenceChart",
                "baselineChart",
                "actualVsPredChart",
                "oosScorecardBody",
                "exportCsvBtn",
                "exportHtmlBtn",
                "printPdfBtn",
            ]:
                self.assertIn(marker, html)

            manifest = json.loads((out_dir / "run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["mode"], "demo")
            self.assertIn("HKEX", manifest["exchanges"])
            self.assertIn("per_ticker_metrics", manifest)
            self.assertEqual(len(manifest["per_ticker_metrics"]), 10)
            self.assertIn("sync_meta", manifest)
            self.assertGreaterEqual(len(manifest["exchanges"]["HKEX"]), 2)
            self.assertGreaterEqual(len(manifest["exchanges"]["KRX"]), 2)


if __name__ == "__main__":
    unittest.main()

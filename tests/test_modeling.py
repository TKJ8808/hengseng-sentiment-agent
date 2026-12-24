"""Tests for walk-forward validation, ablation metrics, and technical S/R."""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.extractor import SentimentExtractor
from sentiment_agent.agents.technicals import compute_support_resistance
from sentiment_agent.config import load_universe
from sentiment_agent.ingestion.sample_data import generate_synthetic_dataset
from sentiment_agent.modeling.features import build_ticker_feature_frame
from sentiment_agent.modeling.predictor import run_walk_forward_and_predict
from sentiment_agent.utils.text_clean import clean_social_posts


class TestModeling(unittest.TestCase):
    def test_walk_forward_and_sr_levels(self) -> None:
        root = Path(__file__).resolve().parents[1]
        universe = load_universe(root / "config" / "universe.yaml")
        prices, posts, news = generate_synthetic_dataset(universe, seed=7)
        extractor = SentimentExtractor()

        frames = []
        for ex_code, ex_cfg, asset in universe.all_assets():
            bars = prices[asset.ticker]
            valid, _, _ = clean_social_posts(posts[asset.ticker])
            s_ext = {e.item_id: e for e in extractor.extract_social_batch(valid, bars[-1].close, asset.local_code)}
            n_ext = extractor.extract_news_batch(news[asset.ticker], bars[-1].close, asset.local_code)
            ff = build_ticker_feature_frame(asset.ticker, ex_code, bars, valid, s_ext, n_ext)
            frames.append(ff)

            sr = compute_support_resistance(bars, [bars[-1].close * 1.05], currency=ex_cfg.currency)
            self.assertTrue(len(sr.support_levels) >= 1)
            self.assertTrue(len(sr.resistance_levels) >= 1)
            self.assertLess(sr.support_levels[0], bars[-1].close)
            self.assertGreater(sr.resistance_levels[0], bars[-1].close)

        panel = pd.concat(frames, ignore_index=True)
        wf = run_walk_forward_and_predict(panel, universe.exchanges, interval="1h", n_splits=4, random_seed=7)
        self.assertEqual(len(wf.metrics_table), 4)
        self.assertEqual(len(wf.ticker_predictions), 10)
        for pred in wf.ticker_predictions.values():
            self.assertLessEqual(pred.lower_90_pct_price, pred.upper_90_pct_price)


if __name__ == "__main__":
    unittest.main()

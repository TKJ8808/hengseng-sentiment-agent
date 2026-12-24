"""Tests for lightweight cached TextTranslator."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.utils.translator import TextTranslator


class TestTranslator(unittest.TestCase):
    def test_english_passthrough(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = TextTranslator(cache_path=Path(td) / "tr.json", enabled=False)
            self.assertEqual(tr.translate("Hello world", target="en"), "Hello world")

    def test_disabled_returns_original_and_cache_works(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cpath = Path(td) / "tr.json"
            tr = TextTranslator(cache_path=cpath, enabled=False)
            ko = "삼성전자 돌파"
            self.assertEqual(tr.translate(ko, target="en", source_lang="ko"), ko)
            # Populate cache manually and verify hit
            tr._cache[tr._key(ko, "en")] = "Samsung Electronics breakout"
            tr._dirty = True
            tr.save()
            tr2 = TextTranslator(cache_path=cpath, enabled=False)
            self.assertEqual(tr2.translate(ko, target="en", source_lang="ko"), "Samsung Electronics breakout")


if __name__ == "__main__":
    unittest.main()

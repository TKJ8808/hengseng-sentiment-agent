"""Lightweight cached translator for non-English social posts and news headlines."""

from __future__ import annotations

import hashlib
import json
import logging
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict

from sentiment_agent.utils.text_clean import detect_language

logger = logging.getLogger(__name__)


class TextTranslator:
    """
    Translates non-English texts (Korean, Cantonese/Traditional Chinese, etc.) to
    English via Google's public JSON translate endpoint with persistent disk caching.
    Degrades gracefully to original text when offline or disabled.
    """

    def __init__(self, cache_path: Path = Path("data/cache/translations.json"), enabled: bool = True):
        self.cache_path = cache_path
        self.enabled = enabled
        self._cache: Dict[str, str] = {}
        self._dirty = False
        if cache_path.exists():
            try:
                self._cache = json.loads(cache_path.read_text(encoding="utf-8"))
            except Exception:
                self._cache = {}

    @staticmethod
    def _key(text: str, target: str) -> str:
        return hashlib.sha1(f"{target}|{text}".encode("utf-8")).hexdigest()[:16]

    def translate(self, text: str, target: str = "en", source_lang: str | None = None) -> str:
        clean = (text or "").strip()
        if not clean:
            return ""
        lang = source_lang or detect_language(clean)
        if lang == target:
            return clean
        key = self._key(clean, target)
        if key in self._cache:
            return self._cache[key]
        if not self.enabled:
            return clean

        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl=auto&tl={urllib.parse.quote(target)}&dt=t&q={urllib.parse.quote(clean[:500])}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            translated = "".join(part[0] for part in (data[0] or []) if part and part[0]).strip()
            if translated:
                self._cache[key] = translated
                self._dirty = True
                time.sleep(0.08)  # gentle pacing
                return translated
        except Exception as exc:
            logger.debug("Translation fallback (%s): %s", target, exc)
        return clean

    def save(self) -> None:
        if not self._dirty:
            return
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self._cache, ensure_ascii=False, indent=2), encoding="utf-8")
        self._dirty = False

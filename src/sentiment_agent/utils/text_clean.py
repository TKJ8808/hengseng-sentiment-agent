"""Text normalization, language detection, deduplication, and spam/shill filtering."""

from __future__ import annotations

import hashlib
import math
import re
from typing import List, Tuple

from sentiment_agent.models import SocialPost

_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_HANGUL_RE = re.compile(r"[\uac00-\ud7af\u1100-\u11ff\u3130-\u318f]")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

_SPAM_KEYWORDS = [
    # English
    "join my telegram", "whatsapp group", "guaranteed profit", "100x gem", "free signal",
    "dm me for", "airdrop", "click link", "promo code", "crypto giveaway",
    # Traditional Chinese / Cantonese
    "加群", "免費貼士", "必賺", "穩賺不賠", "聯繫微信", "私訊領取", "帶單", "內幕消息",
    # Korean
    "리딩방", "무료추천", "카톡방", "단타방", "오픈채팅", "수익보장", "급등주추천", "텔레그램입장",
    "문자주세요", "100%수익",
]


def normalize_text(text: str) -> str:
    cleaned = _URL_RE.sub(" ", text or "")
    cleaned = _WS_RE.sub(" ", cleaned).strip()
    return cleaned


def fingerprint_text(text: str) -> str:
    norm = re.sub(r"[^\w\u4e00-\u9fff\uac00-\ud7af]", "", normalize_text(text).lower())
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def detect_language(text: str) -> str:
    if not text:
        return "en"
    n_hangul = len(_HANGUL_RE.findall(text))
    n_cjk = len(_CJK_RE.findall(text))
    if n_hangul >= 2 and n_hangul >= n_cjk:
        return "ko"
    if n_cjk >= 2:
        return "zh"
    return "en"


def compute_spam_score(text: str, author_repeat_count: int = 1) -> float:
    """Heuristic spam/shill score in [0, 1] for filtering forum noise."""
    if not text:
        return 1.0
    lower = text.lower()
    score = 0.0

    hits = sum(1 for kw in _SPAM_KEYWORDS if kw in lower)
    score += min(0.7, hits * 0.35)

    url_count = len(_URL_RE.findall(text))
    if url_count >= 2:
        score += 0.3
    elif url_count == 1:
        score += 0.1

    if len(normalize_text(text)) < 6:
        score += 0.35

    if author_repeat_count >= 4:
        score += min(0.4, (author_repeat_count - 3) * 0.15)

    # Excessive exclamation / question / emoji spam
    punct = sum(1 for ch in text if ch in "!！?？$💰🚀🔥")
    if len(text) > 0 and punct / len(text) > 0.25:
        score += 0.2

    return round(min(1.0, score), 3)


_SEO_QUOTE_RE = re.compile(
    r"(stock price,\s*chart\s*&\s*news|stock price,\s*news,\s*quote\s*&?\s*history|"
    r"stock forecast\s*&\s*analyst price targets|financials\s*[–-]\s*income statement|"
    r"stock statistics\s*&\s*valuation metrics|earnings report\s*-\s*results,\s*call\s*&\s*slides|"
    r"earnings dates?,\s*call summary|precio de las acciones|estado de resultados|"
    r"stock price today\s*\||intrinsic valuation and fundamental analysis|"
    r"analyst ratings\s*&\s*price targets|stock:\s*price,\s*chart and results|"
    r"株価 今日)",
    re.IGNORECASE,
)
_OFFTOPIC_NOISE_RE = re.compile(
    r"(復仇者聯盟|復聯5|復5|avengers\s*5|eternals>|marvel|dinesy|投影幕|"
    r"跌至5度|英超|護級|數碼暴龍|茶餐廳|淋紅油|迷姦|腳臭|戲院放映|"
    r"부산 첫 ‘웰컴센터’|피치홍삼|기프티콘|고향사랑기부제|국가과학기술자|리더급 국가과학)",
    re.IGNORECASE,
)


def is_seo_or_offtopic_noise(text: str, source: str = "", ticker: str = "") -> bool:
    """
    Detect non-news SEO quote/calendar stubs (e.g., TipRanks/StockAnalysis/Yahoo Finance)
    and false-positive forum threads (e.g., LIHKG 'Avengers 5' matching '0005.HK').
    """
    t = normalize_text(text)
    if not t:
        return True
    if _SEO_QUOTE_RE.search(t):
        return True
    if _OFFTOPIC_NOISE_RE.search(t):
        return True
    return False


def compute_engagement_weight(post: SocialPost) -> float:
    """
    Smooth log-scaled engagement weight combining likes, reposts, views, replies,
    and author followers so viral credible posts matter more without letting one
    outlier dominate the signal.
    """
    raw = (
        1.0
        + 1.5 * math.log1p(max(0, post.likes))
        + 2.0 * math.log1p(max(0, post.reposts))
        + 1.0 * math.log1p(max(0, post.replies))
        + 0.4 * math.log1p(max(0, post.views))
        + 0.6 * math.log1p(max(0, post.author_followers))
    )
    # Dampen suspected spam smoothly
    penalty = max(0.05, 1.0 - post.spam_score)
    return round(raw * penalty, 4)


def clean_social_posts(
    posts: List[SocialPost],
    spam_threshold: float = 0.6,
) -> Tuple[List[SocialPost], int, int]:
    """
    Clean, detect language, deduplicate, and score spam for social posts.
    Returns (valid_posts, duplicate_count, spam_count).
    """
    seen_fps: set[str] = set()
    author_counts: dict[str, int] = {}
    for p in posts:
        key = f"{p.source}:{p.author}"
        author_counts[key] = author_counts.get(key, 0) + 1

    valid: List[SocialPost] = []
    n_dup = 0
    n_spam = 0
    for p in posts:
        norm = normalize_text(p.text)
        p.language = detect_language(norm) if p.language == "unknown" else p.language
        fp = fingerprint_text(norm)
        if fp in seen_fps:
            p.is_duplicate = True
            n_dup += 1
            continue
        seen_fps.add(fp)

        p.spam_score = compute_spam_score(p.text, author_counts.get(f"{p.source}:{p.author}", 1))
        if p.spam_score >= spam_threshold:
            n_spam += 1
            continue

        p.engagement_weight = compute_engagement_weight(p)
        valid.append(p)

    return valid, n_dup, n_spam

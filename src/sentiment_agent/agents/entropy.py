"""
Behavioral Entropy, Herding & Burst Detection module.

Computes pure-Python / NumPy information-theoretic crowd signals from social
posts, news items, and per-post sentiment scores:
- Discretized Shannon sentiment entropy (normalized to [0.0, 1.0])
- Sentiment disagreement (population std dev)
- Herding score (0..100) and regime label
- Contrarian crowding warning
- Temporal & near-duplicate burst detection
- News vs. social lead-lag classification
- Sentiment acceleration (2nd derivative across 48h buckets)
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence, Tuple

import numpy as np
from pydantic import BaseModel, Field

HerdingLabel = Literal[
    "EXTREME_BULL_HERD",
    "EXTREME_BEAR_HERD",
    "CROWDED_CONSENSUS",
    "BALANCED",
    "FRAGMENTED",
]
LeadLagLabel = Literal["NEWS_LED", "SOCIAL_LED", "SYNC", "QUIET"]

_SENTIMENT_POS_THRESHOLD = 0.12
_SENTIMENT_NEG_THRESHOLD = -0.12
_LOG3 = math.log(3.0)
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_NON_WORD_RE = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")


class EntropyProfile(BaseModel):
    ticker: str
    n_posts: int = 0
    normalized_entropy: float = Field(default=1.0, ge=0.0, le=1.0)
    disagreement_std: float = Field(default=0.0, ge=0.0)
    herding_score: float = Field(default=0.0, ge=0.0, le=100.0)
    herding_label: HerdingLabel = "BALANCED"
    contrarian_warning: bool = False
    burst_detected: bool = False
    max_posts_1h: int = 0
    lead_lag_label: LeadLagLabel = "QUIET"
    sentiment_acceleration: float = 0.0
    interpretation: str = ""


def _field(obj: Any, name: str, default: Any = None) -> Any:
    """Safely read a field from either a Pydantic model/object or a dict."""
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _parse_ts(value: Any) -> Optional[datetime]:
    """Parse a datetime or ISO-8601 string into a UTC-aware datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    return None


def _stem_signature(text: str) -> str:
    """Normalize text into a compact stem signature for near-duplicate checks."""
    if not text:
        return ""
    cleaned = _URL_RE.sub(" ", text.lower())
    cleaned = _NON_WORD_RE.sub(" ", cleaned)
    cleaned = _SPACE_RE.sub(" ", cleaned).strip()
    if not cleaned:
        return ""
    tokens = cleaned.split()
    if len(tokens) >= 4:
        sig = " ".join(tokens[:4])
    elif len(tokens) >= 2:
        sig = " ".join(tokens)
    else:
        # CJK / Korean / unspaced strings: prefix of characters
        sig = cleaned[:24]
    return sig if len(sig) >= 6 else ""


def _compute_normalized_entropy(scores: Sequence[float]) -> float:
    """Compute Shannon entropy over {BULLISH, BEARISH, NEUTRAL} normalized to [0, 1]."""
    n = len(scores)
    if n == 0:
        return 1.0
    n_bull = sum(1 for s in scores if s >= _SENTIMENT_POS_THRESHOLD)
    n_bear = sum(1 for s in scores if s <= _SENTIMENT_NEG_THRESHOLD)
    n_neut = n - n_bull - n_bear
    entropy = 0.0
    for count in (n_bull, n_bear, n_neut):
        if count > 0:
            p = count / n
            entropy -= p * math.log(p)
    return float(np.clip(entropy / _LOG3, 0.0, 1.0))


def _max_window_count(sorted_ts: Sequence[float], window_seconds: float) -> Tuple[int, Optional[int]]:
    """Return (max_count, start_index_of_earliest_max_or_first_burst_ge4)."""
    n = len(sorted_ts)
    if n == 0:
        return 0, None
    max_count = 0
    best_start: Optional[int] = None
    first_burst_start: Optional[int] = None
    right = 0
    for left in range(n):
        while right < n and (sorted_ts[right] - sorted_ts[left]) <= window_seconds:
            right += 1
        count = right - left
        if count >= 4 and first_burst_start is None:
            first_burst_start = left
        if count > max_count:
            max_count = count
            best_start = left
    return max_count, (first_burst_start if first_burst_start is not None else best_start)


def _detect_burst(
    post_records: Sequence[Tuple[float, str, str]],
) -> Tuple[bool, int, Optional[float]]:
    """
    Detect temporal or near-duplicate bursts.

    post_records: tuples of (epoch_seconds, post_id, text).
    Returns: (burst_detected, max_posts_1h, earliest_burst_median_ts).
    """
    if not post_records:
        return False, 0, None

    # Deduplicate by non-empty post_id for distinct-post counting
    seen_ids = set()
    unique_records: List[Tuple[float, str, str]] = []
    for ts, pid, text in post_records:
        if pid:
            if pid in seen_ids:
                continue
            seen_ids.add(pid)
        unique_records.append((ts, pid, text))

    unique_records.sort(key=lambda r: r[0])
    sorted_ts = [r[0] for r in unique_records]

    max_1h, burst_idx = _max_window_count(sorted_ts, 3600.0)
    time_burst = max_1h >= 4

    earliest_burst_ts: Optional[float] = None
    if time_burst and burst_idx is not None:
        anchor = sorted_ts[burst_idx]
        window_ts = [t for t in sorted_ts[burst_idx:] if (t - anchor) <= 3600.0]
        earliest_burst_ts = float(np.median(window_ts))

    # Near-duplicate stem burst: >= 3 occurrences of same stem within 2h (7200s)
    stem_times: Dict[str, List[float]] = defaultdict(list)
    for ts, _pid, text in unique_records:
        sig = _stem_signature(text)
        if sig:
            stem_times[sig].append(ts)

    dup_burst = False
    for times in stem_times.values():
        if len(times) < 3:
            continue
        left = 0
        for right in range(len(times)):
            while (times[right] - times[left]) > 7200.0:
                left += 1
            if (right - left + 1) >= 3:
                dup_burst = True
                if earliest_burst_ts is None:
                    earliest_burst_ts = float(np.median(times[left : right + 1]))
                break
        if dup_burst:
            break

    return (time_burst or dup_burst), int(max_1h), earliest_burst_ts


def _compute_lead_lag(
    sorted_post_ts: Sequence[float],
    earliest_burst_ts: Optional[float],
    sorted_news_ts: Sequence[float],
) -> LeadLagLabel:
    """Compare median timestamp of earliest social wave vs. earliest news wave."""
    if not sorted_post_ts or not sorted_news_ts:
        return "QUIET"

    if earliest_burst_ts is not None:
        social_wave = earliest_burst_ts
    else:
        social_wave = float(np.median(sorted_post_ts[: min(3, len(sorted_post_ts))]))

    news_anchor = sorted_news_ts[0]
    news_cluster = [t for t in sorted_news_ts if (t - news_anchor) <= 6 * 3600.0][:3]
    news_wave = float(np.median(news_cluster))

    diff_minutes = (social_wave - news_wave) / 60.0
    if diff_minutes >= 20.0:
        return "NEWS_LED"
    if diff_minutes <= -20.0:
        return "SOCIAL_LED"
    return "SYNC"


def _compute_sentiment_acceleration(scored_ts: Sequence[Tuple[float, float]]) -> float:
    """2nd derivative: recent 48h velocity minus prior 48h velocity."""
    if len(scored_ts) < 3:
        return 0.0
    ref = max(t for t, _ in scored_ts)
    h48 = 48.0 * 3600.0
    b0: List[float] = []
    b1: List[float] = []
    b2: List[float] = []
    for ts, score in scored_ts:
        age = ref - ts
        if age < 0.0:
            continue
        if age < h48:
            b0.append(score)
        elif age < 2.0 * h48:
            b1.append(score)
        elif age <= 3.0 * h48:
            b2.append(score)
    if not b0 or not b1 or not b2:
        return 0.0
    v_recent = float(np.mean(b0)) - float(np.mean(b1))
    v_prior = float(np.mean(b1)) - float(np.mean(b2))
    return round(v_recent - v_prior, 3)


def _classify_herding(
    n_scored: int,
    norm_entropy: float,
    disagreement_std: float,
    herding_score: float,
    mean_sent: float,
) -> HerdingLabel:
    if n_scored == 0:
        return "BALANCED"
    if herding_score >= 62.0 and mean_sent >= 0.25:
        return "EXTREME_BULL_HERD"
    if herding_score >= 62.0 and mean_sent <= -0.25:
        return "EXTREME_BEAR_HERD"
    if herding_score >= 45.0 and abs(mean_sent) >= 0.12:
        return "CROWDED_CONSENSUS"
    if norm_entropy >= 0.75 or disagreement_std >= 0.38:
        return "FRAGMENTED"
    return "BALANCED"


def _build_interpretation(
    ticker: str,
    n_posts: int,
    norm_entropy: float,
    herding_score: float,
    herding_label: HerdingLabel,
    contrarian_warning: bool,
    burst_detected: bool,
    lead_lag_label: LeadLagLabel,
) -> str:
    if n_posts == 0:
        return f"{ticker} has no social posts yet, so crowd entropy defaults to maximum uncertainty (1.00)."
    label_text = herding_label.replace("_", " ").lower()
    parts = [
        f"{ticker} shows {label_text} (entropy {norm_entropy:.2f}, herding {herding_score:.0f}/100)"
    ]
    if contrarian_warning:
        parts.append("with a contrarian crowding warning active")
    if burst_detected:
        parts.append("amid a detected posting burst")
    if lead_lag_label == "NEWS_LED":
        parts.append("led by news flow.")
    elif lead_lag_label == "SOCIAL_LED":
        parts.append("led by social chatter ahead of news.")
    elif lead_lag_label == "SYNC":
        parts.append("moving in sync with news flow.")
    else:
        parts.append("with quiet cross-channel timing.")
    return " ".join(parts)


def compute_entropy_profile(
    ticker: str,
    posts: list,
    news_items: list,
    post_sentiments: dict[str, float],
) -> dict:
    """
    Compute behavioral entropy, herding, burst, lead-lag, and acceleration signals.

    Accepts `posts` and `news_items` as either Pydantic models (`SocialPost` /
    `NewsItem`) or plain dictionaries, and returns a JSON-serializable dict
    matching `EntropyProfile`.
    """
    posts = posts or []
    news_items = news_items or []
    post_sentiments = post_sentiments or {}

    scores: List[float] = []
    scored_ts: List[Tuple[float, float]] = []
    post_records: List[Tuple[float, str, str]] = []
    sorted_post_ts_raw: List[float] = []

    for idx, post in enumerate(posts):
        raw_id = _field(post, "post_id", _field(post, "id", ""))
        pid = str(raw_id) if raw_id is not None else ""
        text = str(_field(post, "text", "") or "")
        ts_dt = _parse_ts(_field(post, "timestamp_utc", _field(post, "timestamp", None)))

        if ts_dt is not None:
            epoch = ts_dt.timestamp()
            post_records.append((epoch, pid or f"__idx_{idx}", text))
            sorted_post_ts_raw.append(epoch)

        if pid and pid in post_sentiments:
            score = float(np.clip(float(post_sentiments[pid]), -1.0, 1.0))
            scores.append(score)
            if ts_dt is not None:
                scored_ts.append((ts_dt.timestamp(), score))

    sorted_post_ts_raw.sort()

    news_ts: List[float] = []
    for item in news_items:
        ts_dt = _parse_ts(_field(item, "timestamp_utc", _field(item, "timestamp", None)))
        if ts_dt is not None:
            news_ts.append(ts_dt.timestamp())
    news_ts.sort()

    n_posts = len(posts)
    n_scored = len(scores)
    norm_entropy = round(_compute_normalized_entropy(scores), 3)
    if n_scored > 0:
        arr = np.asarray(scores, dtype=float)
        mean_sent = float(np.mean(arr))
        disagreement_std = round(float(np.std(arr)), 3)
        concentration = 1.0 - norm_entropy
        abs_mean_scaled = min(1.0, abs(mean_sent) / 0.60)
        herding_score = round(
            float(np.clip(100.0 * (0.55 * concentration + 0.45 * abs_mean_scaled), 0.0, 100.0)),
            1,
        )
    else:
        mean_sent = 0.0
        disagreement_std = 0.0
        herding_score = 0.0

    herding_label = _classify_herding(
        n_scored=n_scored,
        norm_entropy=norm_entropy,
        disagreement_std=disagreement_std,
        herding_score=herding_score,
        mean_sent=mean_sent,
    )
    contrarian_warning = bool(herding_score >= 62.0 and abs(mean_sent) >= 0.25)
    burst_detected, max_posts_1h, earliest_burst_ts = _detect_burst(post_records)
    lead_lag_label = _compute_lead_lag(sorted_post_ts_raw, earliest_burst_ts, news_ts)
    sentiment_acceleration = _compute_sentiment_acceleration(scored_ts)

    interpretation = _build_interpretation(
        ticker=ticker,
        n_posts=n_posts,
        norm_entropy=norm_entropy,
        herding_score=herding_score,
        herding_label=herding_label,
        contrarian_warning=contrarian_warning,
        burst_detected=burst_detected,
        lead_lag_label=lead_lag_label,
    )

    profile = EntropyProfile(
        ticker=ticker,
        n_posts=n_posts,
        normalized_entropy=norm_entropy,
        disagreement_std=disagreement_std,
        herding_score=herding_score,
        herding_label=herding_label,
        contrarian_warning=contrarian_warning,
        burst_detected=burst_detected,
        max_posts_1h=max_posts_1h,
        lead_lag_label=lead_lag_label,
        sentiment_acceleration=sentiment_acceleration,
        interpretation=interpretation,
    )
    return profile.model_dump()

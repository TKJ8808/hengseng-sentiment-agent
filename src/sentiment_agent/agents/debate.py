"""Adversarial Bull vs. Bear Debate + Risk Arbiter module.

Inspired by role-separated multi-agent debate architectures (TradingAgents /
options-strategy-radar). Produces deterministic, citation-grounded Bull and
Bear cases plus a Risk Arbiter conviction score and verdict for each ticker.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, Field

ArbiterVerdict = Literal["HIGH_CONVICTION", "MODERATE", "CAUTION", "AVOID"]
StanceLabel = Literal["BULLISH", "BEARISH", "NEUTRAL"]


class DebateArgument(BaseModel):
    """Single grounded, cited argument emitted by a debate advocate."""

    role: str  # "BULL" or "BEAR"
    claim: str
    citation: str
    weight: float = Field(ge=0.0, le=1.0)


class TickerDebate(BaseModel):
    """Structured Bull vs. Bear debate output with Risk Arbiter ruling."""

    ticker: str
    bull_case: List[DebateArgument] = Field(default_factory=list)
    bear_case: List[DebateArgument] = Field(default_factory=list)
    arbiter_verdict: ArbiterVerdict
    conviction_score: float = Field(ge=0.0, le=100.0)
    preferred_stance: StanceLabel
    rationale: str
    mode: str = "deterministic-arbiter-v1"


# Lightweight multilingual keyword sets used ONLY when raw SocialPost/NewsItem
# objects lack a pre-computed sentiment_score field.
_BULL_TERMS: Tuple[str, ...] = (
    "bull",
    "bullish",
    "buy",
    "long",
    "breakout",
    "beat",
    "beats",
    "upgrade",
    "surge",
    "rally",
    "strong",
    "growth",
    "upside",
    "buyback",
    "dividend",
    "outperform",
    "record",
    "recovery",
    "stimulus",
    "rebound",
    "optimistic",
    "gain",
    "support",
    "accumulate",
    "利好",
    "看漲",
    "買入",
    "突破",
    "回購",
    "反彈",
    "強勁",
    "超預期",
    "매수",
    "상승",
    "호재",
    "돌파",
    "실적 개선",
    "강세",
    "반등",
)

_BEAR_TERMS: Tuple[str, ...] = (
    "bear",
    "bearish",
    "sell",
    "short",
    "miss",
    "misses",
    "downgrade",
    "plunge",
    "crash",
    "weak",
    "drop",
    "downside",
    "tariff",
    "tariffs",
    "ban",
    "sanction",
    "lawsuit",
    "probe",
    "cut",
    "warning",
    "risk",
    "overvalued",
    "bubble",
    "layoff",
    "dump",
    "panic",
    "headwind",
    "underperform",
    "利空",
    "看跌",
    "沽空",
    "下跌",
    "關稅",
    "制裁",
    "疲弱",
    "減持",
    "暴跌",
    "매도",
    "하락",
    "악재",
    "관세",
    "약세",
    "급락",
    "경고",
)


def _as_dict(obj: Any) -> Dict[str, Any]:
    """Safely convert a Pydantic model, mapping, or object to a plain dict."""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    if hasattr(obj, "__dict__"):
        return vars(obj)
    return {}


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        num = float(val)
        return num if num == num else default  # guard NaN
    except (TypeError, ValueError):
        return default


def _format_ts(ts: Any) -> str:
    if isinstance(ts, datetime):
        return ts.strftime("%Y-%m-%d %H:%MZ")
    if ts:
        text = str(ts).replace("T", " ")
        return text[:16]
    return "n/a"


def _truncate(text: str, max_len: int = 96) -> str:
    cleaned = " ".join((text or "").split())
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _estimate_text_sentiment(text: str) -> float:
    """Fast deterministic fallback scorer when items have no sentiment_score."""
    low = (text or "").lower()
    if not low:
        return 0.0
    bull_hits = sum(1 for tok in _BULL_TERMS if tok in low)
    bear_hits = sum(1 for tok in _BEAR_TERMS if tok in low)
    total = bull_hits + bear_hits
    if total == 0:
        return 0.0
    return _clamp((bull_hits - bear_hits) / max(total, 2), -1.0, 1.0)


def _extract_item_info(item: Any, kind: str) -> Dict[str, Any]:
    """Normalize a SocialPost, NewsItem, or plain dict for citation & scoring."""
    d = _as_dict(item)
    if kind == "social":
        item_id = str(d.get("post_id") or d.get("item_id") or d.get("id") or "post")
        source = str(d.get("source") or "social")
        text = str(d.get("text") or d.get("title") or "")
    else:
        item_id = str(d.get("news_id") or d.get("item_id") or d.get("id") or "news")
        source = str(
            d.get("source_domain") or d.get("provider") or d.get("source") or "news"
        )
        title = str(d.get("title") or "")
        snippet = str(d.get("snippet") or "")
        text = title if title else snippet
        scoring_text = f"{title} {snippet}".strip()
    if kind == "social":
        scoring_text = text

    ts = _format_ts(d.get("timestamp_utc") or d.get("timestamp"))
    raw_score = d.get("sentiment_score")
    if raw_score is None:
        raw_score = d.get("sentiment")
    if raw_score is None:
        raw_score = d.get("score")
    if raw_score is None:
        score = _estimate_text_sentiment(scoring_text)
    else:
        score = _clamp(_safe_float(raw_score, 0.0), -1.0, 1.0)

    is_dup = bool(d.get("is_duplicate", False))
    spam = _safe_float(d.get("spam_score", 0.0), 0.0)
    engagement = _safe_float(d.get("engagement_weight", 1.0), 1.0)

    return {
        "kind": kind,
        "id": item_id,
        "source": source,
        "ts": ts,
        "text": text,
        "score": score,
        "is_duplicate": is_dup,
        "spam_score": spam,
        "engagement": engagement,
    }


def _rank_top_evidence(
    posts: Sequence[Any], news: Sequence[Any]
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Return (strongest_positive, strongest_negative) across non-spam posts & news."""
    candidates: List[Dict[str, Any]] = []
    for p in posts or []:
        info = _extract_item_info(p, "social")
        if info["is_duplicate"] or info["spam_score"] >= 0.7 or not info["text"]:
            continue
        candidates.append(info)
    for n in news or []:
        info = _extract_item_info(n, "news")
        if not info["text"]:
            continue
        candidates.append(info)

    positives = [c for c in candidates if c["score"] >= 0.08]
    negatives = [c for c in candidates if c["score"] <= -0.08]

    # Prefer higher |score| with slight tie-break boost for news / higher engagement.
    def _rank_key(c: Dict[str, Any]) -> float:
        news_bonus = 0.04 if c["kind"] == "news" else 0.0
        eng_bonus = min(max(c["engagement"] - 1.0, 0.0) * 0.02, 0.08)
        return abs(c["score"]) + news_bonus + eng_bonus

    strongest_pos = max(positives, key=_rank_key) if positives else None
    strongest_neg = max(negatives, key=_rank_key) if negatives else None
    return strongest_pos, strongest_neg


def _cite_item(item: Dict[str, Any]) -> str:
    return f"{item['source']} | {item['ts']} | {item['id']}"


def _format_zone_range(zone: Dict[str, Any]) -> str:
    low = _safe_float(zone.get("low"), 0.0)
    high = _safe_float(zone.get("high"), 0.0)
    if low or high:
        return f"{low:.2f}-{high:.2f}"
    return "active"


def _latest_structure_event(
    smc: Dict[str, Any], direction: str, preferred_types: Sequence[str]
) -> Optional[Dict[str, Any]]:
    events = smc.get("structure_events") or []
    best: Optional[Dict[str, Any]] = None
    for raw in events:
        ev = _as_dict(raw)
        ev_type = str(ev.get("event_type") or "")
        ev_dir = str(ev.get("direction") or "").upper()
        if ev_dir == direction and ev_type in preferred_types:
            best = ev
    return best


def _build_bull_case(
    ticker: str,
    summary: Dict[str, Any],
    pred: Dict[str, Any],
    smc: Dict[str, Any],
    contagion: Dict[str, Any],
    macro_risk: Dict[str, Any],
    strongest_pos: Optional[Dict[str, Any]],
) -> List[DebateArgument]:
    args: List[DebateArgument] = []

    # 1. Strongest positive social/news post
    if strongest_pos is not None:
        snippet = _truncate(strongest_pos["text"], 88)
        score = strongest_pos["score"]
        weight = _clamp(0.45 + abs(score) * 0.45, 0.35, 0.92)
        args.append(
            DebateArgument(
                role="BULL",
                claim=(
                    f"Positive {strongest_pos['kind']} catalyst ({score:+.2f}): "
                    f"\"{snippet}\""
                ),
                citation=_cite_item(strongest_pos),
                weight=round(weight, 2),
            )
        )
    elif summary.get("sample_bullish_post"):
        snippet = _truncate(str(summary["sample_bullish_post"]), 88)
        args.append(
            DebateArgument(
                role="BULL",
                claim=f"Constructive retail tone highlighted: \"{snippet}\"",
                citation=f"summary:{ticker}:sample_bullish_post",
                weight=0.45,
            )
        )

    # 2. Positive sentiment velocity or news sentiment
    velocity = _safe_float(summary.get("sentiment_velocity"), 0.0)
    news_sent = _safe_float(summary.get("news_sentiment"), 0.0)
    if velocity >= 0.05 or news_sent >= 0.08:
        parts = []
        cite_parts = []
        if news_sent >= 0.08:
            parts.append(f"institutional news sentiment is {news_sent:+.2f}")
            cite_parts.append(f"news_sentiment={news_sent:+.2f}")
        if velocity >= 0.05:
            parts.append(f"48h sentiment velocity accelerated ({velocity:+.2f})")
            cite_parts.append(f"velocity={velocity:+.2f}")
        weight = _clamp(0.35 + max(news_sent, 0.0) * 0.55 + max(velocity, 0.0) * 0.45, 0.3, 0.9)
        args.append(
            DebateArgument(
                role="BULL",
                claim="Momentum backing: " + " and ".join(parts) + ".",
                citation=f"summary:{ticker}:" + ",".join(cite_parts),
                weight=round(weight, 2),
            )
        )

    # 3. Bullish SMC structure (BULL OB / BOS / DISCOUNT zone)
    if smc:
        bias = str(smc.get("structure_bias") or "RANGING").upper()
        zone = str(smc.get("price_zone") or "EQUILIBRIUM").upper()
        bull_ob = _as_dict(smc.get("nearest_bull_ob"))
        bull_bos = _latest_structure_event(smc, "BULLISH", ("BOS", "CHoCH"))
        smc_bits: List[str] = []
        cite_bits: List[str] = []
        strength = 0.0
        if bull_ob and not bull_ob.get("mitigated", False):
            smc_bits.append(f"unmitigated BULL OB ({_format_zone_range(bull_ob)})")
            cite_bits.append("BULL_OB")
            strength += 0.30
        if bull_bos:
            ev_type = str(bull_bos.get("event_type"))
            smc_bits.append(f"bullish {ev_type} at {_safe_float(bull_bos.get('price')):.2f}")
            cite_bits.append(ev_type)
            strength += 0.25
        if zone == "DISCOUNT":
            pos_pct = _safe_float(smc.get("range_position_pct"), 50.0)
            smc_bits.append(f"trading in DISCOUNT zone ({pos_pct:.0f}% of range)")
            cite_bits.append(f"zone=DISCOUNT({pos_pct:.0f}%)")
            strength += 0.25
        if bias == "BULLISH" and not smc_bits:
            smc_bits.append("SMC market structure bias is BULLISH")
            cite_bits.append("bias=BULLISH")
            strength += 0.25
        if smc_bits:
            args.append(
                DebateArgument(
                    role="BULL",
                    claim="SMC supports upside: " + ", ".join(smc_bits) + ".",
                    citation=f"smc:{ticker}:" + ",".join(cite_bits),
                    weight=round(_clamp(0.32 + strength, 0.35, 0.92), 2),
                )
            )

    # 4. Positive n+1 forecast
    pred_ret = _safe_float(pred.get("predicted_return_pct"), 0.0)
    pred_dir = str(pred.get("predicted_direction") or "").upper()
    if pred_ret >= 0.25 or (pred_dir == "BULLISH" and pred_ret > 0):
        model_used = str(pred.get("model_used") or "ensemble")
        target = _safe_float(pred.get("predicted_close_n1"), 0.0)
        target_note = f" to {target:.2f}" if target > 0 else ""
        args.append(
            DebateArgument(
                role="BULL",
                claim=f"Model projects n+1 upside of {pred_ret:+.2f}%{target_note}.",
                citation=f"forecast:{ticker}:{model_used}:n1={pred_ret:+.2f}%",
                weight=round(_clamp(0.38 + min(pred_ret / 5.0, 0.45), 0.35, 0.86), 2),
            )
        )

    # 5. Positive contagion / macro fit
    net_contagion = _safe_float(contagion.get("net_contagion"), 0.0)
    macro_fit = _safe_float(macro_risk.get("macro_fit_score"), 0.0)
    if net_contagion >= 0.05 or macro_fit >= 10.0:
        bits = []
        cite_bits = []
        if macro_fit >= 10.0:
            tag = str(macro_risk.get("key_risk_tag") or "Tailwind")
            bits.append(f"macro fit score {macro_fit:+.0f} ({tag})")
            cite_bits.append(f"macro_fit={macro_fit:+.0f}")
        if net_contagion >= 0.05:
            drivers = contagion.get("top_drivers") or []
            driver_str = f" via {drivers[0]}" if drivers else ""
            bits.append(f"positive graph contagion {net_contagion:+.2f}{driver_str}")
            cite_bits.append(f"net_contagion={net_contagion:+.2f}")
        weight = _clamp(0.32 + max(macro_fit / 160.0, 0.0) + max(net_contagion, 0.0) * 0.6, 0.3, 0.84)
        args.append(
            DebateArgument(
                role="BULL",
                claim="Cross-asset tailwind: " + " and ".join(bits) + ".",
                citation=f"macro_kg:{ticker}:" + ",".join(cite_bits),
                weight=round(weight, 2),
            )
        )

    args.sort(key=lambda a: a.weight, reverse=True)
    return args[:3]


def _build_bear_case(
    ticker: str,
    summary: Dict[str, Any],
    pred: Dict[str, Any],
    smc: Dict[str, Any],
    entropy: Dict[str, Any],
    contagion: Dict[str, Any],
    macro_risk: Dict[str, Any],
    global_regime: str,
    strongest_neg: Optional[Dict[str, Any]],
) -> List[DebateArgument]:
    args: List[DebateArgument] = []

    # 1. Strongest negative social/news post
    if strongest_neg is not None:
        snippet = _truncate(strongest_neg["text"], 88)
        score = strongest_neg["score"]
        weight = _clamp(0.45 + abs(score) * 0.45, 0.35, 0.92)
        args.append(
            DebateArgument(
                role="BEAR",
                claim=(
                    f"Negative {strongest_neg['kind']} signal ({score:+.2f}): "
                    f"\"{snippet}\""
                ),
                citation=_cite_item(strongest_neg),
                weight=round(weight, 2),
            )
        )
    elif summary.get("sample_bearish_post"):
        snippet = _truncate(str(summary["sample_bearish_post"]), 88)
        args.append(
            DebateArgument(
                role="BEAR",
                claim=f"Skeptical retail thread flagged: \"{snippet}\"",
                citation=f"summary:{ticker}:sample_bearish_post",
                weight=0.45,
            )
        )

    # 2. Contrarian herding / retail-news divergence warning
    div = _safe_float(summary.get("retail_news_divergence"), 0.0)
    contrarian = bool(entropy.get("contrarian_warning", False))
    herding_label = str(entropy.get("herding_label") or "")
    herding_score = _safe_float(entropy.get("herding_score"), 0.0)
    burst = bool(entropy.get("burst_detected", False))
    crowd_bits: List[str] = []
    cite_bits: List[str] = []
    crowd_weight = 0.0

    if contrarian or herding_label in ("EXTREME_BULL_HERD", "EXTREME_BEAR_HERD"):
        label_txt = herding_label or "CROWDED_HERD"
        crowd_bits.append(f"contrarian crowding alert ({label_txt}, score {herding_score:.0f}/100)")
        cite_bits.append(f"herding={label_txt}({herding_score:.0f})")
        crowd_weight += 0.45
    if div <= -0.18:
        crowd_bits.append(f"negative retail-vs-news divergence ({div:+.2f})")
        cite_bits.append(f"divergence={div:+.2f}")
        crowd_weight += 0.30
    elif div >= 0.25:
        crowd_bits.append(f"retail euphoria outrunning news ({div:+.2f})")
        cite_bits.append(f"divergence={div:+.2f}")
        crowd_weight += 0.32
    if burst:
        crowd_bits.append("abnormal posting burst detected")
        cite_bits.append("burst_detected=true")
        crowd_weight += 0.18

    if crowd_bits:
        args.append(
            DebateArgument(
                role="BEAR",
                claim="Crowding risk: " + "; ".join(crowd_bits) + ".",
                citation=f"entropy:{ticker}:" + ",".join(cite_bits),
                weight=round(_clamp(0.32 + crowd_weight, 0.35, 0.94), 2),
            )
        )

    # 3. Bearish SMC structure (BEAR OB / PREMIUM zone / CHoCH)
    if smc:
        bias = str(smc.get("structure_bias") or "RANGING").upper()
        zone = str(smc.get("price_zone") or "EQUILIBRIUM").upper()
        bear_ob = _as_dict(smc.get("nearest_bear_ob"))
        bear_choch = _latest_structure_event(smc, "BEARISH", ("CHoCH", "BOS"))
        smc_bits = []
        smc_cite = []
        strength = 0.0
        if bear_ob and not bear_ob.get("mitigated", False):
            smc_bits.append(f"unmitigated BEAR OB supply ({_format_zone_range(bear_ob)})")
            smc_cite.append("BEAR_OB")
            strength += 0.30
        if zone == "PREMIUM":
            pos_pct = _safe_float(smc.get("range_position_pct"), 50.0)
            smc_bits.append(f"stretched in PREMIUM zone ({pos_pct:.0f}% of range)")
            smc_cite.append(f"zone=PREMIUM({pos_pct:.0f}%)")
            strength += 0.28
        if bear_choch:
            ev_type = str(bear_choch.get("event_type"))
            smc_bits.append(f"bearish {ev_type} at {_safe_float(bear_choch.get('price')):.2f}")
            smc_cite.append(ev_type)
            strength += 0.26
        if bias == "BEARISH" and not smc_bits:
            smc_bits.append("SMC market structure bias is BEARISH")
            smc_cite.append("bias=BEARISH")
            strength += 0.25
        if smc_bits:
            args.append(
                DebateArgument(
                    role="BEAR",
                    claim="SMC flags downside risk: " + ", ".join(smc_bits) + ".",
                    citation=f"smc:{ticker}:" + ",".join(smc_cite),
                    weight=round(_clamp(0.32 + strength, 0.35, 0.92), 2),
                )
            )

    # 4. Negative n+1 forecast or wide uncertainty band
    pred_ret = _safe_float(pred.get("predicted_return_pct"), 0.0)
    pred_dir = str(pred.get("predicted_direction") or "").upper()
    curr_px = _safe_float(
        pred.get("current_price") or summary.get("current_price"), 0.0
    )
    lo_px = _safe_float(pred.get("lower_90_pct_price"), 0.0)
    hi_px = _safe_float(pred.get("upper_90_pct_price"), 0.0)
    band_pct = ((hi_px - lo_px) / curr_px) if (curr_px > 0 and hi_px > lo_px) else 0.0
    model_used = str(pred.get("model_used") or "ensemble")

    if pred_ret <= -0.25 or (pred_dir == "BEARISH" and pred_ret < 0):
        args.append(
            DebateArgument(
                role="BEAR",
                claim=(
                    f"Model projects n+1 downside of {pred_ret:+.2f}%"
                    + (f" (90% band width {band_pct * 100:.1f}%)." if band_pct >= 0.04 else ".")
                ),
                citation=f"forecast:{ticker}:{model_used}:n1={pred_ret:+.2f}%",
                weight=round(_clamp(0.40 + min(abs(pred_ret) / 5.0, 0.45), 0.35, 0.88), 2),
            )
        )
    elif band_pct >= 0.06:
        args.append(
            DebateArgument(
                role="BEAR",
                claim=(
                    f"Wide 90% prediction interval ({band_pct * 100:.1f}% of spot) "
                    "signals elevated forecast uncertainty."
                ),
                citation=f"forecast:{ticker}:{model_used}:band90={band_pct * 100:.1f}%",
                weight=round(_clamp(0.35 + min(band_pct * 3.0, 0.35), 0.35, 0.72), 2),
            )
        )

    # 5. Tariff / macro / contagion headwind
    regime_norm = (global_regime or "MIXED").upper()
    shock = _safe_float(macro_risk.get("event_shock_score"), 0.0)
    macro_fit = _safe_float(macro_risk.get("macro_fit_score"), 0.0)
    net_contagion = _safe_float(contagion.get("net_contagion"), 0.0)
    macro_bits: List[str] = []
    macro_cite: List[str] = []
    m_weight = 0.0
    if regime_norm == "RISK-OFF":
        macro_bits.append("global regime is RISK-OFF")
        macro_cite.append("regime=RISK-OFF")
        m_weight += 0.32
    if shock <= -0.15:
        tag = str(macro_risk.get("key_risk_tag") or "event headwind")
        macro_bits.append(f"negative event shock ({shock:+.2f}, {tag})")
        macro_cite.append(f"event_shock={shock:+.2f}")
        m_weight += min(abs(shock) * 0.65, 0.40)
    elif macro_fit <= -10.0:
        macro_bits.append(f"adverse macro fit ({macro_fit:+.0f})")
        macro_cite.append(f"macro_fit={macro_fit:+.0f}")
        m_weight += min(abs(macro_fit) / 150.0, 0.32)
    if net_contagion <= -0.05:
        drivers = contagion.get("top_drivers") or []
        driver_str = f" via {drivers[0]}" if drivers else ""
        macro_bits.append(f"negative KG contagion ({net_contagion:+.2f}{driver_str})")
        macro_cite.append(f"net_contagion={net_contagion:+.2f}")
        m_weight += min(abs(net_contagion) * 0.55, 0.32)

    if macro_bits:
        args.append(
            DebateArgument(
                role="BEAR",
                claim="Macro/tariff headwind: " + "; ".join(macro_bits) + ".",
                citation=f"macro_kg:{ticker}:" + ",".join(macro_cite),
                weight=round(_clamp(0.30 + m_weight, 0.35, 0.92), 2),
            )
        )

    args.sort(key=lambda a: a.weight, reverse=True)
    return args[:3]


def _sign(val: float, pos_thresh: float, neg_thresh: float) -> int:
    if val >= pos_thresh:
        return 1
    if val <= neg_thresh:
        return -1
    return 0


def _score_to_verdict(score: float) -> ArbiterVerdict:
    if score >= 72.0:
        return "HIGH_CONVICTION"
    if score >= 54.0:
        return "MODERATE"
    if score >= 36.0:
        return "CAUTION"
    return "AVOID"


def _compute_arbiter(
    ticker: str,
    summary: Dict[str, Any],
    pred: Dict[str, Any],
    smc: Dict[str, Any],
    entropy: Dict[str, Any],
    contagion: Dict[str, Any],
    macro_risk: Dict[str, Any],
    global_regime: str,
    bull_case: List[DebateArgument],
    bear_case: List[DebateArgument],
) -> Tuple[float, ArbiterVerdict, StanceLabel, str]:
    regime_norm = (global_regime or "MIXED").upper()

    # 5 core directional pillars in {-1, 0, +1}
    social_sent = _safe_float(
        summary.get("weighted_sentiment", summary.get("combined_sentiment")), 0.0
    )
    news_sent = _safe_float(summary.get("news_sentiment"), 0.0)
    velocity = _safe_float(summary.get("sentiment_velocity"), 0.0)
    div = _safe_float(summary.get("retail_news_divergence"), 0.0)
    macro_fit = _safe_float(macro_risk.get("macro_fit_score"), 0.0)
    shock = _safe_float(macro_risk.get("event_shock_score"), 0.0)
    net_contagion = _safe_float(contagion.get("net_contagion"), 0.0)
    pred_ret = _safe_float(pred.get("predicted_return_pct"), 0.0)
    pred_dir_str = str(pred.get("predicted_direction") or "").upper()
    smc_bias = str(smc.get("structure_bias") or "RANGING").upper()
    price_zone = str(smc.get("price_zone") or "EQUILIBRIUM").upper()

    social_dir = _sign(social_sent, 0.10, -0.10)
    news_dir = _sign(news_sent, 0.08, -0.08)
    smc_dir = 1 if smc_bias == "BULLISH" else (-1 if smc_bias == "BEARISH" else 0)
    if macro_risk:
        macro_dir = _sign(macro_fit, 10.0, -10.0)
    else:
        macro_dir = 1 if regime_norm == "RISK-ON" else (-1 if regime_norm == "RISK-OFF" else 0)

    if pred_dir_str == "BULLISH":
        pred_dir = 1
    elif pred_dir_str == "BEARISH":
        pred_dir = -1
    else:
        pred_dir = _sign(pred_ret, 0.25, -0.25)

    pillars = [
        ("sentiment", social_dir, 1.0),
        ("news", news_dir, 1.1),
        ("SMC", smc_dir, 1.2),
        ("macro", macro_dir, 0.9),
        ("forecast", pred_dir, 1.1),
    ]

    weighted_vote = sum(d * w for _, d, w in pillars)
    if abs(net_contagion) >= 0.08:
        weighted_vote += 0.5 if net_contagion > 0 else -0.5

    if weighted_vote >= 0.9:
        stance: StanceLabel = "BULLISH"
        stance_sign = 1
    elif weighted_vote <= -0.9:
        stance = "BEARISH"
        stance_sign = -1
    else:
        stance = "NEUTRAL"
        stance_sign = 0

    score = 42.0
    aligned_names: List[str] = []
    conflict_names: List[str] = []
    penalties: List[str] = []

    if stance_sign != 0:
        for name, d, _ in pillars:
            if d == stance_sign:
                score += 8.0
                aligned_names.append(name)
            elif d == -stance_sign:
                score -= 6.0
                conflict_names.append(name)

        # Mild confluence bonuses capped at +10
        bonus = 0.0
        if stance_sign * velocity >= 0.05:
            bonus += 3.0
        if stance_sign * net_contagion >= 0.08:
            bonus += 3.0
        if (stance_sign == 1 and price_zone == "DISCOUNT") or (
            stance_sign == -1 and price_zone == "PREMIUM"
        ):
            bonus += 3.0
        if (stance_sign == 1 and regime_norm == "RISK-ON") or (
            stance_sign == -1 and regime_norm == "RISK-OFF"
        ):
            bonus += 3.0
        score += min(bonus, 10.0)
    else:
        pos_cnt = sum(1 for _, d, _ in pillars if d == 1)
        neg_cnt = sum(1 for _, d, _ in pillars if d == -1)
        conflict_pairs = min(pos_cnt, neg_cnt)
        if conflict_pairs:
            score -= conflict_pairs * 4.0
            conflict_names.append(f"{conflict_pairs} split pillar(s)")

    # Risk penalties
    if bool(entropy.get("contrarian_warning", False)):
        score -= 18.0
        penalties.append("contrarian crowding warning")
    if bool(entropy.get("burst_detected", False)):
        score -= 8.0
        penalties.append("social burst")
    if abs(div) >= 0.25:
        score -= 16.0 if abs(div) >= 0.45 else 12.0
        penalties.append(f"retail/news divergence ({div:+.2f})")

    if stance == "BULLISH" and price_zone == "PREMIUM":
        score -= 14.0
        penalties.append("PREMIUM zone chasing")
    elif stance == "BEARISH" and price_zone == "DISCOUNT":
        score -= 14.0
        penalties.append("DISCOUNT zone shorting")

    if regime_norm == "RISK-OFF":
        score -= 12.0 if stance == "BULLISH" else (8.0 if stance == "NEUTRAL" else 4.0)
        penalties.append("RISK-OFF regime")

    if stance == "BULLISH" and shock <= -0.30:
        score -= 8.0
        penalties.append("negative event shock")
    elif stance == "BEARISH" and shock >= 0.30:
        score -= 8.0
        penalties.append("positive event shock")

    curr_px = _safe_float(
        pred.get("current_price") or summary.get("current_price"), 0.0
    )
    lo_px = _safe_float(pred.get("lower_90_pct_price"), 0.0)
    hi_px = _safe_float(pred.get("upper_90_pct_price"), 0.0)
    if curr_px > 0 and hi_px > lo_px and ((hi_px - lo_px) / curr_px) >= 0.08:
        score -= 6.0
        penalties.append("wide forecast band")

    conviction = round(_clamp(score, 0.0, 100.0), 1)
    verdict = _score_to_verdict(conviction)

    # Build crisp 1-2 sentence rationale
    sizing_map = {
        "HIGH_CONVICTION": "supports full standard sizing",
        "MODERATE": "supports measured partial sizing",
        "CAUTION": "warrants reduced probe sizing only",
        "AVOID": "favors standing aside until signals reset",
    }
    if stance == "NEUTRAL" and not aligned_names and not penalties:
        rationale = (
            f"{ticker} shows mixed or insufficient evidence across bull ({len(bull_case)}) "
            f"and bear ({len(bear_case)}) cases; {verdict} ({conviction:.1f}/100) "
            f"{sizing_map[verdict]}."
        )
    else:
        lead = (
            f"Aligned {', '.join(aligned_names)} signals back a {stance} view on {ticker}"
            if aligned_names
            else f"Balanced/conflicted signals keep {ticker} at a {stance} posture"
        )
        tensions: List[str] = []
        if conflict_names:
            tensions.append(f"offset by {', '.join(conflict_names)}")
        if penalties:
            tensions.append(f"penalized for {', '.join(penalties[:3])}")
        tension_txt = (", " + " and ".join(tensions)) if tensions else ""
        rationale = (
            f"{lead}{tension_txt}. "
            f"Arbiter rates {verdict} ({conviction:.1f}/100), which {sizing_map[verdict]}."
        )

    return conviction, verdict, stance, rationale


def run_ticker_debate(
    summary: dict | BaseModel,
    posts: list,
    news: list,
    smc: dict | BaseModel | None = None,
    entropy: dict | BaseModel | None = None,
    contagion: dict | BaseModel | None = None,
    macro_risk: dict | BaseModel | None = None,
    global_regime: str = "MIXED",
) -> TickerDebate:
    """Run adversarial Bull vs. Bear debate and Risk Arbiter scoring for one ticker."""
    sum_d = _as_dict(summary)
    ticker = str(sum_d.get("ticker") or "UNKNOWN")
    pred_d = _as_dict(sum_d.get("prediction"))
    smc_d = _as_dict(smc) if smc is not None else _as_dict(sum_d.get("smc"))
    entropy_d = _as_dict(entropy)
    contagion_d = _as_dict(contagion)
    macro_d = _as_dict(macro_risk)

    strongest_pos, strongest_neg = _rank_top_evidence(posts, news)

    bull_case = _build_bull_case(
        ticker=ticker,
        summary=sum_d,
        pred=pred_d,
        smc=smc_d,
        contagion=contagion_d,
        macro_risk=macro_d,
        strongest_pos=strongest_pos,
    )
    bear_case = _build_bear_case(
        ticker=ticker,
        summary=sum_d,
        pred=pred_d,
        smc=smc_d,
        entropy=entropy_d,
        contagion=contagion_d,
        macro_risk=macro_d,
        global_regime=global_regime,
        strongest_neg=strongest_neg,
    )

    conviction, verdict, stance, rationale = _compute_arbiter(
        ticker=ticker,
        summary=sum_d,
        pred=pred_d,
        smc=smc_d,
        entropy=entropy_d,
        contagion=contagion_d,
        macro_risk=macro_d,
        global_regime=global_regime,
        bull_case=bull_case,
        bear_case=bear_case,
    )

    return TickerDebate(
        ticker=ticker,
        bull_case=bull_case,
        bear_case=bear_case,
        arbiter_verdict=verdict,
        conviction_score=conviction,
        preferred_stance=stance,
        rationale=rationale,
        mode="deterministic-arbiter-v1",
    )

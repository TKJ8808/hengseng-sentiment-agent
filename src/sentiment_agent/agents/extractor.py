"""
Multilingual structured sentiment, position, catalyst, and price-level extractor.

Supports:
1. Optional LLM structured JSON extraction (Gemini REST or OpenAI-compatible API).
2. Deterministic multilingual finance lexicon extractor (EN + HK Traditional Chinese /
   Cantonese + Korean retail slang) with zero external dependency and fast batch execution.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.request
from typing import Dict, List, Optional, Tuple

from sentiment_agent.models import DirectionLabel, NewsItem, PositionLabel, PostExtraction, SocialPost

logger = logging.getLogger(__name__)

# Weighted multilingual keywords: (term, weight)
_BULL_TERMS: List[Tuple[str, float]] = [
    # English
    ("bullish", 1.0), ("breakout", 1.0), ("beat consensus", 1.1), ("raises guidance", 1.2),
    ("lift price target", 1.1), ("buyback", 0.75), ("repurchases", 0.85), ("strong", 0.55),
    ("positive", 0.65), ("resilient", 0.6), ("expansion", 0.65), ("momentum", 0.55),
    ("accumulating", 0.8), ("accumulation", 0.8), ("inflow", 0.75), ("undervalued", 0.85),
    ("upside", 0.75), ("support", 0.3), ("buy", 0.55), ("soars", 0.9), ("surges", 0.9),
    ("leaps", 0.8), ("mounts", 0.65), ("upswing", 0.8), ("adds", 0.45), ("tops chart", 0.85),
    ("approval", 0.75), ("open-sources", 0.6), ("launches", 0.55), ("collaboration", 0.6),
    ("partners with", 0.65), ("surpasses", 0.7), ("rising", 0.55), ("propels", 0.7),
    ("dividend hike", 0.95), ("upgrade", 0.85), ("record", 0.6), ("beat", 0.7),
    ("profit expected", 0.75), ("improving", 0.6), ("merger", 0.5), ("complete", 0.4),
    ("minimize", 0.4), ("surpass", 0.65), ("places shares", 0.45), ("rally", 0.75),
    # Traditional Chinese / Cantonese (HKEX)
    ("突破", 0.95), ("利好", 1.0), ("加倉", 0.9), ("坐穩", 0.75), ("南水狂買", 1.1),
    ("成交大增", 0.65), ("平", 0.35), ("長線揸實", 0.9), ("超預期", 1.15), ("勁超", 1.1),
    ("破頂", 1.1), ("回購", 0.75), ("支撐強", 0.7), ("入咗貨", 0.8), ("變現加速", 0.7),
    ("守穩", 0.6), ("看好", 0.85), ("升", 0.45), ("完勝", 0.95), ("採購", 0.65),
    ("穩定性最大化", 0.85), ("最小化", 0.55), ("誠意", 0.55), ("反唔落", 0.75),
    # Korean (KRX)
    ("쌍끌이", 1.1), ("매수", 0.65), ("돌파", 0.95), ("가즈아", 0.9), ("서프라이즈", 1.15),
    ("폭발", 0.75), ("기대감", 0.6), ("강함", 0.6), ("저점 매수", 0.95), ("우상향", 1.0),
    ("수급 미쳤다", 0.95), ("홀딩", 0.35), ("버티면", 0.5), ("지지선", 0.35), ("상승", 0.6),
    ("긍정", 0.65), ("목표가", 0.25), ("매도세 소화", 0.45), ("돌파 시도", 0.6),
    ("출자", 0.75), ("청신호", 0.95), ("호황", 0.85), ("초호황", 1.05), ("쓸어담", 0.95),
    ("잭팟", 0.95), ("역대 최대", 1.05), ("선점", 0.8), ("해소", 0.75), ("끝났다", 0.6),
    ("확대", 0.55), ("수주", 0.8), ("동맹", 0.55), ("추월", 0.85), ("맞손", 0.65),
    ("베팅", 0.6), ("반등", 0.7), ("사자", 0.55), ("증설", 0.6), ("승인", 0.75),
    ("순매수", 0.8), ("마침표", 0.45), ("사냥", 0.5), ("기대", 0.4), ("공략", 0.45),
    ("앞으로", 0.35), ("높일 것", 0.55), ("늘어난다", 0.55), ("신고가", 0.95),
]

_BEAR_TERMS: List[Tuple[str, float]] = [
    # English
    ("bearish", -1.0), ("caution", -0.65), ("margin pressure", -0.9), ("compression", -0.85),
    ("weak", -0.7), ("headwinds", -0.75), ("tariff", -0.65), ("outflows", -0.85),
    ("outflow", -0.85), ("trim", -0.7), ("downside", -0.85), ("risk", -0.45), ("sell", -0.65),
    ("overvalued", -0.85), ("competition", -0.35), ("uncertainty", -0.5), ("drop", -0.65),
    ("breakdown", -1.0), ("falls", -0.7), ("dives", -0.9), ("crashes", -1.0), ("slump", -0.85),
    ("cuts forecast", -1.0), ("trade war", -0.95), ("export curbs", -0.9), ("retaliation", -0.85),
    ("ceases operations", -1.0), ("winding-up", -1.0), ("resigns", -0.85), ("probe", -0.7),
    ("layoffs", -0.85), ("profit down", -1.0), ("outsells", -0.75), ("near 1yr low", -0.85),
    ("nears 1yr low", -0.85), ("downgrade", -0.9), ("low again", -0.8), ("miss", -0.7),
    ("cyber threats", -0.45), ("disruption", -0.6), ("boost competitiveness against", -0.7),
    # Traditional Chinese / Cantonese (HKEX)
    ("派貨", -1.0), ("跌穿", -1.0), ("止蝕", -0.85), ("嫌貴", -0.6), ("減持", -0.85),
    ("回調", -0.75), ("衝高回落", -0.75), ("被套", -0.9), ("好難穿", -0.65), ("避開", -0.85),
    ("睇淡", -0.95), ("跌", -0.45), ("壓力", -0.5), ("利空", -1.0), ("縮皮", -0.85),
    ("新限制", -0.7), ("惡意代碼", -0.95), ("攻擊", -0.7), ("納粹", -0.9), ("暴跌", -1.0),
    # Korean (KRX)
    ("음봉", -0.8), ("손절", -0.95), ("위험", -0.7), ("물타기", -0.55), ("계속 파네요", -0.9),
    ("하락", -0.85), ("저항 강함", -0.65), ("우려", -0.7), ("악재", -0.95), ("비중 축소", -0.85),
    ("관망", -0.15), ("매도 우위", -0.8), ("매도 폭탄", -0.9), ("하단", -0.25), ("부진", -0.8),
    ("신기루", -0.95), ("꺾이면", -0.8), ("실종", -0.7), ("불발", -0.8), ("발목", -0.75),
    ("못 미친", -0.75), ("밀렸다", -0.7), ("급락", -0.95), ("반 토막", -1.0), ("하향", -0.85),
    ("둔화", -0.75), ("공급과잉", -0.85), ("주의보", -0.75), ("회피매물", -0.85), ("위협", -0.75),
    ("고민", -0.45), ("징계", -0.8), ("비판", -0.6), ("논란", -0.65), ("종속 우려", -0.8),
    ("시끌", -0.6), ("손실", -0.8), ("폭락", -1.0), ("위축", -0.7), ("힘 빠진", -0.75),
    ("매도세", -0.6), ("외국인 매도", -0.85), ("눈치 보기", -0.3), ("횡보", -0.15),
    ("어려", -0.35), ("뇌관", -0.6), ("불안", -0.65),
]

_POSITION_PATTERNS: List[Tuple[PositionLabel, List[str]]] = [
    (
        "LONG",
        [
            r"\blong\b", r"\baccumulat(?:ing|e)\b", r"加倉", r"入咗貨", r"長線揸實", r"坐穩",
            r"추가\s*매수", r"저점\s*매수", r"매수\s*완료", r"비중\s*확대", r"(?<![가-힣])롱(?![가-힣])",
            r"진입", r"담았습니다",
        ],
    ),
    (
        "SHORT",
        [
            r"\bshort\b(?!-?\s*term)", r"\btrimming\b", r"減持", r"止蝕",
            r"(?<![가-힣])숏(?![가-힣])", r"손절", r"비중\s*축소",
            r"매도(?!(?:세|물량|압력))", r"전량\s*매도",
        ],
    ),
    ("HOLD", [r"\bholding\b", r"\bhold\b", r"繼續\s*hold", r"홀딩", r"보유\s*중", r"들고\s*계신"]),
    ("FLAT", [r"no\s+position", r"\bsideways\b", r"觀望", r"避開", r"대기중", r"횡보", r"관망"]),
]

_COMPILED_POSITIONS: List[Tuple[PositionLabel, List[re.Pattern[str]]]] = [
    (label, [re.compile(p, re.IGNORECASE) for p in pats]) for label, pats in _POSITION_PATTERNS
]

_CATALYST_MAP: Dict[str, List[str]] = {
    "earnings_guidance": ["earnings", "guidance", "q4", "q1", "業績", "指引", "실적", "서프라이즈"],
    "buyback_dividend": ["buyback", "dividend", "cash flow", "回購", "派息", "배당", "자사주"],
    "ai_semis": ["ai", "hbm", "chip", "cloud", "變現", "모멘텀", "반도체", "하이퍼클로바"],
    "macro_tariffs": ["macro", "tariff", "fx", "환율", "관세", "금리", "policy"],
    "flows_technicals": ["inflow", "outflow", "breakout", "support", "resistance", "南水", "突破", "阻力", "쌍끌이", "수급", "외국인"],
    "margin_competition": ["margin", "competition", "壓", "競爭", "마진", "경쟁"],
}

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d{1,2})?)(?![A-Za-z0-9_])")


def _extract_prices_in_range(text: str, ref_price: float, local_code: str) -> List[float]:
    """
    Extract realistic mentioned price/S-R levels from text.
    Filters out ticker codes (e.g., 00700, 005930), years, and percentages by
    constraining candidates to [0.65 * ref_price, 1.45 * ref_price].
    """
    if ref_price <= 0:
        return []
    lo, hi = ref_price * 0.65, ref_price * 1.45
    code_digits = local_code.lstrip("0") or local_code
    found: List[float] = []
    for m in _NUMBER_RE.finditer(text):
        raw = m.group(1)
        # Skip trailing '%' values
        end_idx = m.end()
        if end_idx < len(text) and text[end_idx] == "%":
            continue
        clean_num = raw.replace(",", "")
        if clean_num.lstrip("0") == code_digits:
            continue
        try:
            val = float(clean_num)
        except ValueError:
            continue
        if lo <= val <= hi:
            # Skip exact 4-digit current calendar year unless price is actually near 2026
            if clean_num in ("2024", "2025", "2026", "2027") and not (1800 <= ref_price <= 2300):
                continue
            found.append(round(val, 2))
    # Deduplicate preserving order
    dedup: List[float] = []
    for v in found:
        if all(abs(v - x) > max(0.01, ref_price * 0.002) for x in dedup):
            dedup.append(v)
    return dedup[:6]


def _lexicon_score(text: str) -> Tuple[float, float]:
    """Return (sentiment_score in [-1, 1], confidence in [0, 1])."""
    low = text.lower()
    raw_sum = 0.0
    hits = 0
    for term, weight in _BULL_TERMS:
        if term in low:
            raw_sum += weight
            hits += 1
    for term, weight in _BEAR_TERMS:
        if term in low:
            raw_sum += weight
            hits += 1
    if hits == 0:
        return 0.0, 0.30
    # Smooth tanh saturation so repeated terms don't explode
    import math

    score = math.tanh(raw_sum * 0.75)
    conf = min(0.95, 0.42 + 0.14 * hits)
    return round(score, 4), round(conf, 3)


def _extract_position(text: str) -> PositionLabel:
    for label, patterns in _COMPILED_POSITIONS:
        if any(pat.search(text) for pat in patterns):
            return label
    return "UNKNOWN"


def _extract_catalysts(text: str) -> List[str]:
    low = text.lower()
    tags: List[str] = []
    for tag, terms in _CATALYST_MAP.items():
        if any(t in low for t in terms):
            tags.append(tag)
    return tags


def _score_to_direction(score: float, deadzone: float = 0.12) -> DirectionLabel:
    if score >= deadzone:
        return "BULLISH"
    if score <= -deadzone:
        return "BEARISH"
    return "NEUTRAL"


class SentimentExtractor:
    """Extracts structured sentiment, direction, position, catalysts, and price targets."""

    def __init__(
        self,
        gemini_api_key: str = "",
        gemini_model: str = "gemini-2.5-flash",
        openai_api_key: str = "",
        openai_model: str = "gpt-4o-mini",
        openai_base_url: str = "https://api.openai.com/v1",
        use_llm: bool = False,
    ):
        self.gemini_api_key = gemini_api_key
        self.gemini_model = gemini_model
        self.openai_api_key = openai_api_key
        self.openai_model = openai_model
        self.openai_base_url = openai_base_url.rstrip("/")
        self.use_llm = use_llm and bool(gemini_api_key or openai_api_key)

    def extract_social_batch(
        self,
        posts: List[SocialPost],
        ref_price: float,
        local_code: str,
    ) -> List[PostExtraction]:
        if self.use_llm and posts:
            try:
                return self._extract_with_llm(posts, ref_price, local_code)
            except Exception as exc:
                logger.warning("LLM extraction failed (%s); falling back to multilingual lexicon.", exc)
        return [self.extract_post_lexicon(p, ref_price, local_code) for p in posts]

    def extract_post_lexicon(
        self,
        post: SocialPost,
        ref_price: float,
        local_code: str,
    ) -> PostExtraction:
        score, conf = _lexicon_score(post.text)
        direction = _score_to_direction(score)
        position = _extract_position(post.text)
        prices = _extract_prices_in_range(post.text, ref_price, local_code)
        catalysts = _extract_catalysts(post.text)
        return PostExtraction(
            item_id=post.post_id,
            item_type="social",
            source=post.source,
            timestamp_utc=post.timestamp_utc,
            sentiment_score=score,
            direction=direction,
            position=position,
            confidence=conf,
            mentioned_prices=prices,
            catalysts=catalysts,
            extractor="lexicon-multilingual-v1",
        )

    def extract_news_batch(
        self,
        news_items: List[NewsItem],
        ref_price: float,
        local_code: str,
    ) -> List[PostExtraction]:
        out: List[PostExtraction] = []
        for item in news_items:
            combined = f"{item.title}. {item.snippet}"
            score, conf = _lexicon_score(combined)
            out.append(
                PostExtraction(
                    item_id=item.news_id,
                    item_type="news",
                    source=item.provider,
                    timestamp_utc=item.timestamp_utc,
                    sentiment_score=score,
                    direction=_score_to_direction(score, deadzone=0.10),
                    position="UNKNOWN",
                    confidence=round(min(0.95, conf + 0.10), 3),
                    mentioned_prices=_extract_prices_in_range(combined, ref_price, local_code),
                    catalysts=_extract_catalysts(combined),
                    extractor="lexicon-news-v1",
                )
            )
        return out

    def _extract_with_llm(
        self,
        posts: List[SocialPost],
        ref_price: float,
        local_code: str,
    ) -> List[PostExtraction]:
        """Batch posts in chunks of 20 to an LLM for structured Cantonese/Korean/EN extraction."""
        results: List[PostExtraction] = []
        chunk_size = 20
        for i in range(0, len(posts), chunk_size):
            chunk = posts[i : i + chunk_size]
            payload_lines = [f"[{idx}] {p.text}" for idx, p in enumerate(chunk)]
            prompt = (
                f"You are a quantitative equity sentiment analyst. Reference price: {ref_price}. "
                "For each retail investor post (English, Cantonese/Traditional Chinese, or Korean), "
                "return ONLY a JSON array of objects with keys: "
                "idx (int), sentiment_score (float -1 to 1), direction (BULLISH|BEARISH|NEUTRAL), "
                "position (LONG|SHORT|HOLD|FLAT|UNKNOWN), confidence (0 to 1), "
                "mentioned_prices (list of floats), catalysts (list of short strings).\n\n"
                + "\n".join(payload_lines)
            )
            raw_json = self._call_llm(prompt)
            parsed = json.loads(raw_json)
            by_idx = {int(row["idx"]): row for row in parsed if "idx" in row}
            for idx, p in enumerate(chunk):
                row = by_idx.get(idx)
                if not row:
                    results.append(self.extract_post_lexicon(p, ref_price, local_code))
                    continue
                score = max(-1.0, min(1.0, float(row.get("sentiment_score", 0.0))))
                pos = str(row.get("position", "UNKNOWN")).upper()
                if pos not in ("LONG", "SHORT", "HOLD", "FLAT", "UNKNOWN"):
                    pos = "UNKNOWN"
                direction = _score_to_direction(score)
                prices = [
                    round(float(x), 2)
                    for x in (row.get("mentioned_prices") or [])
                    if isinstance(x, (int, float)) and ref_price * 0.6 <= float(x) <= ref_price * 1.5
                ]
                results.append(
                    PostExtraction(
                        item_id=p.post_id,
                        item_type="social",
                        source=p.source,
                        timestamp_utc=p.timestamp_utc,
                        sentiment_score=round(score, 4),
                        direction=direction,
                        position=pos,  # type: ignore[arg-type]
                        confidence=max(0.0, min(1.0, float(row.get("confidence", 0.7)))),
                        mentioned_prices=prices[:6],
                        catalysts=[str(c) for c in (row.get("catalysts") or [])][:4],
                        extractor=f"llm-{self.gemini_model if self.gemini_api_key else self.openai_model}",
                    )
                )
        return results

    def _call_llm(self, prompt: str) -> str:
        if self.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.gemini_model}"
                f":generateContent?key={self.gemini_api_key}"
            )
            body = json.dumps(
                {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
                }
            ).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"]

        url = f"{self.openai_base_url}/chat/completions"
        body = json.dumps(
            {
                "model": self.openai_model,
                "temperature": 0.1,
                "messages": [{"role": "user", "content": prompt}],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.openai_api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"].strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.DOTALL)
        return text

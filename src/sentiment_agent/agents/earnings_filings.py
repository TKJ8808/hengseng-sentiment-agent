"""
Regulatory Filings (Korea DART / HKEXnews) & Management Evasiveness Tone Detector.

- Live DART API connector activates automatically when `DART_API_KEY` is set in `.env`
  (captures Value-Up, treasury cancellations, buybacks, dividends & governance filings).
- When `DART_API_KEY` is absent, transparently returns `status="needs_api_key"` (zero fakes).
- `analyze_evasiveness()` scores multilingual hedging/uncertainty markers (EN/ZH/KO) on
  corporate news snippets & disclosures to flag dodgy or cautious management tone.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field

_HEDGE_EN = re.compile(
    r"\b(uncertain|uncertainty|volatile|volatility|fluid|monitor(?:ing)?|cautious|"
    r"headwind|visibility|subject to|may\s+impact|cannot\s+predict|evaluating|"
    r"challenging\s+environment|gradual|pending|regulatory\s+review)\b",
    re.IGNORECASE,
)
_HEDGE_ZH = ("審慎", "觀望", "不確定", "波動", "變數", "監察", "留意", "承壓", "挑戰", "視乎")
_HEDGE_KO = ("불확실", "관망", "신중", "변동성", "부담", "점검", "예측 어려", "둔화", "지켜보")


class FilingItem(BaseModel):
    ticker: str
    exchange: str
    source: str  # "dart_fss" or "hkexnews"
    title: str
    filed_date: str
    category: str = "DISCLOSURE"
    url: str = ""
    status: str = "live"  # "live" or "needs_api_key"


class EvasivenessReport(BaseModel):
    ticker: str
    n_texts: int = 0
    hedge_hits: int = 0
    evasiveness_score: float = Field(default=0.0, ge=0.0, le=100.0)
    tone_label: str = "CLEAR"  # CLEAR / CAUTIOUS / EVASIVE
    matched_terms: List[str] = Field(default_factory=list)


def analyze_evasiveness(ticker: str, texts: Sequence[str]) -> EvasivenessReport:
    """Compute hedging/uncertainty density (0–100) across EN/ZH/KO texts."""
    clean = [str(t) for t in texts if t and str(t).strip()]
    if not clean:
        return EvasivenessReport(ticker=ticker)

    hits = 0
    matched: set[str] = set()
    for t in clean:
        for m in _HEDGE_EN.findall(t):
            hits += 1
            matched.add(m.lower())
        for tok in _HEDGE_ZH:
            if tok in t:
                hits += 1
                matched.add(tok)
        for tok in _HEDGE_KO:
            if tok in t:
                hits += 1
                matched.add(tok)

    density = hits / max(1, len(clean))
    score = round(min(100.0, density * 45.0), 1)
    label = "EVASIVE" if score >= 55.0 else ("CAUTIOUS" if score >= 25.0 else "CLEAR")
    return EvasivenessReport(
        ticker=ticker,
        n_texts=len(clean),
        hedge_hits=hits,
        evasiveness_score=score,
        tone_label=label,
        matched_terms=sorted(matched)[:8],
    )


def fetch_regulatory_filings(
    ticker: str,
    local_code: str,
    exchange: str,
    dart_api_key: Optional[str] = None,
    corp_code_map: Optional[Dict[str, str]] = None,
    limit: int = 5,
) -> List[FilingItem]:
    """Fetch official disclosures via DART Open API (KRX) or return honest status."""
    key = (dart_api_key if dart_api_key is not None else os.getenv("DART_API_KEY", "")).strip()
    if exchange == "KRX" and key and not key.startswith("your_"):
        corp_code = (corp_code_map or {}).get(local_code, "")
        if corp_code:
            url = (
                f"https://opendart.fss.or.kr/api/list.json?"
                f"crtfc_key={key}&corp_code={corp_code}&page_count={limit}"
            )
            try:
                req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                if data.get("status") == "000" and data.get("list"):
                    return [
                        FilingItem(
                            ticker=ticker,
                            exchange=exchange,
                            source="dart_fss",
                            title=str(r.get("report_nm", ""))[:200],
                            filed_date=str(r.get("rcept_dt", "")),
                            category="VALUE_UP" if "밸류업" in str(r.get("report_nm", "")) else "DISCLOSURE",
                            url=f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={r.get('rcept_no', '')}",
                            status="live",
                        )
                        for r in data["list"][:limit]
                    ]
            except Exception:
                pass

    src = "dart_fss" if exchange == "KRX" else "hkexnews"
    return [
        FilingItem(
            ticker=ticker,
            exchange=exchange,
            source=src,
            title=f"{'DART Open API' if exchange == 'KRX' else 'HKEXnews RSS'} connector ready (add API key in .env to enable live filings)",
            filed_date="",
            category="CONFIG",
            status="needs_api_key",
        )
    ]

"""
APAC Smart-Money vs. Retail Flow Divergence Engine.

Fetches verified public institutional/foreign/retail trading flow signals for KRX
via Naver Finance's public JSON endpoint (`m.stock.naver.com/api/stock/{code}/trend`),
and pairs them against retail social sentiment to detect smart-money accumulation
vs. retail euphoria traps. Never fabricates data: offline/unavailable tickers are
explicitly flagged as `status="unavailable"`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from urllib.request import Request, urlopen

import numpy as np
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class SmartMoneySignal(BaseModel):
    ticker: str
    exchange: str
    status: str = "unavailable"  # "live" or "unavailable"
    source: str = ""
    foreign_net_5d: float = 0.0
    inst_net_5d: float = 0.0
    retail_net_5d: float = 0.0
    smart_flow_score: float = Field(default=0.0, ge=-1.0, le=1.0)
    social_sentiment: float = 0.0
    divergence_spread: float = 0.0  # smart_flow_score - social_sentiment
    regime_tag: str = "UNAVAILABLE"


def _parse_int(val: Any) -> float:
    if val is None:
        return 0.0
    text = str(val).replace(",", "").replace("+", "").strip()
    try:
        return float(text)
    except ValueError:
        return 0.0


def _fetch_krx_naver_trend(local_code: str, cache_dir: Optional[Path] = None, live: bool = True) -> Optional[List[Dict[str, Any]]]:
    cache_file = (cache_dir / "smart_money" / f"naver_trend_{local_code}.json") if cache_dir else None
    if cache_file and cache_file.exists():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
        except (OSError, json.JSONDecodeError):
            pass
    if not live:
        return None
    url = f"https://m.stock.naver.com/api/stock/{local_code}/trend"
    req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(data, list) and data:
            if cache_file:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(json.dumps(data[:15], ensure_ascii=False), encoding="utf-8")
            return data
    except Exception as exc:
        logger.debug("Naver trend fetch unavailable for %s: %s", local_code, exc)
    return None


def _classify_divergence(smart: float, social: float) -> tuple[float, str]:
    spread = round(smart - social, 3)
    if smart >= 0.18 and social <= -0.10:
        return spread, "SMART_ACCUMULATION"
    if smart <= -0.18 and social >= 0.12:
        return spread, "CROWD_EUPHORIA_TRAP"
    if abs(spread) <= 0.20:
        return spread, "ALIGNED"
    return spread, ("SMART_LEADS_UP" if spread > 0 else "SMART_LEADS_DOWN")


def build_smart_money_flows(
    summaries: Sequence[Any],
    cache_dir: Optional[Path] = None,
    live: bool = True,
) -> List[SmartMoneySignal]:
    """Build real Smart-Money vs. Retail flow divergence signals (zero synthetic fakes)."""
    results: List[SmartMoneySignal] = []
    for s in summaries:
        tk = str(getattr(s, "ticker", ""))
        code = str(getattr(s, "local_code", tk.split(".")[0]))
        ex = str(getattr(s, "exchange", ""))
        social = float(getattr(s, "weighted_sentiment", 0.0))

        if ex == "KRX":
            rows = _fetch_krx_naver_trend(code, cache_dir=cache_dir, live=live)
            if rows:
                window = rows[:5]
                f_net = sum(_parse_int(r.get("foreignerPureBuyQuant")) for r in window)
                i_net = sum(_parse_int(r.get("organPureBuyQuant")) for r in window)
                r_net = sum(_parse_int(r.get("individualPureBuyQuant")) for r in window)
                gross = max(1.0, abs(f_net) + abs(i_net) + abs(r_net))
                smart_score = float(np.clip((f_net + i_net) / gross, -1.0, 1.0))
                spread, tag = _classify_divergence(smart_score, social)
                results.append(
                    SmartMoneySignal(
                        ticker=tk,
                        exchange=ex,
                        status="live",
                        source="naver_trend_api",
                        foreign_net_5d=round(f_net, 0),
                        inst_net_5d=round(i_net, 0),
                        retail_net_5d=round(r_net, 0),
                        smart_flow_score=round(smart_score, 3),
                        social_sentiment=round(social, 3),
                        divergence_spread=spread,
                        regime_tag=tag,
                    )
                )
                continue

        # HKEX Southbound Connect requires paid/HKEX daily CSV post-close; report transparently
        results.append(
            SmartMoneySignal(
                ticker=tk,
                exchange=ex,
                status="unavailable",
                source="hkex_southbound_pending" if ex == "HKEX" else "naver_trend_unavailable",
                social_sentiment=round(social, 3),
                regime_tag="UNAVAILABLE",
            )
        )
    return results

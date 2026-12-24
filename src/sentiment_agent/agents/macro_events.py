"""
Global Macro, Geopolitics, Cross-Asset Safe-Haven & Corporate Event Shock Engine.

Combines:
1. Live cross-asset quotes via Yahoo Finance (Gold, DXY, US 10Y, VIX, Oil, USD/JPY, USD/KRW, HSI, KOSPI)
   to classify global Risk-On / Risk-Off regime.
2. Multilingual event-shock detector (EN + ZH + KO) classifying high-impact corporate & macro events
   (Board/CEO/Insider, Product Launch, Layoffs/Restructuring, War/Geopolitics, Tariffs/Sanctions,
   Central Banks [Fed/BoJ/BoK/PBoC], Regulatory/Legal, Earnings, Buybacks) with directional inference
   and severity scoring (1-5).
3. Live Tavily global macro & central-bank news feed (cached locally).
4. Per-ticker geographic revenue exposure vulnerability scoring.
"""

from __future__ import annotations

import hashlib
import json
import logging
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from sentiment_agent.config import UniverseConfig
from sentiment_agent.models import (
    CrossAssetQuote,
    DirectionLabel,
    EventSignal,
    MacroContext,
    NewsItem,
    SocialPost,
    TickerMacroRisk,
)
from sentiment_agent.utils.time_align import to_utc

logger = logging.getLogger(__name__)

# (symbol, display_name, group, equity_polarity: +1 means rising asset helps equities, -1 means rising hurts/risk-off)
CROSS_ASSET_WATCH: List[Tuple[str, str, str, float, str]] = [
    ("GC=F", "Gold Futures", "safe_haven", -1.0, "Safe-haven bid signals risk-off caution"),
    ("DX-Y.NYB", "US Dollar (DXY)", "rates_fx", -1.0, "Stronger USD tightens Asian equity liquidity"),
    ("^TNX", "US 10Y Yield", "rates_fx", -0.8, "Higher yields pressure long-duration tech valuations"),
    ("^VIX", "VIX Volatility", "safe_haven", -1.0, "Rising fear gauge drives global de-risking"),
    ("CL=F", "Crude Oil (WTI)", "commodity", -0.4, "Energy spikes raise inflation & margin pressure"),
    ("JPY=X", "USD / JPY (BoJ)", "rates_fx", 0.35, "Sharp yen surge unwinds carry trades (watch BoJ)"),
    ("KRW=X", "USD / KRW", "rates_fx", -0.75, "Weaker KRW reflects foreign outflow from KOSPI"),
    ("^HSI", "Hang Seng Index", "equity_index", 1.0, "Hong Kong broad equity momentum"),
    ("^KS11", "KOSPI Index", "equity_index", 1.0, "South Korea broad equity momentum"),
]

# Event categories: (category, base_severity, default_polarity, trigger_keywords)
_EVENT_RULES: List[Tuple[str, int, float, List[str]]] = [
    (
        "BOARD_INSIDER_CEO",
        5,
        -0.55,
        [
            "ceo resign", "chief executive", "steps down", "ousted", "board member", "chairman",
            "insider sell", "insider buy", "stake sale", "major shareholder", "naspers", "prosus",
            "founder", "leadership shakeup", "executive exit",
            "辭職", "離職", "主席", "董事", "減持", "股東減持", "高管",
            "사임", "대표이사", "회장", "이사회", "임원", "지분 매각", "경영진",
        ],
    ),
    (
        "WAR_GEOPOLITICS",
        5,
        -0.75,
        [
            "war", "military", "missile", "invasion", "conflict", "airstrike", "ceasefire",
            "middle east", "taiwan strait", "geopolitic", "escalat", "defense", "nuclear",
            "戰爭", "衝突", "軍事", "地緣政治", "台海", "中東",
            "전쟁", "분쟁", "미사일", "군사", "지정학", "긴장", "휴전",
        ],
    ),
    (
        "TARIFF_SANCTIONS",
        4,
        -0.65,
        [
            "tariff", "sanction", "export control", "export ban", "chip ban", "entity list",
            "trade war", "blacklist", "duty", "import tax", "trump tariff",
            "關稅", "制裁", "出口管制", "貿易戰", "禁令",
            "관세", "제재", "수출규제", "무역전쟁", "금수", "트럼프",
        ],
    ),
    (
        "CENTRAL_BANK_MACRO",
        4,
        0.0,
        [
            "federal reserve", "fomc", "powell", "rate cut", "rate hike", "interest rate",
            "bank of japan", "boj", "yen carry", "bank of korea", "bok", "pboc", "stimulus",
            "central bank", "monetary policy", "g7", "g20", "inflation", "cpi", "gdp",
            "美聯儲", "減息", "加息", "降息", "央行", "刺激", "日本銀行", "人行",
            "연준", "금리", "금통위", "한국은행", "일본은행", "기준금리", "인하", "인상", "부양책",
        ],
    ),
    (
        "LAYOFFS_RESTRUCTURE",
        4,
        -0.45,
        [
            "layoff", "lay off", "job cut", "headcount", "workforce reduction", "restructur",
            "downsiz", "shut down", "wind down", "cost cutting", "spin-off", "spinoff",
            "裁員", "重組", "停運", "關閉", "縮減",
            "구조조정", "감원", "희망퇴직", "정리해고", "사업철수",
        ],
    ),
    (
        "PRODUCT_LAUNCH",
        4,
        0.60,
        [
            "launch", "unveil", "new product", "flagship", "breakthrough", "hbm4", "hbm3e",
            "su7", "ai agent", "workbuddy", "new chip", "mass production", "next-gen", "release",
            "發布", "發佈", "推出", "新品", "量產", "突破",
            "출시", "공개", "양산", "신제품", "돌파", "신작",
        ],
    ),
    (
        "REGULATORY_LEGAL",
        4,
        -0.60,
        [
            "lawsuit", "antitrust", "investigation", "probe", "regulator", "fine", "penalty",
            "sec ", "subpoena", "compliance", "crackdown", "ban ",
            "訴訟", "反壟斷", "調查", "罰款", "監管", "整改",
            "소송", "과징금", "조사", "규제", "공정위", "압수수색", "괴롭힘",
        ],
    ),
    (
        "EARNINGS_GUIDANCE",
        4,
        0.0,
        [
            "earnings", "guidance", "profit warning", "beat consensus", "miss estimates",
            "quarterly results", "revenue growth", "margin", "outlook", "q1", "q2", "q3", "q4",
            "業績", "盈警", "盈喜", "指引", "超預期", "營收",
            "실적", "어닝", "컨센서스", "영업이익", "매출", "전망", "가이던스",
        ],
    ),
    (
        "BUYBACK_DIVIDEND",
        3,
        0.55,
        [
            "buyback", "repurchase", "dividend", "special dividend", "capital return", "stake increase",
            "回購", "派息", "分紅", "增持",
            "자사주", "배당", "소각", "주주환원", "매입",
        ],
    ),
]

_POS_MODS = [
    "cut", "stimulus", "beat", "surge", "record", "raise", "lift", "approval", "ceasefire",
    "de-escalat", "insider buy", "repurchase", "launch", "breakthrough", "growth", "profit",
    "강세", "인하", "부양", "호조", "서프라이즈", "돌파", "확대", "증가",
    "刺激", "降息", "減息", "超預期", "利好", "盈喜", "回購", "增持",
]
_NEG_MODS = [
    "hike", "resign", "warning", "miss", "ban", "probe", "fine", "layoff", "war", "tariff",
    "escalat", "cut guidance", "drop", "plunge", "sell-off", "outflow", "crisis", "deficit",
    "인상", "사임", "우려", "악재", "하락", "제재", "관세", "감원", "매도",
    "加息", "辭職", "盈警", "利空", "下跌", "裁員", "制裁", "減持", "暴跌",
]


def classify_event_text(
    text: str,
    ticker: str,
    source: str,
    timestamp_utc: datetime,
    url: str = "",
) -> List[EventSignal]:
    """Detect high-impact corporate/macro events and infer directional impact + severity (1-5)."""
    low = (text or "").lower()
    if len(low) < 10:
        return []

    pos_hits = sum(1 for kw in _POS_MODS if kw in low)
    neg_hits = sum(1 for kw in _NEG_MODS if kw in low)
    mod_net = (pos_hits - neg_hits)

    found: List[EventSignal] = []
    for cat, base_sev, default_pol, triggers in _EVENT_RULES:
        matched = [t for t in triggers if t in low]
        if not matched:
            continue

        # Signed inference combining category prior + explicit directional words
        if mod_net != 0:
            raw = default_pol * 0.45 + max(-0.85, min(0.85, mod_net * 0.35))
        else:
            raw = default_pol
        impact = round(max(-1.0, min(1.0, raw)), 3)
        direction: DirectionLabel = "BULLISH" if impact >= 0.12 else ("BEARISH" if impact <= -0.12 else "NEUTRAL")
        sev = min(5, base_sev + (1 if len(matched) >= 2 and base_sev < 5 else 0))

        eid = hashlib.sha1(f"{cat}|{ticker}|{text[:60]}".encode("utf-8")).hexdigest()[:12]
        found.append(
            EventSignal(
                event_id=eid,
                category=cat,
                ticker=ticker,
                source=source,
                timestamp_utc=timestamp_utc,
                title=text.strip()[:200],
                direction=direction,
                impact_score=impact,
                severity=sev,
                url=url,
            )
        )
        # Keep top 2 distinct categories per headline to avoid noise stacking
        if len(found) >= 2:
            break
    return found


def _fetch_cross_asset_quote(
    symbol: str,
    name: str,
    group: str,
    polarity: float,
    note: str,
    cache_dir: Path,
    live: bool,
) -> CrossAssetQuote | None:
    cdir = cache_dir / "macro"
    cdir.mkdir(parents=True, exist_ok=True)
    safe = symbol.replace("^", "IDX_").replace("=", "_").replace("-", "_")
    cfile = cdir / f"{safe}_{datetime.now(timezone.utc).date()}.json"

    closes: List[float] = []
    if cfile.exists():
        closes = json.loads(cfile.read_text(encoding="utf-8"))
    elif live:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?range=1mo&interval=1d"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            res = (data.get("chart") or {}).get("result") or []
            if res:
                raw_c = ((res[0].get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
                closes = [float(x) for x in raw_c if x is not None]
                if closes:
                    cfile.write_text(json.dumps(closes), encoding="utf-8")
        except Exception as exc:
            logger.warning("Cross-asset fetch failed for %s: %s", symbol, exc)

    if len(closes) < 2:
        return None

    last = closes[-1]
    prev1 = closes[-2]
    prev10 = closes[max(0, len(closes) - 11)]
    chg1 = ((last / prev1) - 1.0) * 100.0 if prev1 else 0.0
    chg10 = ((last / prev10) - 1.0) * 100.0 if prev10 else 0.0

    # Directional equity risk contribution clipped to [-1, +1] (3% 10D move ~= full signal)
    eq_imp = max(-1.0, min(1.0, (chg10 / 3.5) * polarity))
    if eq_imp >= 0.18:
        rsig = "RISK-ON"
    elif eq_imp <= -0.18:
        rsig = "RISK-OFF"
    else:
        rsig = "NEUTRAL"

    digits = 3 if symbol in ("^TNX",) else (2 if last < 5000 else 1)
    return CrossAssetQuote(
        symbol=symbol,
        name=name,
        group=group,
        last_price=round(last, digits),
        change_1d_pct=round(chg1, 2),
        change_10d_pct=round(chg10, 2),
        risk_signal=rsig,  # type: ignore[arg-type]
        equity_impact=round(eq_imp, 3),
        sparkline=[round(v, digits) for v in closes[-15:]],
        note=note,
    )


def _fetch_global_macro_news(tavily_key: str, cache_dir: Path, live: bool) -> List[EventSignal]:
    if not live or not tavily_key or tavily_key.startswith("your_"):
        return []
    cfile = cache_dir / "macro" / f"macro_news_{datetime.now(timezone.utc).date()}.json"
    cfile.parent.mkdir(parents=True, exist_ok=True)
    raw_items: List[Dict[str, str]] = []
    if cfile.exists():
        raw_items = json.loads(cfile.read_text(encoding="utf-8"))
    else:
        queries = [
            "Federal Reserve FOMC Bank of Japan BoJ Bank of Korea PBoC interest rates stimulus",
            "geopolitics war tariffs China US semiconductors sanctions trade",
            "gold price US dollar DXY global markets risk off Hang Seng KOSPI",
        ]
        for q in queries:
            body = json.dumps(
                {
                    "api_key": tavily_key,
                    "query": q,
                    "topic": "news",
                    "days": 10,
                    "max_results": 6,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.tavily.com/search",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                for r in payload.get("results") or []:
                    raw_items.append(
                        {
                            "title": str(r.get("title") or "").strip(),
                            "url": str(r.get("url") or ""),
                            "date": str(r.get("published_date") or ""),
                            "content": str(r.get("content") or "")[:200],
                        }
                    )
            except Exception as exc:
                logger.warning("Macro Tavily query failed: %s", exc)
        if raw_items:
            cfile.write_text(json.dumps(raw_items, ensure_ascii=False, indent=2), encoding="utf-8")

    events: List[EventSignal] = []
    seen: set[str] = set()
    now = datetime.now(timezone.utc)
    for it in raw_items:
        ttl = it.get("title", "")
        if not ttl or ttl in seen:
            continue
        seen.add(ttl)
        try:
            ts = to_utc(it["date"]) if it.get("date") else now
        except Exception:
            ts = now
        detected = classify_event_text(f"{ttl} {it.get('content', '')}", "MACRO", "tavily-macro", ts, url=it.get("url", ""))
        if not detected:
            # Keep relevant macro news visible as CENTRAL_BANK_MACRO low-severity context
            detected = [
                EventSignal(
                    event_id=hashlib.sha1(ttl.encode("utf-8")).hexdigest()[:12],
                    category="CENTRAL_BANK_MACRO",
                    ticker="MACRO",
                    source="tavily-macro",
                    timestamp_utc=ts,
                    title=ttl[:200],
                    direction="NEUTRAL",
                    impact_score=0.0,
                    severity=2,
                    url=it.get("url", ""),
                )
            ]
        events.extend(detected[:1])
    return events


def build_macro_context(
    universe: UniverseConfig,
    posts_by_ticker: Dict[str, List[SocialPost]],
    news_by_ticker: Dict[str, List[NewsItem]],
    tavily_api_key: str = "",
    cache_dir: Path = Path("data/cache"),
    live: bool = False,
) -> MacroContext:
    """Assemble global cross-asset risk regime, detected events, and per-ticker geo exposure."""
    cross_assets: List[CrossAssetQuote] = []
    for sym, name, grp, pol, note in CROSS_ASSET_WATCH:
        q = _fetch_cross_asset_quote(sym, name, grp, pol, note, cache_dir, live=live)
        if q is not None:
            cross_assets.append(q)

    if cross_assets:
        avg_imp = sum(c.equity_impact for c in cross_assets) / len(cross_assets)
        global_score = round(max(-100.0, min(100.0, avg_imp * 100.0)), 1)
    else:
        global_score = 0.0

    if global_score >= 15.0:
        regime = "RISK-ON"
        summary = "Equities have supportive global tailwinds (contained safe-haven bids and firm regional indices)."
    elif global_score <= -15.0:
        regime = "RISK-OFF"
        summary = "Defensive flows into Gold / USD / VIX are creating headwinds for Asian growth & export stocks."
    else:
        regime = "MIXED"
        summary = "Cross-asset signals are balanced — company catalysts and local flows are driving stock dispersion."

    # Detect events across global macro news + all ticker social/news items
    all_events: List[EventSignal] = _fetch_global_macro_news(tavily_api_key, cache_dir, live=live)
    seen_titles: set[str] = {e.title[:60] for e in all_events}

    ticker_event_map: Dict[str, List[EventSignal]] = {}
    for _, _, asset in universe.all_assets():
        t_evs: List[EventSignal] = []
        for n in news_by_ticker.get(asset.ticker, []):
            for ev in classify_event_text(f"{n.title} {n.snippet}", asset.ticker, n.provider, n.timestamp_utc, url=n.url):
                if ev.title[:60] not in seen_titles:
                    seen_titles.add(ev.title[:60])
                    t_evs.append(ev)
                    all_events.append(ev)
        for p in posts_by_ticker.get(asset.ticker, []):
            for ev in classify_event_text(p.text, asset.ticker, p.source, p.timestamp_utc, url=p.url):
                if ev.title[:60] not in seen_titles:
                    seen_titles.add(ev.title[:60])
                    t_evs.append(ev)
                    all_events.append(ev)
        ticker_event_map[asset.ticker] = t_evs

    # Sort events by severity desc, then newest first
    all_events.sort(key=lambda e: (e.severity, e.timestamp_utc), reverse=True)

    # Check tariff / geopolitics stress from detected macro events
    geo_stress = sum(
        -ev.impact_score * (ev.severity / 5.0)
        for ev in all_events
        if ev.category in ("WAR_GEOPOLITICS", "TARIFF_SANCTIONS")
    )
    geo_stress = max(0.0, min(1.0, geo_stress * 0.25))

    ticker_risks: List[TickerMacroRisk] = []
    for ex_code, _, asset in universe.all_assets():
        geo = asset.geo_exposure or ({"china_hk": 75.0, "us": 10.0, "korea": 0.0, "row": 15.0} if ex_code == "HKEX" else {"china_hk": 20.0, "us": 25.0, "korea": 35.0, "row": 20.0})
        t_evs = ticker_event_map.get(asset.ticker, [])
        if t_evs:
            w_sum = sum(e.severity for e in t_evs)
            ev_shock = round(sum(e.impact_score * e.severity for e in t_evs) / max(1, w_sum), 3)
        else:
            ev_shock = 0.0

        us_pct = float(geo.get("us", 0.0)) / 100.0
        cn_pct = float(geo.get("china_hk", 0.0)) / 100.0
        # Simple transparent directional fit score combining global regime + event shock + tariff exposure
        tariff_drag = -geo_stress * (0.6 * us_pct + 0.4 * cn_pct) * 40.0
        fit = round(max(-100.0, min(100.0, 0.35 * global_score + 55.0 * ev_shock + tariff_drag)), 1)

        if us_pct >= 0.28:
            tag = "US Tariff / FX Sensitive"
        elif cn_pct >= 0.70:
            tag = "China Stimulus / Policy Sensitive"
        elif geo.get("korea", 0.0) >= 50.0:
            tag = "Domestic Korea / BoK Sensitive"
        else:
            tag = "Globally Diversified"

        ticker_risks.append(
            TickerMacroRisk(
                ticker=asset.ticker,
                asset_name=asset.name,
                exchange=ex_code,
                geo_exposure=geo,
                event_shock_score=ev_shock,
                event_count=len(t_evs),
                macro_fit_score=fit,
                key_risk_tag=tag,
            )
        )

    return MacroContext(
        global_risk_score=global_score,
        regime=regime,  # type: ignore[arg-type]
        regime_summary=summary,
        cross_assets=cross_assets,
        events=all_events[:40],
        ticker_macro_risk=ticker_risks,
        is_live=live,
    )

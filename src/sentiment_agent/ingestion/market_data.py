"""OHLCV market data ingestion via yfinance (preferred) or Yahoo Finance v8 Chart REST API."""

from __future__ import annotations

import json
import logging
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from sentiment_agent.models import PriceBar

logger = logging.getLogger(__name__)


def fetch_price_bars(
    ticker: str,
    exchange: str,
    lookback_days: int = 10,
    interval: str = "1h",
    cache_dir: Path | None = None,
) -> List[PriceBar]:
    """Fetch UTC-normalized OHLCV bars. Pulls extra history for technical warm-up & CV."""
    range_days = max(lookback_days + 20, 30) if interval == "1h" else max(lookback_days + 60, 90)
    yf_range = f"{min(range_days, 60)}d" if interval == "1h" else f"{range_days}d"

    if cache_dir is not None:
        cdir = cache_dir / "prices"
        cdir.mkdir(parents=True, exist_ok=True)
        cfile = cdir / f"{ticker.replace('.', '_')}_{interval}_{datetime.now(timezone.utc).date()}.json"
        if cfile.exists():
            data = json.loads(cfile.read_text(encoding="utf-8"))
            return [PriceBar.model_validate(b) for b in data]
    else:
        cfile = None

    bars: List[PriceBar] = []
    try:
        import yfinance as yf  # type: ignore

        hist = yf.Ticker(ticker).history(period=yf_range, interval=interval, auto_adjust=False)
        for ts, row in hist.iterrows():
            ts_utc = ts.to_pydatetime()
            if ts_utc.tzinfo is None:
                ts_utc = ts_utc.replace(tzinfo=timezone.utc)
            else:
                ts_utc = ts_utc.astimezone(timezone.utc)
            o, h, l, c = float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"])
            if any(v != v for v in (o, h, l, c)):  # NaN check
                continue
            bars.append(
                PriceBar(
                    ticker=ticker,
                    exchange=exchange,
                    timestamp_utc=ts_utc,
                    open=o,
                    high=h,
                    low=l,
                    close=c,
                    volume=float(row.get("Volume", 0.0) or 0.0),
                    interval=interval,
                )
            )
    except Exception:
        bars = _fetch_yahoo_chart_rest(ticker, exchange, yf_range, interval)

    bars.sort(key=lambda b: b.timestamp_utc)
    if cfile is not None and bars:
        cfile.write_text(
            json.dumps([b.model_dump(mode="json") for b in bars], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return bars


def _fetch_yahoo_chart_rest(
    ticker: str,
    exchange: str,
    yf_range: str,
    interval: str,
) -> List[PriceBar]:
    encoded = urllib.parse.quote(ticker)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?range={yf_range}&interval={interval}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; SentimentAgent/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    chart_result = payload.get("chart", {}).get("result") or []
    if not chart_result:
        return []
    res = chart_result[0]
    timestamps = res.get("timestamp") or []
    quote = (res.get("indicators", {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    vols = quote.get("volume") or []

    bars: List[PriceBar] = []
    for i, ts in enumerate(timestamps):
        o = opens[i] if i < len(opens) else None
        h = highs[i] if i < len(highs) else None
        l = lows[i] if i < len(lows) else None
        c = closes[i] if i < len(closes) else None
        v = vols[i] if i < len(vols) else 0
        if None in (o, h, l, c):
            continue
        bars.append(
            PriceBar(
                ticker=ticker,
                exchange=exchange,
                timestamp_utc=datetime.fromtimestamp(int(ts), tz=timezone.utc),
                open=float(o),
                high=float(h),
                low=float(l),
                close=float(c),
                volume=float(v or 0.0),
                interval=interval,
            )
        )
    return bars

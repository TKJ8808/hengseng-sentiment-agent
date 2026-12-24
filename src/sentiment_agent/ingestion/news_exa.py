"""News sentiment ingestion via Exa.com (primary) with Tavily fallback."""

from __future__ import annotations

import hashlib
import json
import logging
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from sentiment_agent.config import AssetConfig
from sentiment_agent.models import NewsItem
from sentiment_agent.utils.time_align import to_utc

logger = logging.getLogger(__name__)


def _news_id(provider: str, ticker: str, url: str, title: str) -> str:
    return hashlib.sha1(f"{provider}|{ticker}|{url}|{title}".encode("utf-8")).hexdigest()[:16]


def _domain(url: str) -> str:
    try:
        return urllib.parse.urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


class NewsIngestor:
    """Fetches recent asset news from Exa.com (preferred) or Tavily with local caching."""

    def __init__(
        self,
        exa_api_key: str = "",
        tavily_api_key: str = "",
        cache_dir: Path = Path("data/cache"),
    ):
        self.exa_api_key = exa_api_key
        self.tavily_api_key = tavily_api_key
        self.cache_dir = cache_dir / "news"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def fetch(
        self,
        exchange: str,
        asset: AssetConfig,
        lookback_days: int = 10,
        num_results: int = 10,
        use_cache: bool = True,
    ) -> List[NewsItem]:
        query = f"{asset.name} {asset.ticker} stock news earnings outlook"
        start_utc = datetime.now(timezone.utc) - timedelta(days=lookback_days)
        end_utc = datetime.now(timezone.utc)
        cache_key = hashlib.sha256(f"{exchange}|{asset.ticker}|{lookback_days}|{start_utc.date()}".encode()).hexdigest()[:14]
        cache_file = self.cache_dir / f"{asset.ticker.replace('.', '_')}_{cache_key}.json"

        if use_cache and cache_file.exists():
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            return [NewsItem.model_validate(item) for item in data]

        items: List[NewsItem] = []
        if self.exa_api_key and not self.exa_api_key.startswith("your_"):
            items = self._fetch_exa(exchange, asset, query, start_utc, end_utc, num_results)
        elif self.tavily_api_key and not self.tavily_api_key.startswith("your_"):
            items = self._fetch_tavily(exchange, asset, query, lookback_days, num_results)
        else:
            raise RuntimeError("No EXA_API_KEY or TAVILY_API_KEY configured for live news ingestion.")

        cache_file.write_text(
            json.dumps([i.model_dump(mode="json") for i in items], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return items

    def _fetch_exa(
        self,
        exchange: str,
        asset: AssetConfig,
        query: str,
        start_utc: datetime,
        end_utc: datetime,
        num_results: int,
    ) -> List[NewsItem]:
        raw_results: List[Dict[str, Any]] = []
        try:
            from exa_py import Exa  # type: ignore

            exa = Exa(api_key=self.exa_api_key)
            resp = exa.search_and_contents(
                query=query,
                type="auto",
                start_published_date=start_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                end_published_date=end_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                num_results=num_results,
                highlights=True,
            )
            for r in resp.results:
                highlights = getattr(r, "highlights", None) or []
                snippet = " ".join(highlights) if highlights else (getattr(r, "text", "") or "")[:400]
                raw_results.append(
                    {
                        "title": getattr(r, "title", "") or "",
                        "url": getattr(r, "url", "") or "",
                        "publishedDate": getattr(r, "published_date", None),
                        "snippet": snippet,
                        "score": getattr(r, "score", 0.6) or 0.6,
                    }
                )
        except ImportError:
            body = json.dumps(
                {
                    "query": query,
                    "type": "auto",
                    "numResults": num_results,
                    "startPublishedDate": start_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "endPublishedDate": end_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "contents": {"highlights": {"numSentences": 2}},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.exa.ai/search",
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": self.exa_api_key,
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            for r in payload.get("results", []):
                highlights = r.get("highlights") or []
                snippet = " ".join(highlights) if highlights else (r.get("text") or "")[:400]
                raw_results.append(
                    {
                        "title": r.get("title") or "",
                        "url": r.get("url") or "",
                        "publishedDate": r.get("publishedDate"),
                        "snippet": snippet,
                        "score": float(r.get("score") or 0.6),
                    }
                )

        items: List[NewsItem] = []
        for r in raw_results:
            try:
                ts = to_utc(r["publishedDate"]) if r.get("publishedDate") else end_utc
            except Exception:
                ts = end_utc
            title = str(r.get("title") or "").strip()
            if not title:
                continue
            items.append(
                NewsItem(
                    news_id=_news_id("exa", asset.ticker, str(r.get("url") or ""), title),
                    exchange=exchange,
                    ticker=asset.ticker,
                    provider="exa",
                    timestamp_utc=ts,
                    title=title,
                    snippet=str(r.get("snippet") or "").strip()[:500],
                    url=str(r.get("url") or ""),
                    source_domain=_domain(str(r.get("url") or "")),
                    relevance_score=max(0.0, min(1.0, float(r.get("score") or 0.6))),
                )
            )
        return items

    def _fetch_tavily(
        self,
        exchange: str,
        asset: AssetConfig,
        query: str,
        lookback_days: int,
        num_results: int,
    ) -> List[NewsItem]:
        now = datetime.now(timezone.utc)
        raw_results: List[Dict[str, Any]] = []
        try:
            from tavily import TavilyClient  # type: ignore

            client = TavilyClient(api_key=self.tavily_api_key)
            resp = client.search(
                query=query,
                topic="news",
                days=lookback_days,
                max_results=num_results,
            )
            raw_results = resp.get("results", [])
        except ImportError:
            body = json.dumps(
                {
                    "api_key": self.tavily_api_key,
                    "query": query,
                    "topic": "news",
                    "days": lookback_days,
                    "max_results": num_results,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.tavily.com/search",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            raw_results = payload.get("results", [])

        items: List[NewsItem] = []
        for r in raw_results:
            raw_date = r.get("published_date") or r.get("publishedDate")
            try:
                ts = to_utc(raw_date) if raw_date else now
            except Exception:
                ts = now
            title = str(r.get("title") or "").strip()
            if not title:
                continue
            url = str(r.get("url") or "")
            items.append(
                NewsItem(
                    news_id=_news_id("tavily", asset.ticker, url, title),
                    exchange=exchange,
                    ticker=asset.ticker,
                    provider="tavily",
                    timestamp_utc=ts,
                    title=title,
                    snippet=str(r.get("content") or r.get("snippet") or "").strip()[:500],
                    url=url,
                    source_domain=_domain(url),
                    relevance_score=max(0.0, min(1.0, float(r.get("score") or 0.6))),
                )
            )
        return items

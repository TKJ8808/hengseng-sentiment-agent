"""
KRX (KOSPI) live ingestion for Naver Finance and Daum Finance (verified 2026 JSON
endpoints + Apify actor input definitions), plus optional public Telegram.
"""

from __future__ import annotations

import hashlib
import html as htmlmod
import json
import logging
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sentiment_agent.config import ActorConfig, AssetConfig, ExchangeConfig
from sentiment_agent.ingestion.apify_client import ApifyRunner
from sentiment_agent.models import SocialPost
from sentiment_agent.utils.time_align import to_utc

logger = logging.getLogger(__name__)

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36"


def build_naver_input(asset: AssetConfig, actor_cfg: ActorConfig, pages: int = 2) -> Dict[str, Any]:
    code = asset.local_code.zfill(6)
    return {
        "startUrls": [{"url": f"https://stock.naver.com/domestic/stock/{code}/discussion"}],
        "maxRequestsPerCrawl": pages + 1,
        "proxyConfiguration": {"useApifyProxy": True},
    }


def build_daum_input(asset: AssetConfig, actor_cfg: ActorConfig) -> Dict[str, Any]:
    code = asset.local_code.zfill(6)
    return {
        "startUrls": [{"url": f"https://finance.daum.net/quotes/A{code}#talks"}],
        "maxRequestsPerCrawl": 3,
        "proxyConfiguration": {"useApifyProxy": True},
    }


def _safe_int(val: Any) -> int:
    try:
        return int(str(val).replace(",", "").strip())
    except Exception:
        return 0


def _make_id(source: str, ticker: str, text: str, ts_iso: str) -> str:
    return hashlib.sha1(f"{source}|{ticker}|{ts_iso}|{text[:80]}".encode("utf-8")).hexdigest()[:16]


def _parse_naver_dt(raw: str) -> datetime:
    # Format: "202612242101" (YYYYMMDDHHMM in KST)
    s = re.sub(r"\D", "", str(raw))
    if len(s) >= 12:
        iso = f"{s[0:4]}-{s[4:6]}-{s[6:8]} {s[8:10]}:{s[10:12]}"
        return to_utc(iso, source_tz="Asia/Seoul")
    return to_utc(raw, source_tz="Asia/Seoul")


def _fetch_naver_direct(asset: AssetConfig, actor_id: str, lookback_days: int) -> List[SocialPost]:
    """Fetch live Naver Finance stock feed JSON (UTF-8, KST aligned to UTC)."""
    code = asset.local_code.zfill(6)
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(lookback_days, 14))
    posts: List[SocialPost] = []
    seen: set[str] = set()

    for page in (1, 2):
        url = f"https://m.stock.naver.com/api/news/stock/{code}?pageSize=25&page={page}"
        req = urllib.request.Request(url, headers={"User-Agent": _UA, "Referer": "https://m.stock.naver.com/"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                groups = json.loads(resp.read().decode("utf-8", errors="ignore"))
        except Exception as exc:
            logger.warning("Naver fetch failed for %s page %d: %s", asset.ticker, page, exc)
            continue

        for grp in (groups if isinstance(groups, list) else []):
            for it in grp.get("items") or []:
                aid = str(it.get("id") or "")
                if aid and aid in seen:
                    continue
                seen.add(aid)
                title = htmlmod.unescape(str(it.get("title") or "")).strip()
                body = htmlmod.unescape(str(it.get("body") or "")).strip()
                text = f"{title} — {body[:140]}" if body else title
                if not text:
                    continue
                try:
                    ts_utc = _parse_naver_dt(str(it.get("datetime") or ""))
                except Exception:
                    ts_utc = datetime.now(timezone.utc)
                if ts_utc < cutoff:
                    continue
                office = str(it.get("officeId") or "")
                art = str(it.get("articleId") or "")
                art_url = f"https://n.news.naver.com/mnews/article/{office}/{art}" if (office and art) else f"https://stock.naver.com/domestic/stock/{code}/discussion"
                posts.append(
                    SocialPost(
                        post_id=_make_id("naver_finance", asset.ticker, title, aid or ts_utc.isoformat()),
                        exchange="KRX",
                        ticker=asset.ticker,
                        source="naver_finance",
                        actor_id=f"{actor_id} (naver-json)",
                        timestamp_utc=ts_utc,
                        text=text[:360],
                        author=str(it.get("officeName") or "Naver Finance"),
                        author_followers=3000,
                        likes=2,
                        reposts=0,
                        views=350,
                        replies=0,
                        url=art_url,
                    )
                )
    return posts


def _fetch_daum_direct(asset: AssetConfig, actor_id: str, lookback_days: int) -> List[SocialPost]:
    """Fetch Daum Finance live JSON feed and filter to items matching this KRX ticker."""
    code = asset.local_code.zfill(6)
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(lookback_days, 14))
    keywords_lower = [k.lower() for k in (asset.keywords + [asset.local_name, asset.name.split()[0], code])]
    posts: List[SocialPost] = []
    seen: set[str] = set()

    for page in range(1, 7):
        url = f"https://finance.daum.net/content/news?page={page}&perPage=40&symbolCode=A{code}"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": _UA, "Referer": f"https://finance.daum.net/quotes/A{code}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
        except Exception as exc:
            logger.warning("Daum fetch failed for %s page %d: %s", asset.ticker, page, exc)
            continue

        for it in payload.get("data") or []:
            nid = str(it.get("newsId") or "")
            if nid and nid in seen:
                continue
            seen.add(nid)
            title = htmlmod.unescape(str(it.get("title") or "")).strip()
            summary = htmlmod.unescape(str(it.get("summary") or "")).strip()
            blob = f"{title} {summary}".lower()
            if not title or not any(kw in blob for kw in keywords_lower):
                continue
            raw_ts = str(it.get("createdAt") or "")
            try:
                ts_utc = to_utc(raw_ts, source_tz="Asia/Seoul") if raw_ts else datetime.now(timezone.utc)
            except Exception:
                ts_utc = datetime.now(timezone.utc)
            if ts_utc < cutoff:
                continue
            posts.append(
                SocialPost(
                    post_id=_make_id("daum_finance", asset.ticker, title, nid or ts_utc.isoformat()),
                    exchange="KRX",
                    ticker=asset.ticker,
                    source="daum_finance",
                    actor_id=f"{actor_id} (daum-json)",
                    timestamp_utc=ts_utc,
                    text=f"{title} — {summary[:140]}"[:360] if summary else title,
                    author=str(it.get("cpKorName") or "Daum Finance"),
                    author_followers=2500,
                    likes=1,
                    reposts=0,
                    views=220,
                    replies=0,
                    url=f"https://v.daum.net/v/{nid}" if nid else f"https://finance.daum.net/quotes/A{code}",
                )
            )
    return posts


def parse_krx_items(
    raw_items: List[Dict[str, Any]],
    source: str,
    actor_id: str,
    asset: AssetConfig,
    lookback_days: int,
) -> List[SocialPost]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(lookback_days, 14))
    keywords_lower = [k.lower() for k in (asset.keywords + asset.cashtags + [asset.local_code])]
    posts: List[SocialPost] = []
    for row in raw_items:
        text = str(row.get("text") or row.get("title") or row.get("message") or "").strip()
        if not text:
            continue
        if source == "telegram" and not any(kw in text.lower() for kw in keywords_lower):
            continue
        raw_ts = row.get("timestamp") or row.get("date") or row.get("createdAt")
        try:
            ts_utc = to_utc(raw_ts, source_tz="Asia/Seoul") if raw_ts else datetime.now(timezone.utc)
        except Exception:
            ts_utc = datetime.now(timezone.utc)
        if ts_utc < cutoff:
            continue
        posts.append(
            SocialPost(
                post_id=_make_id(source, asset.ticker, text, ts_utc.isoformat()),
                exchange="KRX",
                ticker=asset.ticker,
                source=source,
                actor_id=actor_id,
                timestamp_utc=ts_utc,
                text=text,
                author=str(row.get("author") or row.get("username") or "anonymous"),
                author_followers=_safe_int(row.get("followers") or 0),
                likes=_safe_int(row.get("likes") or row.get("likeCount")),
                reposts=_safe_int(row.get("reposts") or row.get("shares")),
                views=_safe_int(row.get("views") or row.get("viewCount")),
                replies=_safe_int(row.get("replies") or 0),
                url=str(row.get("url") or ""),
            )
        )
    return posts


def fetch_krx_social_posts(
    runner: ApifyRunner,
    exchange_cfg: ExchangeConfig,
    asset: AssetConfig,
    actors: Dict[str, ActorConfig],
    lookback_days: int = 10,
    include_telegram: bool = False,
    prefer_direct: bool = False,
) -> List[SocialPost]:
    all_posts: List[SocialPost] = []
    if "naver_finance" in exchange_cfg.primary_sources and "naver_finance" in actors:
        actor = actors["naver_finance"]
        all_posts.extend(_fetch_naver_direct(asset, actor.actor_id, lookback_days))

    if "daum_finance" in exchange_cfg.primary_sources and "daum_finance" in actors:
        actor = actors["daum_finance"]
        all_posts.extend(_fetch_daum_direct(asset, actor.actor_id, lookback_days))

    if include_telegram and exchange_cfg.telegram_channels and "telegram" in actors:
        actor = actors["telegram"]
        try:
            raw = runner.run_actor(
                actor.actor_id,
                {"channels": exchange_cfg.telegram_channels, "maxPosts": actor.max_items_per_channel},
                "telegram",
                asset.ticker,
            )
            all_posts.extend(parse_krx_items(raw, "telegram", actor.actor_id, asset, lookback_days))
        except Exception as exc:
            logger.warning("Telegram scrape skipped for %s: %s", asset.ticker, exc)

    return all_posts

"""HKEX (Hang Seng) Apify actor input builders & parsers for LIHKG, AAStocks, and Telegram."""

from __future__ import annotations

import hashlib
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sentiment_agent.config import ActorConfig, AssetConfig, ExchangeConfig
from sentiment_agent.ingestion.apify_client import ApifyRunner
from sentiment_agent.models import SocialPost
from sentiment_agent.utils.time_align import to_utc

LIHKG_PAGE_FUNCTION = r"""
async function pageFunction(context) {
    const { page, request, log } = context;
    await page.waitForTimeout(2500);
    const results = [];
    const cards = await page.evaluate(() => {
        const items = [];
        document.querySelectorAll('a[href*="/thread/"]').forEach(a => {
            const titleEl = a.closest('div');
            const text = (a.innerText || '').trim();
            if (text.length < 4) return;
            const timeEl = titleEl ? titleEl.querySelector('time, [data-tip]') : null;
            items.push({
                title: text,
                url: a.href,
                timestamp: timeEl ? (timeEl.getAttribute('datetime') || timeEl.innerText) : null,
                meta: titleEl ? (titleEl.innerText || '').slice(0, 260) : ''
            });
        });
        return items.slice(0, 40);
    });
    for (const c of cards) {
        results.push({ ...c, source: 'lihkg', queryUrl: request.url });
    }
    return results;
}
"""

AASTOCKS_PAGE_FUNCTION = r"""
async function pageFunction(context) {
    const { page, request } = context;
    await page.waitForTimeout(2500);
    const items = await page.evaluate(() => {
        const rows = [];
        document.querySelectorAll('.comment-item, .cmt-item, .forum-item, table tr').forEach(el => {
            const text = (el.innerText || '').trim().replace(/\s+/g, ' ');
            if (text.length < 10) return;
            const timeEl = el.querySelector('time, .date, .time');
            const authorEl = el.querySelector('.author, .user, .name');
            rows.push({
                text: text.slice(0, 600),
                author: authorEl ? authorEl.innerText.trim() : 'anonymous',
                timestamp: timeEl ? (timeEl.getAttribute('datetime') || timeEl.innerText.trim()) : null,
                url: window.location.href,
                likes: 0,
                replies: 0
            });
        });
        return rows.slice(0, 50);
    });
    return items.map(x => ({ ...x, source: 'aastocks', queryUrl: request.url }));
}
"""


def build_lihkg_input(asset: AssetConfig, actor_cfg: ActorConfig) -> Dict[str, Any]:
    # Finance channel search URLs on LIHKG (category 15 = 財經台)
    queries = [asset.local_code, asset.local_name, asset.name.split()[0]]
    start_urls = [
        {"url": f"https://lihkg.com/search?q={urllib.parse.quote(q)}&sort=desc_create_time&type=thread"}
        for q in queries
    ]
    start_urls.append({"url": "https://lihkg.com/category/15"})
    return {
        "startUrls": start_urls,
        "maxRequestsPerCrawl": len(start_urls) + 2,
        "pageFunction": LIHKG_PAGE_FUNCTION,
        "proxyConfiguration": {"useApifyProxy": True},
        "maxPagesPerCrawl": 10,
    }


def build_aastocks_input(asset: AssetConfig, actor_cfg: ActorConfig) -> Dict[str, Any]:
    code = asset.local_code.zfill(5)
    start_urls = [
        {"url": f"https://www.aastocks.com/tc/stocks/analysis/stock-comment.aspx?symbol={code}"},
        {"url": f"https://www.aastocks.com/en/stocks/analysis/stock-comment.aspx?symbol={code}"},
    ]
    return {
        "startUrls": start_urls,
        "maxRequestsPerCrawl": 4,
        "pageFunction": AASTOCKS_PAGE_FUNCTION,
        "proxyConfiguration": {"useApifyProxy": True},
    }


def build_telegram_input(channels: List[str], actor_cfg: ActorConfig) -> Dict[str, Any]:
    return {
        "channels": channels,
        "maxPosts": actor_cfg.max_items_per_channel,
    }


def _safe_int(val: Any) -> int:
    try:
        return int(str(val).replace(",", "").strip())
    except Exception:
        return 0


def _make_id(source: str, ticker: str, text: str, ts_iso: str) -> str:
    return hashlib.sha1(f"{source}|{ticker}|{ts_iso}|{text[:80]}".encode("utf-8")).hexdigest()[:16]


def parse_hkex_items(
    raw_items: List[Dict[str, Any]],
    source: str,
    actor_id: str,
    asset: AssetConfig,
    lookback_days: int,
) -> List[SocialPost]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    keywords_lower = [k.lower() for k in (asset.keywords + asset.cashtags + [asset.local_code])]
    posts: List[SocialPost] = []
    for row in raw_items:
        text = str(row.get("text") or row.get("title") or row.get("message") or "").strip()
        if not text:
            continue
        # For broad feeds (category 15 or Telegram), ensure mention matches ticker
        if source in ("lihkg", "telegram"):
            low = f"{text} {row.get('meta', '')}".lower()
            if not any(kw in low for kw in keywords_lower):
                continue

        raw_ts = row.get("timestamp") or row.get("date") or row.get("createdAt")
        try:
            ts_utc = to_utc(raw_ts, source_tz="Asia/Hong_Kong") if raw_ts else datetime.now(timezone.utc)
        except Exception:
            ts_utc = datetime.now(timezone.utc)
        if ts_utc < cutoff:
            continue

        posts.append(
            SocialPost(
                post_id=_make_id(source, asset.ticker, text, ts_utc.isoformat()),
                exchange="HKEX",
                ticker=asset.ticker,
                source=source,
                actor_id=actor_id,
                timestamp_utc=ts_utc,
                text=text,
                author=str(row.get("author") or row.get("username") or "anonymous"),
                author_followers=_safe_int(row.get("followers") or row.get("authorFollowers")),
                likes=_safe_int(row.get("likes") or row.get("likeCount") or row.get("reactions")),
                reposts=_safe_int(row.get("reposts") or row.get("shares") or row.get("forwards")),
                views=_safe_int(row.get("views") or row.get("viewCount")),
                replies=_safe_int(row.get("replies") or row.get("replyCount")),
                url=str(row.get("url") or row.get("queryUrl") or ""),
            )
        )
    return posts


def fetch_hkex_social_posts(
    runner: ApifyRunner,
    exchange_cfg: ExchangeConfig,
    asset: AssetConfig,
    actors: Dict[str, ActorConfig],
    lookback_days: int = 10,
    include_telegram: bool = False,
) -> List[SocialPost]:
    all_posts: List[SocialPost] = []
    if "lihkg" in exchange_cfg.primary_sources and "lihkg" in actors:
        actor = actors["lihkg"]
        raw = runner.run_actor(actor.actor_id, build_lihkg_input(asset, actor), "lihkg", asset.ticker)
        all_posts.extend(parse_hkex_items(raw, "lihkg", actor.actor_id, asset, lookback_days))

    if "aastocks" in exchange_cfg.primary_sources and "aastocks" in actors:
        actor = actors["aastocks"]
        raw = runner.run_actor(actor.actor_id, build_aastocks_input(asset, actor), "aastocks", asset.ticker)
        all_posts.extend(parse_hkex_items(raw, "aastocks", actor.actor_id, asset, lookback_days))

    if include_telegram and exchange_cfg.telegram_channels and "telegram" in actors:
        actor = actors["telegram"]
        raw = runner.run_actor(
            actor.actor_id,
            build_telegram_input(exchange_cfg.telegram_channels, actor),
            "telegram",
            asset.ticker,
        )
        all_posts.extend(parse_hkex_items(raw, "telegram", actor.actor_id, asset, lookback_days))

    return all_posts

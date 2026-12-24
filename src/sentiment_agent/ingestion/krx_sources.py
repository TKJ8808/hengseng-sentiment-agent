"""KRX (KOSPI) Apify actor input builders & parsers for Naver Finance, Daum Finance, and Telegram."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sentiment_agent.config import ActorConfig, AssetConfig, ExchangeConfig
from sentiment_agent.ingestion.apify_client import ApifyRunner
from sentiment_agent.models import SocialPost
from sentiment_agent.utils.time_align import to_utc

NAVER_BOARD_PAGE_FUNCTION = r"""
async function pageFunction(context) {
    const { $, request } = context;
    const rows = [];
    $('table.type2 tbody tr').each((_, tr) => {
        const tds = $(tr).find('td');
        if (tds.length < 6) return;
        const date = $(tds[0]).text().trim();
        const titleEl = $(tds[1]).find('a');
        const title = titleEl.text().trim();
        const href = titleEl.attr('href') || '';
        const author = $(tds[2]).text().trim();
        const views = parseInt($(tds[3]).text().replace(/,/g, '').trim(), 10) || 0;
        const likes = parseInt($(tds[4]).text().replace(/,/g, '').trim(), 10) || 0;
        const dislikes = parseInt($(tds[5]).text().replace(/,/g, '').trim(), 10) || 0;
        if (!title || !date) return;
        rows.push({
            source: 'naver_finance',
            timestamp: date,
            text: title,
            author,
            views,
            likes,
            dislikes,
            url: href ? new URL(href, request.url).href : request.url
        });
    });
    return rows;
}
"""

DAUM_TALKS_PAGE_FUNCTION = r"""
async function pageFunction(context) {
    const { page, request } = context;
    await page.waitForTimeout(2500);
    const items = await page.evaluate(() => {
        const rows = [];
        document.querySelectorAll('.talk_item, .box_contents li, article, [class*="talk"] li').forEach(el => {
            const text = (el.innerText || '').trim().replace(/\s+/g, ' ');
            if (text.length < 8) return;
            const timeEl = el.querySelector('time, .date, .time');
            const authorEl = el.querySelector('.writer, .author, .name');
            rows.push({
                source: 'daum_finance',
                text: text.slice(0, 500),
                author: authorEl ? authorEl.innerText.trim() : 'anonymous',
                timestamp: timeEl ? (timeEl.getAttribute('datetime') || timeEl.innerText.trim()) : null,
                url: window.location.href,
                likes: 0,
                views: 0
            });
        });
        return rows.slice(0, 50);
    });
    return items;
}
"""


def build_naver_input(asset: AssetConfig, actor_cfg: ActorConfig, pages: int = 3) -> Dict[str, Any]:
    code = asset.local_code.zfill(6)
    start_urls = [
        {"url": f"https://finance.naver.com/item/board.naver?code={code}&page={p}"}
        for p in range(1, pages + 1)
    ]
    return {
        "startUrls": start_urls,
        "pageFunction": NAVER_BOARD_PAGE_FUNCTION,
        "maxRequestsPerCrawl": pages + 1,
        "proxyConfiguration": {"useApifyProxy": True},
        "additionalMimeTypes": ["text/html"],
    }


def build_daum_input(asset: AssetConfig, actor_cfg: ActorConfig) -> Dict[str, Any]:
    code = asset.local_code.zfill(6)
    return {
        "startUrls": [{"url": f"https://finance.daum.net/quotes/A{code}#talks"}],
        "pageFunction": DAUM_TALKS_PAGE_FUNCTION,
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


def parse_krx_items(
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
) -> List[SocialPost]:
    all_posts: List[SocialPost] = []
    if "naver_finance" in exchange_cfg.primary_sources and "naver_finance" in actors:
        actor = actors["naver_finance"]
        raw = runner.run_actor(actor.actor_id, build_naver_input(asset, actor), "naver_finance", asset.ticker)
        all_posts.extend(parse_krx_items(raw, "naver_finance", actor.actor_id, asset, lookback_days))

    if "daum_finance" in exchange_cfg.primary_sources and "daum_finance" in actors:
        actor = actors["daum_finance"]
        raw = runner.run_actor(actor.actor_id, build_daum_input(asset, actor), "daum_finance", asset.ticker)
        all_posts.extend(parse_krx_items(raw, "daum_finance", actor.actor_id, asset, lookback_days))

    if include_telegram and exchange_cfg.telegram_channels and "telegram" in actors:
        actor = actors["telegram"]
        raw = runner.run_actor(
            actor.actor_id,
            {"channels": exchange_cfg.telegram_channels, "maxPosts": actor.max_items_per_channel},
            "telegram",
            asset.ticker,
        )
        all_posts.extend(parse_krx_items(raw, "telegram", actor.actor_id, asset, lookback_days))

    return all_posts

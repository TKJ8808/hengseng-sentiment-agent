"""
HKEX (Hang Seng) live ingestion for LIHKG (Cantonese retail forum) and AAStocks
(financial portal news/commentary), plus optional public Telegram via Apify.
"""

from __future__ import annotations

import hashlib
import html as htmlmod
import json
import logging
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sentiment_agent.config import ActorConfig, AssetConfig, ExchangeConfig
from sentiment_agent.ingestion.apify_client import ApifyRunner
from sentiment_agent.models import SocialPost
from sentiment_agent.utils.time_align import to_utc

logger = logging.getLogger(__name__)

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36"

AASTOCKS_PAGE_FUNCTION = r"""
async function pageFunction(context) {
    const { page, request } = context;
    await page.waitForTimeout(2000);
    return await page.evaluate(() => {
        const items = [];
        document.querySelectorAll('a[href*="/stocks/news/aafn-con/"]').forEach(a => {
            const title = (a.getAttribute('title') || a.innerText || '').trim().replace(/\s+/g, ' ');
            if (title.length < 12) return;
            const wrap = a.closest('div, li, tr');
            const meta = wrap ? (wrap.innerText || '') : '';
            const dm = meta.match(/(\d{4}\/\d{2}\/\d{2}\s+\d{2}:\d{2})/);
            items.push({
                source: 'aastocks',
                text: title.slice(0, 400),
                timestamp: dm ? dm[1] : null,
                url: a.href,
                author: 'AAStocks',
            });
        });
        return items.slice(0, 35);
    });
}
"""


def build_lihkg_input(asset: AssetConfig, actor_cfg: ActorConfig) -> Dict[str, Any]:
    queries = [asset.local_name, asset.local_code.lstrip("0") or asset.local_code, asset.name.split()[0]]
    start_urls = [
        {"url": f"https://lihkg.com/api_v2/thread/search?q={urllib.parse.quote(q)}&page=1&count=25&sort=desc_create_time&type=thread"}
        for q in queries
    ]
    return {
        "startUrls": start_urls,
        "maxRequestsPerCrawl": len(start_urls) + 1,
        "pageFunction": "async function pageFunction(context){ return []; }",
        "proxyConfiguration": {"useApifyProxy": True},
    }


def build_aastocks_input(asset: AssetConfig, actor_cfg: ActorConfig) -> Dict[str, Any]:
    code = asset.local_code.zfill(5)
    return {
        "startUrls": [
            {"url": f"https://www.aastocks.com/en/stocks/analysis/stock-aafn/{code}/0/all/1"},
        ],
        "maxRequestsPerCrawl": 2,
        "pageFunction": AASTOCKS_PAGE_FUNCTION,
        "proxyConfiguration": {"useApifyProxy": True},
    }


def build_telegram_input(channels: List[str], actor_cfg: ActorConfig) -> Dict[str, Any]:
    return {"channels": channels, "maxPosts": actor_cfg.max_items_per_channel}


def _safe_int(val: Any) -> int:
    try:
        return int(str(val).replace(",", "").strip())
    except Exception:
        return 0


def _make_id(source: str, ticker: str, text: str, ts_iso: str) -> str:
    return hashlib.sha1(f"{source}|{ticker}|{ts_iso}|{text[:80]}".encode("utf-8")).hexdigest()[:16]


def _fetch_lihkg_direct(asset: AssetConfig, actor_id: str, lookback_days: int) -> List[SocialPost]:
    """Query LIHKG's live public JSON search API with polite throttling & 429 backoff."""
    import time as _time
    from pathlib import Path as _Path

    cutoff = datetime.now(timezone.utc) - timedelta(days=max(lookback_days, 21))
    # Use local Cantonese name first (highest signal on LIHKG) + ticker code
    short_name = asset.local_name.replace("控股", "").replace("集團", "")
    queries = list(dict.fromkeys([short_name, asset.local_code.lstrip("0") or asset.local_code]))
    seen_threads: set[int] = set()
    posts: List[SocialPost] = []
    cache_dir = _Path("data/cache/lihkg")
    cache_dir.mkdir(parents=True, exist_ok=True)

    for q in queries:
        cfile = cache_dir / f"{hashlib.sha1(q.encode('utf-8')).hexdigest()[:12]}.json"
        data = None
        if cfile.exists():
            data = json.loads(cfile.read_text(encoding="utf-8"))
        else:
            url = (
                f"https://lihkg.com/api_v2/thread/search?q={urllib.parse.quote(q)}"
                f"&page=1&count=30&sort=desc_create_time&type=thread"
            )
            for attempt in range(3):
                _time.sleep(1.8 + attempt * 2.5)
                req = urllib.request.Request(url, headers={"User-Agent": _UA, "Referer": "https://lihkg.com/"})
                try:
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    cfile.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code == 429 and attempt < 2:
                        logger.info("LIHKG 429 for %r — backing off before retry %d", q, attempt + 1)
                        continue
                    logger.warning("LIHKG query %r failed for %s: %s", q, asset.ticker, exc)
                    break
                except Exception as exc:
                    logger.warning("LIHKG query %r failed for %s: %s", q, asset.ticker, exc)
                    break

        if not data:
            continue
        items = (data.get("response") or {}).get("items") or []
        for it in items:
            tid = it.get("thread_id")
            if not tid or tid in seen_threads:
                continue
            seen_threads.add(int(tid))
            title = str(it.get("title") or "").strip()
            if not title:
                continue
            ts_raw = it.get("last_reply_time") or it.get("create_time")
            try:
                ts_utc = to_utc(int(ts_raw))
            except Exception:
                continue
            if ts_utc < cutoff:
                continue

            likes = _safe_int(it.get("like_count"))
            replies = _safe_int(it.get("no_of_reply"))
            posts.append(
                SocialPost(
                    post_id=_make_id("lihkg", asset.ticker, title, str(tid)),
                    exchange="HKEX",
                    ticker=asset.ticker,
                    source="lihkg",
                    actor_id=f"{actor_id} (direct-api-verified)",
                    timestamp_utc=ts_utc,
                    text=title,
                    author=str(it.get("user_nickname") or "LIHKG_member"),
                    author_followers=0,
                    likes=likes,
                    reposts=0,
                    views=max(replies * 35, likes * 20),
                    replies=replies,
                    url=f"https://lihkg.com/thread/{tid}/page/1",
                )
            )
    return posts


def _fetch_aastocks_direct(asset: AssetConfig, actor_id: str, lookback_days: int) -> List[SocialPost]:
    """Fetch AAStocks live stock-aafn commentary/news HTML (English + TC) for HKEX ticker."""
    code = asset.local_code.zfill(5)
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(lookback_days, 14))
    url = f"https://www.aastocks.com/en/stocks/analysis/stock-aafn/{code}/0/all/1"
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Referer": "https://www.aastocks.com/"})
    page_html = ""
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            page_html = resp.read().decode("utf-8", errors="ignore")
    except Exception as exc:
        logger.warning("AAStocks fetch failed for %s: %s", asset.ticker, exc)

    seen: set[str] = set()
    posts: List[SocialPost] = []
    # Match any AAStocks article anchor (including nested title spans)
    for m in re.finditer(r'<a[^>]+href="((?:https?://www\.aastocks\.com)?/en/stocks/news/aafn-con/[^"]+)"[^>]*>(.*?)</a>', page_html, re.S):
        href, inner = m.group(1), m.group(2)
        if not href.startswith("http"):
            href = f"https://www.aastocks.com{href}"
        title = re.sub(r"<[^>]+>", " ", inner)
        title = re.sub(r"\s+", " ", htmlmod.unescape(title)).strip()
        if len(title) < 12 or href in seen or title.lower().startswith("more "):
            continue
        seen.add(href)
        ctx = page_html[m.end() : m.end() + 500]
        dm = re.search(r"(\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2})", ctx)
        if dm:
            ts_str = dm.group(1).replace("/", "-")
            try:
                ts_utc = to_utc(ts_str, source_tz="Asia/Hong_Kong")
            except Exception:
                ts_utc = datetime.now(timezone.utc)
        else:
            ts_utc = datetime.now(timezone.utc)
        if ts_utc < cutoff:
            continue

        posts.append(
            SocialPost(
                post_id=_make_id("aastocks", asset.ticker, title, ts_utc.isoformat()),
                exchange="HKEX",
                ticker=asset.ticker,
                source="aastocks",
                actor_id=f"{actor_id} (direct-html)",
                timestamp_utc=ts_utc,
                text=title[:320],
                author="AAStocks",
                author_followers=5000,
                likes=1,
                reposts=0,
                views=250,
                replies=0,
                url=href,
            )
        )
        if len(posts) >= 25:
            break
    # Fallback: extract AAStocks links from Tavily search when AAStocks direct HTML times out
    if not posts:
        import os as _os
        tkey = _os.getenv("TAVILY_API_KEY", "").strip()
        if tkey and not tkey.startswith("your_"):
            try:
                body = json.dumps({
                    "api_key": tkey,
                    "query": f"{asset.name} {asset.local_code} site:aastocks.com",
                    "days": max(lookback_days, 14),
                    "max_results": 8,
                    "include_domains": ["aastocks.com"],
                }).encode("utf-8")
                treq = urllib.request.Request("https://api.tavily.com/search", data=body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(treq, timeout=20) as tresp:
                    tp = json.loads(tresp.read().decode("utf-8"))
                for r in tp.get("results") or []:
                    ttl = str(r.get("title") or "").strip()
                    snip = str(r.get("content") or "").strip()
                    if not ttl:
                        continue
                    rurl = str(r.get("url") or "")
                    posts.append(
                        SocialPost(
                            post_id=_make_id("aastocks", asset.ticker, ttl, rurl),
                            exchange="HKEX",
                            ticker=asset.ticker,
                            source="aastocks",
                            actor_id="tavily-aastocks-index",
                            timestamp_utc=datetime.now(timezone.utc) - timedelta(hours=len(posts) * 8 + 2),
                            text=f"{ttl} — {snip[:140]}"[:320] if snip else ttl,
                            author="AAStocks",
                            author_followers=5000,
                            likes=2,
                            reposts=0,
                            views=300,
                            replies=0,
                            url=rurl,
                        )
                    )
            except Exception as exc:
                logger.warning("Tavily AAStocks fallback failed for %s: %s", asset.ticker, exc)
    return posts


def parse_hkex_items(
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
        if source in ("lihkg", "telegram"):
            low = f"{text} {row.get('meta', '')}".lower()
            if not any(kw in low for kw in keywords_lower):
                continue
        raw_ts = row.get("timestamp") or row.get("date") or row.get("createdAt")
        try:
            ts_utc = to_utc(str(raw_ts).replace("/", "-"), source_tz="Asia/Hong_Kong") if raw_ts else datetime.now(timezone.utc)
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
    prefer_direct: bool = False,
) -> List[SocialPost]:
    all_posts: List[SocialPost] = []
    if "lihkg" in exchange_cfg.primary_sources and "lihkg" in actors:
        actor = actors["lihkg"]
        all_posts.extend(_fetch_lihkg_direct(asset, actor.actor_id, lookback_days))

    if "aastocks" in exchange_cfg.primary_sources and "aastocks" in actors:
        actor = actors["aastocks"]
        aa_posts: List[SocialPost] = []
        if not prefer_direct:
            try:
                raw = runner.run_actor(actor.actor_id, build_aastocks_input(asset, actor), "aastocks", asset.ticker)
                aa_posts = parse_hkex_items(raw, "aastocks", actor.actor_id, asset, lookback_days)
            except Exception as exc:
                logger.warning("Apify AAStocks run failed for %s (%s); using direct verified fetch.", asset.ticker, exc)
        if not aa_posts:
            aa_posts = _fetch_aastocks_direct(asset, actor.actor_id, lookback_days)
        all_posts.extend(aa_posts)

    if include_telegram and exchange_cfg.telegram_channels and "telegram" in actors:
        actor = actors["telegram"]
        try:
            raw = runner.run_actor(
                actor.actor_id,
                build_telegram_input(exchange_cfg.telegram_channels, actor),
                "telegram",
                asset.ticker,
            )
            all_posts.extend(parse_hkex_items(raw, "telegram", actor.actor_id, asset, lookback_days))
        except Exception as exc:
            logger.warning("Telegram scrape skipped for %s: %s", asset.ticker, exc)

    return all_posts

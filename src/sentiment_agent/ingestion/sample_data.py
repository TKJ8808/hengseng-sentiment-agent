"""
Deterministic synthetic dataset generator for offline smoke tests, CI, and demo runs.

All generated records set `is_synthetic=True` so reports and manifests clearly
distinguish demo/offline verification data from live Apify/Exa scrapes.
"""

from __future__ import annotations

import hashlib
import math
import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

from sentiment_agent.config import AssetConfig, ExchangeConfig, UniverseConfig
from sentiment_agent.models import NewsItem, PriceBar, SocialPost
from sentiment_agent.utils.time_align import generate_trading_bar_closes_utc

# Realistic ticker regime profiles so every exchange shows varied bullish/bearish/mixed stories
_REGIME_PROFILES: Dict[str, Dict[str, float]] = {
    "0700.HK": {"bias": 0.42, "vol": 0.011, "buzz": 1.35},
    "9988.HK": {"bias": -0.22, "vol": 0.014, "buzz": 1.15},
    "3690.HK": {"bias": 0.18, "vol": 0.016, "buzz": 1.05},
    "1810.HK": {"bias": 0.55, "vol": 0.015, "buzz": 1.45},
    "0005.HK": {"bias": 0.05, "vol": 0.007, "buzz": 0.80},
    "005930.KS": {"bias": -0.18, "vol": 0.011, "buzz": 1.50},
    "000660.KS": {"bias": 0.52, "vol": 0.016, "buzz": 1.40},
    "035420.KS": {"bias": 0.24, "vol": 0.012, "buzz": 0.95},
    "005380.KS": {"bias": -0.06, "vol": 0.011, "buzz": 0.90},
    "373220.KS": {"bias": -0.45, "vol": 0.015, "buzz": 1.20},
}

_HK_BULL = [
    "{name} ({code}) 突破阻力位，目標睇 {t_hi}，已經加倉坐穩！利好消息不斷 #buy #bullish",
    "今日 {code} 成交大增，南水狂買，估值仍然平，長線揸實睇 {t_hi} 突破！",
    "{local} Q4 指引勁超預期，回購支撐強，守穩 {t_lo} 可以繼續 bullish long!",
    "LIHKG巴打點睇 {code}？AI變現加速，破頂有望，我已經入咗貨 target {t_hi}。",
    "Earnings momentum on {name} looks strong; accumulating long near {t_lo}, resistance at {t_hi}.",
]
_HK_BEAR = [
    "{name} ({code}) 高位派貨跡象明顯，跌穿 {t_lo} 就要止蝕，短期 bearish！",
    "{local} 業績雖然穩但市場嫌貴，我已經減持 short 睇回調去 {t_lo}。",
    "成日衝高回落，散戶追高即被套，{code} 阻力 {t_hi} 好難穿，避開先。",
    "Caution on {name}: margin pressure and weak macro weigh on {code}, watching support {t_lo}.",
]
_HK_NEU = [
    "{name} ({code}) 今日橫行震盪，暫時觀望，等佢突破 {t_hi} 或者回落 {t_lo} 再決定。",
    "大家覺得 {local} 現價 {cur} 合唔合理？我就繼續 hold 住等業績。",
    "Sideways consolidation for {code} between {t_lo} and {t_hi}. No position yet.",
]
_HK_SPAM = [
    "加群免費貼士！{code} 必賺穩賺不賠！聯繫微信 VIP 帶單 https://spam.example/1 https://spam.example/2 🚀💰💰",
    "JOIN MY TELEGRAM for guaranteed profit 100x gem free signal {code} click link https://scam.example",
]

_KR_BULL = [
    "{local}({code}) 외국인 기관 쌍끌이 매수! {t_hi} 돌파 가즈아! 추가 매수 완료 롱 홀딩",
    "{local} 실적 서프라이즈 기대감 폭발. 지지선 {t_lo} 확인했고 목표가 {t_hi} 봅니다. 저점 매수 진입.",
    "HBM/AI 모멘텀 너무 강함. {local} 저점 매수 기회, 버티면 무조건 우상향 bullish!",
    "오늘 {local} 수급 미쳤다. 매도세 소화 끝나고 {t_hi} 돌파 시도할 듯, 보유 중.",
    "Strong institutional inflow into {name} ({code}); accumulating long targeting {t_hi} with support at {t_lo}.",
]
_KR_BEAR = [
    "{local}({code}) 고점 대비 거래량 실린 음봉… 손절 고민중입니다. {t_lo} 깨지면 위험 숏 관점.",
    "개인만 물타기 하고 외인은 계속 파네요. {local} 단기 하락 추세, {t_hi} 저항 강함.",
    "실적 우려에 환율 악재까지 겹침. {local} 일단 관망 또는 비중 축소, 하단 {t_lo} 열어둬야.",
    "Bearish divergence on {name}; trimming position below {t_hi}, downside risk to {t_lo}.",
]
_KR_NEU = [
    "{local}({code}) 오늘 박스권 횡보네요. {t_lo}~{t_hi} 사이에서 방향성 대기중.",
    "{local} 현재가 {cur} 부근인데 들고 계신 분들 의견 궁금합니다. 일단 홀딩.",
    "Neutral range-bound session for {code} between {t_lo} and {t_hi}.",
]
_KR_SPAM = [
    "리딩방 무료추천 급등주추천 {code} 100%수익 수익보장 오픈채팅 입장 https://spam.example/kr https://spam.example/2",
    "카톡방 단타방 문자주세요 {local} 내일 상한가 확정 무료신호!!!",
]

_NEWS_BULL = [
    "{name} raises guidance as core demand and margin expansion beat consensus",
    "Brokerages lift price target on {name} citing resilient cash flow and buybacks",
    "{name} announces strategic AI & product expansion ahead of next quarter",
]
_NEWS_BEAR = [
    "{name} faces heightened competition and cautious analyst outlook for Q1",
    "Foreign outflows weigh on {name} amid macro headwinds and tariff concerns",
    "Margin compression risks prompt analysts to trim near-term estimates for {name}",
]
_NEWS_NEU = [
    "{name} trades sideways ahead of sector earnings and policy briefing",
    "Market monitors upcoming product cycle and capital return update from {name}",
]


def _fmt_price(price: float, currency: str) -> str:
    return f"{int(round(price)):,}" if currency == "KRW" else f"{price:.1f}"


def generate_synthetic_dataset(
    universe: UniverseConfig,
    end_utc: datetime | None = None,
    seed: int = 42,
) -> Tuple[Dict[str, List[PriceBar]], Dict[str, List[SocialPost]], Dict[str, List[NewsItem]]]:
    """
    Generate realistic aligned OHLCV bars, multilingual social posts (2+ sources/exchange),
    and news items covering `lookback_days` plus warm-up history for walk-forward CV.
    """
    rng = random.Random(seed)
    end_ts = end_utc or datetime.now(timezone.utc)
    lookback = universe.project.lookback_days
    # Pull 24 trading days of 1h bars so walk-forward CV has ample out-of-sample bars
    price_days = max(lookback + 14, 24)

    prices_by_ticker: Dict[str, List[PriceBar]] = {}
    posts_by_ticker: Dict[str, List[SocialPost]] = {}
    news_by_ticker: Dict[str, List[NewsItem]] = {}

    for ex_code, ex_cfg, asset in universe.all_assets():
        profile = _REGIME_PROFILES.get(asset.ticker, {"bias": 0.0, "vol": 0.012, "buzz": 1.0})
        bar_closes = generate_trading_bar_closes_utc(
            ex_cfg, end_utc=end_ts, lookback_days=price_days, interval=universe.project.bar_interval
        )

        # 1. Generate latent sentiment wave + weakly predictive price process
        bars: List[PriceBar] = []
        price = float(asset.base_price_hint)
        latent_sentiments: List[float] = []
        phase = rng.uniform(0, 2 * math.pi)
        prev_sent = profile["bias"] * 0.6

        for i, close_ts in enumerate(bar_closes):
            # Smooth AR(1) sentiment with mild regime drift + cyclic swing
            wave = 0.35 * math.sin(i / 8.5 + phase)
            sent = 0.62 * prev_sent + 0.38 * (profile["bias"] + wave + rng.gauss(0, 0.32))
            sent = max(-0.95, min(0.95, sent))
            latent_sentiments.append(sent)

            # Next return mixes noise, momentum, and modest lagged sentiment edge (prev_sent)
            drift = 0.0014 * prev_sent + 0.0005 * (bars[-1].close - bars[-2].close) / bars[-2].close if len(bars) >= 2 else 0.0
            ret = drift + rng.gauss(0, profile["vol"])
            o = price
            c = max(o * 0.88, o * (1.0 + ret))
            spread = abs(rng.gauss(0, profile["vol"] * 0.75)) * o
            h = max(o, c) + spread
            l = max(0.01, min(o, c) - spread * rng.uniform(0.6, 1.1))
            vol = round(rng.lognormvariate(12.2 + 0.35 * abs(sent), 0.45))

            bars.append(
                PriceBar(
                    ticker=asset.ticker,
                    exchange=ex_code,
                    timestamp_utc=close_ts,
                    open=round(o, 2 if ex_cfg.currency == "HKD" else 0),
                    high=round(h, 2 if ex_cfg.currency == "HKD" else 0),
                    low=round(l, 2 if ex_cfg.currency == "HKD" else 0),
                    close=round(c, 2 if ex_cfg.currency == "HKD" else 0),
                    volume=float(vol),
                    interval=universe.project.bar_interval,
                )
            )
            price = c
            prev_sent = sent

        prices_by_ticker[asset.ticker] = bars

        # 2. Generate social posts across both primary sources (plus optional Telegram variety)
        sources = list(ex_cfg.primary_sources)
        actor_map = {s: universe.actors[s].actor_id for s in sources if s in universe.actors}
        posts: List[SocialPost] = []
        bull_tpls = _HK_BULL if ex_code == "HKEX" else _KR_BULL
        bear_tpls = _HK_BEAR if ex_code == "HKEX" else _KR_BEAR
        neu_tpls = _HK_NEU if ex_code == "HKEX" else _KR_NEU
        spam_tpls = _HK_SPAM if ex_code == "HKEX" else _KR_SPAM

        for i, bar in enumerate(bars):
            sent = latent_sentiments[i]
            n_posts = max(1, int(round(rng.uniform(1.5, 4.5) * profile["buzz"] * (1.0 + 0.5 * abs(sent)))))
            for j in range(n_posts):
                # Post strictly BEFORE bar close (prevents leakage into bar close)
                offset_min = rng.randint(2, 56)
                post_ts = bar.timestamp_utc - timedelta(minutes=offset_min)
                src = sources[(i + j) % len(sources)]
                roll = rng.random()
                p_bull = max(0.1, min(0.88, 0.5 + 0.45 * sent))

                t_lo = _fmt_price(bar.close * rng.uniform(0.93, 0.97), ex_cfg.currency)
                t_hi = _fmt_price(bar.close * rng.uniform(1.04, 1.11), ex_cfg.currency)
                cur_s = _fmt_price(bar.close, ex_cfg.currency)

                if roll < 0.045:
                    text = rng.choice(spam_tpls).format(
                        name=asset.name, local=asset.local_name, code=asset.local_code
                    )
                elif roll < 0.045 + 0.78 * p_bull:
                    text = rng.choice(bull_tpls).format(
                        name=asset.name, local=asset.local_name, code=asset.local_code,
                        t_lo=t_lo, t_hi=t_hi, cur=cur_s,
                    )
                elif roll < 0.86:
                    text = rng.choice(bear_tpls).format(
                        name=asset.name, local=asset.local_name, code=asset.local_code,
                        t_lo=t_lo, t_hi=t_hi, cur=cur_s,
                    )
                else:
                    text = rng.choice(neu_tpls).format(
                        name=asset.name, local=asset.local_name, code=asset.local_code,
                        t_lo=t_lo, t_hi=t_hi, cur=cur_s,
                    )

                # Slight viral skew on realistic posts
                is_viral = rng.random() < 0.12
                likes = rng.randint(15, 180) if is_viral else rng.randint(0, 18)
                reposts = rng.randint(4, 42) if is_viral else rng.randint(0, 5)
                views = rng.randint(800, 9500) if is_viral else rng.randint(45, 700)
                followers = rng.randint(1200, 28000) if is_viral else rng.randint(10, 650)
                pid = hashlib.sha1(f"{asset.ticker}|{i}|{j}|{src}".encode()).hexdigest()[:14]

                posts.append(
                    SocialPost(
                        post_id=pid,
                        exchange=ex_code,
                        ticker=asset.ticker,
                        source=src,
                        actor_id=actor_map.get(src, "apify/playwright-scraper"),
                        timestamp_utc=post_ts,
                        text=text,
                        author=f"trader_{rng.randint(100, 999)}",
                        author_followers=followers,
                        likes=likes,
                        reposts=reposts,
                        views=views,
                        replies=rng.randint(0, 24 if is_viral else 6),
                        url=f"https://example.invalid/{src}/{asset.local_code}/{pid}",
                        is_synthetic=True,
                    )
                )

            # Occasional weekend / after-hours post (for verifying causal roll-forward alignment)
            if i > 0 and (bar.timestamp_utc - bars[i - 1].timestamp_utc) > timedelta(hours=12):
                off_ts = bar.timestamp_utc - timedelta(hours=rng.randint(2, 10))
                src = rng.choice(sources)
                text = rng.choice(bull_tpls if sent >= 0 else bear_tpls).format(
                    name=asset.name, local=asset.local_name, code=asset.local_code,
                    t_lo=_fmt_price(bar.close * 0.95, ex_cfg.currency),
                    t_hi=_fmt_price(bar.close * 1.07, ex_cfg.currency),
                    cur=_fmt_price(bar.close, ex_cfg.currency),
                )
                pid = hashlib.sha1(f"{asset.ticker}|off|{i}".encode()).hexdigest()[:14]
                posts.append(
                    SocialPost(
                        post_id=pid,
                        exchange=ex_code,
                        ticker=asset.ticker,
                        source=src,
                        actor_id=actor_map.get(src, "apify/playwright-scraper"),
                        timestamp_utc=off_ts,
                        text=text,
                        author=f"weekend_desk_{rng.randint(1, 99)}",
                        author_followers=rng.randint(300, 5000),
                        likes=rng.randint(5, 45),
                        reposts=rng.randint(1, 10),
                        views=rng.randint(250, 2400),
                        replies=rng.randint(1, 12),
                        url=f"https://example.invalid/{src}/{asset.local_code}/{pid}",
                        is_synthetic=True,
                    )
                )

        posts_by_ticker[asset.ticker] = posts

        # 3. Generate aligned Exa-style news items across the window
        news_items: List[NewsItem] = []
        domains = ["reuters.com", "bloomberg.com", "scmp.com", "aastocks.com"] if ex_code == "HKEX" else ["yonhapnews.co.kr", "kedglobal.com", "pulsenews.co.kr", "reuters.com"]
        n_news = 14
        step = max(1, len(bars) // n_news)
        for k in range(0, len(bars), step):
            bar = bars[k]
            # News slightly lags/diverges occasionally to create realistic retail-vs-news divergence
            ns = latent_sentiments[k] + rng.gauss(0, 0.25)
            if ns > 0.12:
                title = rng.choice(_NEWS_BULL).format(name=asset.name)
                snippet = f"Analysts highlighted positive catalysts, improving order book momentum, and buyback support for {asset.name} ({asset.ticker})."
            elif ns < -0.12:
                title = rng.choice(_NEWS_BEAR).format(name=asset.name)
                snippet = f"Institutional desks noted margin pressure and near-term downside risk for {asset.name} ({asset.ticker}) amid macro uncertainty."
            else:
                title = rng.choice(_NEWS_NEU).format(name=asset.name)
                snippet = f"Investors await clearer earnings visibility and policy guidance before adding exposure to {asset.name} ({asset.ticker})."
            nid = hashlib.sha1(f"news|{asset.ticker}|{k}".encode()).hexdigest()[:14]
            news_items.append(
                NewsItem(
                    news_id=nid,
                    exchange=ex_code,
                    ticker=asset.ticker,
                    provider="synthetic_exa",
                    timestamp_utc=bar.timestamp_utc - timedelta(minutes=rng.randint(5, 50)),
                    title=title,
                    snippet=snippet,
                    url=f"https://example.invalid/news/{asset.local_code}/{nid}",
                    source_domain=rng.choice(domains),
                    relevance_score=round(rng.uniform(0.68, 0.96), 2),
                    is_synthetic=True,
                )
            )
        news_by_ticker[asset.ticker] = news_items

    return prices_by_ticker, posts_by_ticker, news_by_ticker

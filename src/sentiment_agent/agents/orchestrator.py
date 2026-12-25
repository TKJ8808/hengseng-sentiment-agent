"""End-to-end agentic pipeline orchestrator."""

from __future__ import annotations

__author__ = "Tarun Kumar Jain"
__copyright__ = "Copyright (c) 2026 Tarun Kumar Jain (TKJ8808)"
__provenance__ = "sha256:75c830b2a4f3dc2bf6c323ea37bd202682dbaea5a49ee47f67d51e9ef620e6a0"

import logging
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from sentiment_agent.agents.debate import run_ticker_debate
from sentiment_agent.agents.entropy import compute_entropy_profile
from sentiment_agent.agents.extractor import SentimentExtractor
from sentiment_agent.agents.knowledge_graph import build_knowledge_graph
from sentiment_agent.agents.macro_events import build_macro_context
from sentiment_agent.agents.risk_committee import build_trade_ticket
from sentiment_agent.agents.smc import compute_smc_analysis
from sentiment_agent.agents.technicals import compute_support_resistance
from sentiment_agent.config import RuntimeSettings, UniverseConfig
from sentiment_agent.ingestion.apify_client import ApifyRunner
from sentiment_agent.ingestion.hkex_sources import fetch_hkex_social_posts
from sentiment_agent.ingestion.krx_sources import fetch_krx_social_posts
from sentiment_agent.ingestion.market_data import fetch_price_bars
from sentiment_agent.ingestion.news_exa import NewsIngestor
from sentiment_agent.ingestion.sample_data import generate_synthetic_dataset
from sentiment_agent.ingestion.smart_money import build_smart_money_flows
from sentiment_agent.modeling.backtest import run_cost_aware_backtest
from sentiment_agent.modeling.features import build_ticker_feature_frame
from sentiment_agent.modeling.institutional_audit import run_institutional_audit
from sentiment_agent.modeling.predictor import run_walk_forward_and_predict
from sentiment_agent.modeling.quant_lab import build_quant_lab
from sentiment_agent.modeling.strict_ablation import dedup_news_items, run_strict_ablation
from sentiment_agent.models import (
    DirectionLabel,
    NewsItem,
    PositionLabel,
    PostExtraction,
    PriceBar,
    SocialPost,
    TickerSummary,
)
from sentiment_agent.reporting.report_charts import generate_all_charts
from sentiment_agent.reporting.report_html import write_html_report
from sentiment_agent.reporting.report_md import write_markdown_and_exports
from sentiment_agent.utils.text_clean import clean_social_posts
from sentiment_agent.utils.translator import TextTranslator

logger = logging.getLogger(__name__)


def run_pipeline(
    universe: UniverseConfig,
    settings: RuntimeSettings,
    mode: str = "demo",  # "demo" or "live"
    use_llm: bool = False,
    include_telegram: bool = False,
    output_dir: Path | None = None,
) -> Dict[str, Any]:
    """
    Execute all 5 stages of the sentiment price prediction agent:
      1. Ingestion (Apify social + Exa/Tavily news + OHLCV bars, or offline synthetic demo)
      2. Cleaning (UTC alignment, dedup, spam/shill filtering, engagement weighting)
      3. Multilingual Extraction (sentiment, direction, position, catalysts, crowd targets)
      4. Modeling & Validation (causal feature panel, walk-forward CV, ablation, n+1 forecast)
      5. Visual Reporting (interactive HTML, Markdown, PNG charts, CSV/JSON, run manifest)
    """
    out_dir = output_dir or settings.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    is_demo = mode == "demo"
    actor_runs: List[Dict[str, Any]] = []

    if is_demo:
        logger.info("Running pipeline in OFFLINE DEMO mode (deterministic synthetic dataset).")
        prices_by_ticker, raw_posts_by_ticker, news_by_ticker = generate_synthetic_dataset(
            universe=universe, seed=universe.project.random_seed
        )
    else:
        if not settings.has_live_scraping:
            raise RuntimeError("APIFY_TOKEN is required for live mode. Configure `.env` or run `demo`.")
        if not (settings.has_exa or settings.has_tavily):
            raise RuntimeError("EXA_API_KEY (or TAVILY_API_KEY) is required for live mode.")

        runner = ApifyRunner(token=settings.apify_token, cache_dir=settings.cache_dir)
        news_ingestor = NewsIngestor(
            exa_api_key=settings.exa_api_key,
            tavily_api_key=settings.tavily_api_key,
            cache_dir=settings.cache_dir,
        )
        prices_by_ticker = {}
        raw_posts_by_ticker = {}
        news_by_ticker = {}

        for ex_code, ex_cfg, asset in universe.all_assets():
            logger.info("Ingesting %s (%s)...", asset.ticker, ex_code)
            prices_by_ticker[asset.ticker] = fetch_price_bars(
                asset.ticker,
                ex_code,
                lookback_days=settings.lookback_days,
                interval=settings.bar_interval,
                cache_dir=settings.cache_dir,
            )
            if ex_code == "HKEX":
                raw_posts_by_ticker[asset.ticker] = fetch_hkex_social_posts(
                    runner, ex_cfg, asset, universe.actors,
                    lookback_days=settings.lookback_days,
                    include_telegram=include_telegram,
                )
            else:
                raw_posts_by_ticker[asset.ticker] = fetch_krx_social_posts(
                    runner, ex_cfg, asset, universe.actors,
                    lookback_days=settings.lookback_days,
                    include_telegram=include_telegram,
                )
            news_by_ticker[asset.ticker] = news_ingestor.fetch(
                ex_code, asset, lookback_days=settings.lookback_days
            )
        actor_runs = runner.actor_runs

    extractor = SentimentExtractor(
        gemini_api_key=settings.gemini_api_key,
        gemini_model=settings.gemini_model,
        openai_api_key=settings.openai_api_key,
        openai_model=settings.openai_model,
        openai_base_url=settings.openai_base_url,
        use_llm=use_llm and settings.has_llm,
    )

    feature_frames: List[pd.DataFrame] = []
    cleaned_posts_map: Dict[str, List[SocialPost]] = {}
    social_ext_map: Dict[str, Dict[str, PostExtraction]] = {}
    news_ext_map: Dict[str, List[PostExtraction]] = {}
    spam_counts: Dict[str, int] = {}
    dup_counts: Dict[str, int] = {}

    for ex_code, ex_cfg, asset in universe.all_assets():
        bars = prices_by_ticker.get(asset.ticker, [])
        if not bars:
            logger.warning("No price bars for %s; skipping.", asset.ticker)
            continue
        ref_price = bars[-1].close
        valid_posts, n_dup, n_spam = clean_social_posts(raw_posts_by_ticker.get(asset.ticker, []))
        cleaned_posts_map[asset.ticker] = valid_posts
        dup_counts[asset.ticker] = n_dup
        spam_counts[asset.ticker] = n_spam

        deduped_news, _n_news_dup = dedup_news_items(news_by_ticker.get(asset.ticker, []))
        news_by_ticker[asset.ticker] = deduped_news
        s_exts = extractor.extract_social_batch(valid_posts, ref_price=ref_price, local_code=asset.local_code)
        n_exts = extractor.extract_news_batch(deduped_news, ref_price=ref_price, local_code=asset.local_code)
        s_ext_by_id = {e.item_id: e for e in s_exts}
        social_ext_map[asset.ticker] = s_ext_by_id
        news_ext_map[asset.ticker] = n_exts

        ff = build_ticker_feature_frame(
            ticker=asset.ticker,
            exchange=ex_code,
            bars=bars,
            social_posts=valid_posts,
            social_extractions=s_ext_by_id,
            news_extractions=n_exts,
        )
        if not ff.empty:
            feature_frames.append(ff)

    if not feature_frames:
        raise RuntimeError("No valid feature frames produced across the universe.")

    panel_df = pd.concat(feature_frames, ignore_index=True)
    wf = run_walk_forward_and_predict(
        panel_df=panel_df,
        exchange_map=universe.exchanges,
        interval=universe.project.bar_interval,
        n_splits=5,
        random_seed=universe.project.random_seed,
    )
    backtest = run_cost_aware_backtest(
        oos_df=wf.oos_predictions_df,
        pred_col="pred_sent_ensemble",
        interval=universe.project.bar_interval,
        seed=universe.project.random_seed,
    )
    macro_ctx = build_macro_context(
        universe=universe,
        posts_by_ticker=cleaned_posts_map,
        news_by_ticker=news_by_ticker,
        tavily_api_key=settings.tavily_api_key,
        cache_dir=settings.cache_dir,
        live=not is_demo,
    )
    kg_payload = build_knowledge_graph(
        ticker_events={r.ticker: r.event_shock_score for r in macro_ctx.ticker_macro_risk},
        global_risk_score=macro_ctx.global_risk_score,
        macro_events=macro_ctx.events,
    )
    macro_risk_by_ticker = {r.ticker: r for r in macro_ctx.ticker_macro_risk}

    # Assemble per-ticker summaries (last `lookback_days` window metrics for report)
    summaries: List[TickerSummary] = []
    # Cross-ticker buzz baseline for buzz z-score
    mention_counts_all = [len(cleaned_posts_map.get(a.ticker, [])) for _, _, a in universe.all_assets()]
    buzz_mu = float(np.mean(mention_counts_all)) if mention_counts_all else 0.0
    buzz_sd = float(np.std(mention_counts_all)) if np.std(mention_counts_all) > 0 else 1.0

    for ex_code, ex_cfg, asset in universe.all_assets():
        if asset.ticker not in wf.ticker_predictions:
            continue
        bars = prices_by_ticker[asset.ticker]
        posts = cleaned_posts_map[asset.ticker]
        s_ext = social_ext_map[asset.ticker]
        n_ext = news_ext_map[asset.ticker]
        news_list = news_by_ticker.get(asset.ticker, [])
        digits = 0 if ex_cfg.currency == "KRW" else 2

        end_ts = bars[-1].timestamp_utc
        recent_cutoff = end_ts - timedelta(days=universe.project.lookback_days)
        vel_cutoff = end_ts - timedelta(hours=48)

        recent_posts = [p for p in posts if p.timestamp_utc >= recent_cutoff] or posts
        recent_news = [n for n in news_list if n.timestamp_utc >= recent_cutoff] or news_list
        recent_news_ext = [e for e in n_ext if e.timestamp_utc >= recent_cutoff] or n_ext

        weights = [max(0.05, p.engagement_weight) for p in recent_posts if p.post_id in s_ext]
        scores = [s_ext[p.post_id].sentiment_score for p in recent_posts if p.post_id in s_ext]
        w_sent = float(np.average(scores, weights=weights)) if weights else 0.0
        raw_sent = float(np.mean(scores)) if scores else 0.0
        n_sent = float(np.mean([e.sentiment_score for e in recent_news_ext])) if recent_news_ext else 0.0
        combined = 0.72 * w_sent + 0.28 * n_sent

        s_recent_48 = [s_ext[p.post_id].sentiment_score for p in recent_posts if p.post_id in s_ext and p.timestamp_utc >= vel_cutoff]
        s_prior = [s_ext[p.post_id].sentiment_score for p in recent_posts if p.post_id in s_ext and p.timestamp_utc < vel_cutoff]
        velocity = (float(np.mean(s_recent_48)) if s_recent_48 else w_sent) - (float(np.mean(s_prior)) if s_prior else w_sent)

        # Bull/bear/positions/catalysts
        pos_counter: Counter[str] = Counter()
        cat_counter: Counter[str] = Counter()
        crowd_prices: List[float] = []
        bull_posts: List[tuple[float, str]] = []
        bear_posts: List[tuple[float, str]] = []
        src_counter: Counter[str] = Counter()
        n_bull = n_bear = 0

        for p in recent_posts:
            src_counter[p.source] += 1
            ext = s_ext.get(p.post_id)
            if not ext:
                continue
            if ext.direction == "BULLISH":
                n_bull += 1
                bull_posts.append((ext.sentiment_score * p.engagement_weight, p.text))
            elif ext.direction == "BEARISH":
                n_bear += 1
                bear_posts.append((-ext.sentiment_score * p.engagement_weight, p.text))
            if ext.position != "UNKNOWN":
                pos_counter[ext.position] += 1
            crowd_prices.extend(ext.mentioned_prices)
            for c in ext.catalysts:
                cat_counter[c] += 1

        dom_pos: PositionLabel = pos_counter.most_common(1)[0][0] if pos_counter else "UNKNOWN"  # type: ignore[assignment]
        direction: DirectionLabel = "BULLISH" if combined >= 0.10 else ("BEARISH" if combined <= -0.10 else "NEUTRAL")
        bb_ratio = round((n_bull + 0.5) / (n_bear + 0.5), 2)
        euphoria = round(max(0.0, min(100.0, 50.0 + 50.0 * w_sent + 6.0 * ((len(posts) - buzz_mu) / buzz_sd))), 1)

        # 10d price change
        cutoff_bar_idx = next((i for i, b in enumerate(bars) if b.timestamp_utc >= recent_cutoff), 0)
        start_px = bars[cutoff_bar_idx].close
        cur_px = bars[-1].close
        chg_10d = ((cur_px / start_px) - 1.0) * 100.0 if start_px > 0 else 0.0

        sr = compute_support_resistance(bars, crowd_mentioned_prices=crowd_prices, currency=ex_cfg.currency)
        smc = compute_smc_analysis(bars, currency=ex_cfg.currency)
        bull_posts.sort(reverse=True)
        bear_posts.sort(reverse=True)
        top_news = max(recent_news, key=lambda n: n.relevance_score).title if recent_news else ""

        summaries.append(
            TickerSummary(
                ticker=asset.ticker,
                local_code=asset.local_code,
                asset_name=asset.name,
                local_name=asset.local_name,
                exchange=ex_code,
                currency=ex_cfg.currency,
                sector=asset.sector,
                current_price=round(cur_px, digits),
                change_10d_pct=round(chg_10d, 2),
                social_mentions=len(recent_posts),
                unique_posts=len(posts),
                spam_filtered_count=spam_counts.get(asset.ticker, 0),
                news_count=len(recent_news),
                source_breakdown=dict(src_counter),
                weighted_sentiment=round(w_sent, 3),
                raw_sentiment=round(raw_sent, 3),
                news_sentiment=round(n_sent, 3),
                combined_sentiment=round(combined, 3),
                sentiment_velocity=round(velocity, 3),
                retail_news_divergence=round(w_sent - n_sent, 3),
                buzz_zscore=round((len(posts) - buzz_mu) / buzz_sd, 2),
                direction=direction,
                dominant_position=dom_pos,
                position_breakdown=dict(pos_counter),
                bull_bear_ratio=bb_ratio,
                euphoria_panic_index=euphoria,
                sr_levels=sr,
                smc=smc,
                prediction=wf.ticker_predictions[asset.ticker],
                sample_bullish_post=bull_posts[0][1][:220] if bull_posts else "",
                sample_bearish_post=bear_posts[0][1][:220] if bear_posts else "",
                sample_news_headline=top_news[:200],
                top_catalysts=[k for k, _ in cat_counter.most_common(4)],
                data_mode="demo" if is_demo else "live",
            )
        )

    run_sync_utc = datetime.now(timezone.utc).isoformat()
    apify_last_utc = max(
        (p.timestamp_utc for plist in cleaned_posts_map.values() for p in plist),
        default=datetime.now(timezone.utc),
    ).isoformat()
    news_last_utc = max(
        (n.timestamp_utc for nlist in news_by_ticker.values() for n in nlist),
        default=datetime.now(timezone.utc),
    ).isoformat()
    price_last_utc = max(
        (b.timestamp_utc for blist in prices_by_ticker.values() for b in blist),
        default=datetime.now(timezone.utc),
    ).isoformat()

    # Build rich per-ticker interactive dashboard payload (compact for fast single-file HTML)
    translator = TextTranslator(
        cache_path=settings.cache_dir / "translations.json",
        enabled=not is_demo,
    )
    summary_by_ticker = {s.ticker: s for s in summaries}
    quant_lab = build_quant_lab(
        panel_df=panel_df,
        oos_df=wf.oos_predictions_df,
        summaries=summaries,
        macro_events=macro_ctx.events,
        ledger_path=(None if is_demo else (settings.cache_dir.parent / "memory" / "predictions_ledger.jsonl")),
    )
    smart_money = build_smart_money_flows(
        summaries=summaries,
        cache_dir=settings.cache_dir,
        live=not is_demo,
    )
    inst_audit = run_institutional_audit(
        panel_df=panel_df,
        oos_df=wf.oos_predictions_df,
        n_trials=6,
    )
    strict_ablation = run_strict_ablation(
        oos_df=wf.oos_predictions_df,
        panel_df=panel_df,
        seed=universe.project.random_seed,
    )
    entropy_by_ticker: Dict[str, Dict[str, Any]] = {}
    debate_by_ticker: Dict[str, Dict[str, Any]] = {}
    trade_tickets_by_ticker: Dict[str, Dict[str, Any]] = {}
    sm_by_ticker = {x.ticker: x for x in smart_money}
    conf_by_ticker = {b.ticker: b for b in quant_lab.conformal_bands}
    ticker_details: Dict[str, Dict[str, Any]] = {}
    all_sources_seen: set[str] = set()
    for ex_code, ex_cfg, asset in universe.all_assets():
        if asset.ticker not in wf.ticker_predictions:
            continue
        digits = 0 if ex_cfg.currency == "KRW" else 2
        bars = sorted(prices_by_ticker[asset.ticker], key=lambda b: b.timestamp_utc)
        end_ts = bars[-1].timestamp_utc
        recent_cutoff = end_ts - timedelta(days=universe.project.lookback_days)
        recent_bars = [b for b in bars if b.timestamp_utc >= recent_cutoff] or bars[-55:]

        # Map bar-level causal social sentiment from feature panel
        t_panel = panel_df[panel_df["ticker"] == asset.ticker].copy()
        bar_sent_lookup = {
            row["timestamp_utc"].isoformat(): round(float(row["sent_social_raw"]), 3)
            for _, row in t_panel.iterrows()
        }
        ohlc_series = [
            {
                "t": b.timestamp_utc.strftime("%Y-%m-%dT%H:%MZ"),
                "d": b.timestamp_utc.strftime("%Y-%m-%d"),
                "o": round(b.open, digits),
                "h": round(b.high, digits),
                "l": round(b.low, digits),
                "c": round(b.close, digits),
                "v": int(b.volume),
                "s": bar_sent_lookup.get(b.timestamp_utc.isoformat(), 0.0),
            }
            for b in recent_bars
        ]

        posts_list = cleaned_posts_map[asset.ticker]
        s_ext_map = social_ext_map[asset.ticker]
        recent_posts = [p for p in posts_list if p.timestamp_utc >= recent_cutoff] or posts_list
        # Pre-translate top 10 highest-engagement non-English posts per ticker for instant offline reading
        top_ids_for_tr = {
            p.post_id
            for p in sorted(
                recent_posts,
                key=lambda x: x.likes + 2 * x.reposts + x.replies + round(x.views * 0.02),
                reverse=True,
            )[:10]
        }
        compact_posts = []
        for p in recent_posts:
            ext = s_ext_map.get(p.post_id)
            if not ext:
                continue
            all_sources_seen.add(p.source)
            eng_raw = int(p.likes + 2 * p.reposts + p.replies + round(p.views * 0.02))
            snippet = p.text[:240]
            txt_en = (
                translator.translate(snippet, target="en", source_lang=p.language)
                if (p.language != "en" and p.post_id in top_ids_for_tr)
                else (snippet if p.language == "en" else "")
            )
            compact_posts.append(
                {
                    "id": p.post_id,
                    "src": p.source,
                    "lang": p.language,
                    "t": p.timestamp_utc.strftime("%Y-%m-%dT%H:%MZ"),
                    "d": p.timestamp_utc.strftime("%Y-%m-%d"),
                    "txt": snippet,
                    "txt_en": txt_en,
                    "auth": p.author,
                    "flw": int(p.author_followers),
                    "likes": int(p.likes),
                    "rep": int(p.reposts),
                    "views": int(p.views),
                    "eng": eng_raw,
                    "w": round(float(p.engagement_weight), 3),
                    "s": round(float(ext.sentiment_score), 3),
                    "dir": ext.direction,
                    "pos": ext.position,
                    "url": p.url,
                }
            )

        n_list = news_by_ticker.get(asset.ticker, [])
        n_ext_by_id = {e.item_id: e for e in news_ext_map[asset.ticker]}
        recent_news = [n for n in n_list if n.timestamp_utc >= recent_cutoff] or n_list
        compact_news = []
        for n in recent_news:
            ext = n_ext_by_id.get(n.news_id)
            sc = round(float(ext.sentiment_score), 3) if ext else 0.0
            dr = ext.direction if ext else "NEUTRAL"
            all_sources_seen.add("exa_news")
            compact_news.append(
                {
                    "src": "exa_news",
                    "prov": n.provider,
                    "t": n.timestamp_utc.strftime("%Y-%m-%dT%H:%MZ"),
                    "d": n.timestamp_utc.strftime("%Y-%m-%d"),
                    "title": n.title[:220],
                    "dom": n.source_domain,
                    "url": n.url,
                    "rel": round(float(n.relevance_score), 2),
                    "s": sc,
                    "dir": dr,
                }
            )

        # Out-of-sample actual vs predicted series for zero-leakage inspection
        t_oos = wf.oos_predictions_df[wf.oos_predictions_df["ticker"] == asset.ticker].sort_values("timestamp_utc")
        oos_series = [
            {
                "t": row["timestamp_utc"].strftime("%Y-%m-%dT%H:%MZ"),
                "act": round(float(row["close"]) * (1.0 + float(row["target_ret_next"])), digits),
                "pred": round(float(row["close"]) * (1.0 + float(row["pred_sent_ensemble"])), digits),
                "naive": round(float(row["close"]), digits),
                "act_ret": round(float(row["target_ret_next"]) * 100.0, 3),
                "pred_ret": round(float(row["pred_sent_ensemble"]) * 100.0, 3),
            }
            for _, row in t_oos.iterrows()
        ]

        entropy_profile = compute_entropy_profile(
            ticker=asset.ticker,
            posts=recent_posts,
            news_items=recent_news,
            post_sentiments={pid: ext.sentiment_score for pid, ext in s_ext_map.items()},
        )
        debate_posts = [
            {
                "post_id": p.post_id,
                "source": p.source,
                "timestamp_utc": p.timestamp_utc,
                "text": p.text,
                "sentiment_score": s_ext_map[p.post_id].sentiment_score,
                "engagement_weight": float(p.engagement_weight),
            }
            for p in recent_posts
            if p.post_id in s_ext_map
        ]
        debate_news = [
            {
                "news_id": n.news_id,
                "source_domain": n.source_domain or n.provider,
                "timestamp_utc": n.timestamp_utc,
                "title": n.title,
                "snippet": n.snippet,
                "sentiment_score": n_ext_by_id[n.news_id].sentiment_score if n.news_id in n_ext_by_id else 0.0,
            }
            for n in recent_news
        ]
        t_summary = summary_by_ticker[asset.ticker]
        debate_res = run_ticker_debate(
            summary=t_summary,
            posts=debate_posts,
            news=debate_news,
            smc=t_summary.smc,
            entropy=entropy_profile,
            contagion=kg_payload.contagion.get(asset.ticker),
            macro_risk=macro_risk_by_ticker.get(asset.ticker),
            global_regime=macro_ctx.regime,
        )
        debate_dict = debate_res.model_dump(mode="json")
        ticket_res = build_trade_ticket(
            summary=t_summary,
            debate=debate_dict,
            entropy=entropy_profile,
            smart_money=sm_by_ticker.get(asset.ticker),
            conformal_band=conf_by_ticker.get(asset.ticker),
            global_regime=macro_ctx.regime,
            cw_significant=strict_ablation.clark_west_sent_vs_tech.significant_p05,
            dsr_significant=inst_audit.dsr_significant,
        )
        ticket_dict = ticket_res.model_dump(mode="json")
        entropy_by_ticker[asset.ticker] = entropy_profile
        debate_by_ticker[asset.ticker] = debate_dict
        trade_tickets_by_ticker[asset.ticker] = ticket_dict

        ticker_details[asset.ticker] = {
            "ohlc": ohlc_series,
            "posts": compact_posts,
            "news": compact_news,
            "oos_series": oos_series,
            "oos_metrics": [m.model_dump() for m in wf.per_ticker_metrics.get(asset.ticker, [])],
            "entropy": entropy_profile,
            "debate": debate_dict,
            "trade_ticket": ticket_dict,
        }

    translator.save()

    sync_meta = {
        "pipeline_run_utc": run_sync_utc,
        "apify_last_post_utc": apify_last_utc,
        "news_last_item_utc": news_last_utc,
        "price_last_bar_utc": price_last_utc,
        "available_sources": sorted(all_sources_seen),
    }

    actors_dict = {k: v.model_dump() for k, v in universe.actors.items()}
    run_manifest = {
        "generated_at_utc": run_sync_utc,
        "mode": mode,
        "lookback_days": universe.project.lookback_days,
        "bar_interval": universe.project.bar_interval,
        "exchanges": {k: v.primary_sources for k, v in universe.exchanges.items()},
        "actors_configured": actors_dict,
        "actor_runs_executed": actor_runs,
        "news_provider": "synthetic_exa" if is_demo else ("exa" if settings.has_exa else "tavily"),
        "extractor": f"llm" if (use_llm and settings.has_llm) else "lexicon-multilingual-v1",
        "walk_forward_metrics": [m.model_dump() for m in wf.metrics_table],
        "per_ticker_metrics": {k: [m.model_dump() for m in v] for k, v in wf.per_ticker_metrics.items()},
        "best_model": wf.best_model_name,
        "horizon_note": wf.horizon_note,
        "cost_aware_backtest": backtest.model_dump(exclude={"equity_curve"}),
        "macro_regime": {
            "global_risk_score": macro_ctx.global_risk_score,
            "regime": macro_ctx.regime,
            "n_cross_assets": len(macro_ctx.cross_assets),
            "n_events": len(macro_ctx.events),
        },
        "knowledge_graph": {
            "n_nodes": len(kg_payload.nodes),
            "n_edges": len(kg_payload.edges),
            "hub_shocks": kg_payload.hub_shocks,
        },
        "entropy_summary": {
            t: {
                "herding_score": e["herding_score"],
                "herding_label": e["herding_label"],
                "contrarian_warning": e["contrarian_warning"],
                "burst_detected": e["burst_detected"],
                "lead_lag_label": e["lead_lag_label"],
            }
            for t, e in entropy_by_ticker.items()
        },
        "debate_summary": {
            t: {
                "arbiter_verdict": d["arbiter_verdict"],
                "conviction_score": d["conviction_score"],
                "preferred_stance": d["preferred_stance"],
            }
            for t, d in debate_by_ticker.items()
        },
        "trade_tickets_summary": {
            t: {
                "decision": tk["decision"],
                "action": tk["action"],
                "max_position_pct": tk["max_position_pct"],
                "entry_price": tk["entry_price"],
                "stop_loss_price": tk["stop_loss_price"],
                "target_price": tk["target_price"],
                "risk_reward_ratio": tk["risk_reward_ratio"],
            }
            for t, tk in trade_tickets_by_ticker.items()
        },
        "quant_lab": {
            "meta_enabled": quant_lab.meta_enabled,
            "meta_baseline_trades": quant_lab.meta_baseline_trades,
            "meta_gated_trades": quant_lab.meta_gated_trades,
            "meta_gated_net_pct": quant_lab.meta_gated_net_pct,
            "conformal_empirical_cov_pct": quant_lab.conformal_empirical_cov_pct,
            "brier_score": quant_lab.brier_score,
            "ece": quant_lab.ece,
            "ledger_total_logged": quant_lab.ledger_total_logged,
            "n_event_study_cats": len(quant_lab.event_study),
        },
        "smart_money_live_count": sum(1 for x in smart_money if x.status == "live"),
        "institutional_audit": inst_audit.model_dump(mode="json"),
        "strict_ablation": strict_ablation.model_dump(mode="json"),
        "provenance": {
            "author": __author__,
            "github": "TKJ8808",
            "fingerprint": __provenance__,
        },
        "sync_meta": sync_meta,
    }

    chart_paths = generate_all_charts(summaries, wf.metrics_table, wf.feature_importance, prices_by_ticker, out_dir)
    html_path = write_html_report(
        output_path=out_dir / "report.html",
        summaries=summaries,
        metrics=wf.metrics_table,
        feature_importance=wf.feature_importance,
        prices_by_ticker=prices_by_ticker,
        actors=actors_dict,
        horizon_note=wf.horizon_note,
        lookback_days=universe.project.lookback_days,
        is_demo=is_demo,
        ticker_details=ticker_details,
        sync_meta=sync_meta,
        per_ticker_metrics=wf.per_ticker_metrics,
        backtest=backtest,
        macro_context=macro_ctx,
        knowledge_graph=kg_payload,
        quant_lab=quant_lab,
        smart_money=smart_money,
        inst_audit=inst_audit,
    )
    export_paths = write_markdown_and_exports(
        output_dir=out_dir,
        summaries=summaries,
        metrics=wf.metrics_table,
        actors=actors_dict,
        horizon_note=wf.horizon_note,
        is_demo=is_demo,
        run_manifest=run_manifest,
    )

    return {
        "summaries": summaries,
        "metrics": wf.metrics_table,
        "html_report": html_path,
        "charts": chart_paths,
        **export_paths,
    }

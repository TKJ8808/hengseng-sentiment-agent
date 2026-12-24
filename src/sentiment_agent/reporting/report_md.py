"""Markdown executive report plus CSV and JSON data exports."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from sentiment_agent.models import ModelMetrics, TickerSummary


def _fmt_px(val: float | None, currency: str) -> str:
    if val is None:
        return "—"
    return f"₩{int(round(val)):,}" if currency == "KRW" else f"HK${val:.2f}"


def write_markdown_and_exports(
    output_dir: Path,
    summaries: List[TickerSummary],
    metrics: List[ModelMetrics],
    actors: Dict[str, Any],
    horizon_note: str,
    is_demo: bool,
    run_manifest: Dict[str, Any],
) -> Dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    mode_str = "OFFLINE DEMO (Synthetic Data)" if is_demo else "LIVE (Apify + Exa/Tavily)"

    lines: List[str] = [
        "# HengSeng & KRX Sentiment Price Prediction — Executive Report",
        "",
        f"- **Generated (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"- **Mode:** {mode_str}",
        f"- **Assets:** {len(summaries)} (5 HKEX Hang Seng + 5 KRX KOSPI)",
        f"- **Interactive Visual Report:** `reports/report.html`",
        "",
        "![Sentiment Ranking](assets/sentiment_ranking.png)",
        "",
    ]

    for ex_code, title in [
        ("HKEX", "HKEX (Hang Seng) — Ranked by Combined Sentiment"),
        ("KRX", "KRX (KOSPI) — Ranked by Combined Sentiment"),
    ]:
        rows = sorted(
            [s for s in summaries if s.exchange == ex_code],
            key=lambda r: (r.combined_sentiment, r.social_mentions),
            reverse=True,
        )
        lines.extend(
            [
                f"## {title}",
                "",
                "| Rank | Ticker | Name | Price | Mentions | Sentiment | News | Dir | Position | Support / Resistance | n+1 Forecast | 90% Interval |",
                "|---:|---|---|---:|---:|---:|---:|---|---|---|---|---|",
            ]
        )
        for idx, r in enumerate(rows, 1):
            sup = _fmt_px(r.sr_levels.support_levels[0], r.currency) if r.sr_levels.support_levels else "—"
            res = _fmt_px(r.sr_levels.resistance_levels[0], r.currency) if r.sr_levels.resistance_levels else "—"
            lines.append(
                f"| {idx} | `{r.ticker}` | {r.asset_name} | {_fmt_px(r.current_price, r.currency)} "
                f"| {r.social_mentions} | {r.combined_sentiment:+.2f} | {r.news_sentiment:+.2f} "
                f"| **{r.direction}** | {r.dominant_position} | {sup} / {res} "
                f"| {_fmt_px(r.prediction.predicted_close_n1, r.currency)} ({r.prediction.predicted_return_pct:+.2f}%) "
                f"| {_fmt_px(r.prediction.lower_90_pct_price, r.currency)} – {_fmt_px(r.prediction.upper_90_pct_price, r.currency)} |"
            )
        lines.append("")

    lines.extend(
        [
            "## Walk-Forward Out-of-Sample Validation & Ablation",
            "",
            f"> {horizon_note}",
            "",
            "![Model Ablation](assets/model_ablation.png)",
            "",
            "| Model | OOS Bars | MAPE % | MAE | RMSE | Dir. Acc % | Spearman IC | Avg Hit Ret % |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for m in metrics:
        lines.append(
            f"| {m.model_name} | {m.n_oos_samples} | {m.mape_pct:.3f}% | {m.mae:.2f} | {m.rmse:.2f} "
            f"| **{m.directional_accuracy_pct:.2f}%** | {m.spearman_ic:+.4f} | {m.strategy_hit_return_pct:+.4f}% |"
        )
    lines.extend(
        [
            "",
            "![Price Forecast Showcase](assets/price_forecast_showcase.png)",
            "",
            "## Apify Actors Used",
            "",
            "| Source | Actor ID | Description |",
            "|---|---|---|",
        ]
    )
    for src, actor in actors.items():
        lines.append(f"| `{src}` | `{actor['actor_id']}` | {actor['description']} |")
    lines.append("")

    md_path = output_dir / "report.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")

    # Flat CSV export
    csv_rows = []
    for s in summaries:
        csv_rows.append(
            {
                "exchange": s.exchange,
                "ticker": s.ticker,
                "asset_name": s.asset_name,
                "currency": s.currency,
                "current_price": s.current_price,
                "change_10d_pct": s.change_10d_pct,
                "social_mentions": s.social_mentions,
                "spam_filtered": s.spam_filtered_count,
                "news_count": s.news_count,
                "weighted_sentiment": s.weighted_sentiment,
                "news_sentiment": s.news_sentiment,
                "combined_sentiment": s.combined_sentiment,
                "sentiment_velocity": s.sentiment_velocity,
                "retail_news_divergence": s.retail_news_divergence,
                "buzz_zscore": s.buzz_zscore,
                "direction": s.direction,
                "dominant_position": s.dominant_position,
                "euphoria_panic_index": s.euphoria_panic_index,
                "support_1": s.sr_levels.support_levels[0] if s.sr_levels.support_levels else None,
                "resistance_1": s.sr_levels.resistance_levels[0] if s.sr_levels.resistance_levels else None,
                "pivot": s.sr_levels.pivot,
                "crowd_target_median": s.sr_levels.crowd_target_median,
                "rsi_14": s.sr_levels.rsi_14,
                "predicted_close_n1": s.prediction.predicted_close_n1,
                "predicted_return_pct": s.prediction.predicted_return_pct,
                "lower_90_pct_price": s.prediction.lower_90_pct_price,
                "upper_90_pct_price": s.prediction.upper_90_pct_price,
                "data_mode": s.data_mode,
            }
        )
    csv_path = output_dir / "summary.csv"
    pd.DataFrame(csv_rows).to_csv(csv_path, index=False, encoding="utf-8-sig")

    # Full JSON export + Run Manifest
    json_path = output_dir / "summary.json"
    json_path.write_text(
        json.dumps([s.model_dump(mode="json") for s in summaries], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    manifest_path = output_dir / "run_manifest.json"
    manifest_path.write_text(json.dumps(run_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "markdown": md_path,
        "csv": csv_path,
        "json": json_path,
        "manifest": manifest_path,
    }

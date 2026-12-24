"""High-DPI static Matplotlib charts for README and Markdown executive report."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from sentiment_agent.models import ModelMetrics, PriceBar, TickerSummary

_BG = "#0f172a"
_CARD = "#1e293b"
_TEXT = "#e2e8f0"
_MUTED = "#94a3b8"
_GRID = "#334155"
_BULL = "#10b981"
_BEAR = "#f43f5e"
_NEU = "#f59e0b"
_ACCENT = "#38bdf8"


def _style_ax(ax: plt.Axes) -> None:
    ax.set_facecolor(_CARD)
    ax.tick_params(colors=_MUTED, labelsize=9)
    for spine in ax.spines.values():
        spine.set_color(_GRID)
    ax.grid(True, color=_GRID, linestyle="--", linewidth=0.5, alpha=0.6)


def _dir_color(direction: str) -> str:
    if direction == "BULLISH":
        return _BULL
    if direction == "BEARISH":
        return _BEAR
    return _NEU


def generate_all_charts(
    summaries: List[TickerSummary],
    metrics: List[ModelMetrics],
    feature_importance: List[Tuple[str, float]],
    prices_by_ticker: Dict[str, List[PriceBar]],
    output_dir: Path,
) -> Dict[str, Path]:
    assets_dir = output_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    saved: Dict[str, Path] = {}

    # 1. Exchange Sentiment vs Social Mentions Overview
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), facecolor=_BG)
    for ax, ex_code in zip(axes, ["HKEX", "KRX"]):
        _style_ax(ax)
        ex_rows = [s for s in summaries if s.exchange == ex_code]
        ex_rows.sort(key=lambda r: r.combined_sentiment)
        y = np.arange(len(ex_rows))
        colors = [_dir_color(r.direction) for r in ex_rows]
        vals = [r.combined_sentiment for r in ex_rows]
        ax.barh(y, vals, color=colors, height=0.58, alpha=0.92)
        ax.axvline(0, color=_TEXT, linewidth=0.9, alpha=0.7)
        ax.set_yticks(y)
        ax.set_yticklabels([f"{r.ticker}\n({r.social_mentions} posts)" for r in ex_rows], color=_TEXT, fontsize=9)
        ax.set_xlim(-1.05, 1.05)
        ax.set_xlabel("Combined Sentiment Score (-1 Bearish to +1 Bullish)", color=_MUTED, fontsize=9)
        ax.set_title(f"{ex_code} — Sentiment & Social Volume", color=_TEXT, fontsize=11, fontweight="bold", pad=10)
        for idx, r in enumerate(ex_rows):
            label_txt = f"{r.combined_sentiment:+.2f} | n+1: {r.prediction.predicted_return_pct:+.2f}%"
            if abs(r.combined_sentiment) >= 0.48:
                # Place label cleanly inside wide bars so it never clips the y-axis
                offset = -0.03 if r.combined_sentiment > 0 else 0.03
                ha = "right" if r.combined_sentiment > 0 else "left"
                ax.text(r.combined_sentiment + offset, idx, label_txt, va="center", ha=ha, color="#06101e", fontsize=7.8, fontweight="bold")
            else:
                offset = 0.03 if r.combined_sentiment >= 0 else -0.03
                ha = "left" if r.combined_sentiment >= 0 else "right"
                ax.text(r.combined_sentiment + offset, idx, label_txt, va="center", ha=ha, color=_TEXT, fontsize=7.8)
    fig.suptitle("Multi-Source Social & News Sentiment Ranking by Exchange", color=_TEXT, fontsize=13, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    p1 = assets_dir / "sentiment_ranking.png"
    fig.savefig(p1, dpi=150, facecolor=_BG)
    plt.close(fig)
    saved["sentiment_ranking"] = p1

    # 2. Walk-Forward Ablation Study + Feature Importance
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8), facecolor=_BG)
    _style_ax(ax1)
    names = [m.model_name.replace(" (Random Walk)", "\n(Random Walk)").replace(" (", "\n(") for m in metrics]
    dir_accs = [m.directional_accuracy_pct for m in metrics]
    ics = [m.spearman_ic for m in metrics]
    x = np.arange(len(names))
    bars = ax1.bar(x, dir_accs, color=[_MUTED, _ACCENT, "#818cf8", _BULL][: len(x)], width=0.55)
    ax1.axhline(50.0, color=_NEU, linestyle="--", linewidth=1.1, label="50% coin-flip baseline")
    ax1.set_xticks(x)
    ax1.set_xticklabels(names, color=_TEXT, fontsize=8.5)
    ax1.set_ylim(0, max(75.0, max(dir_accs, default=50.0) + 12))
    ax1.set_ylabel("Out-of-Sample Directional Accuracy (%)", color=_MUTED, fontsize=9)
    ax1.set_title("Walk-Forward Ablation (OOS Accuracy)", color=_TEXT, fontsize=11, fontweight="bold", pad=10)
    ax1.legend(facecolor=_CARD, edgecolor=_GRID, labelcolor=_TEXT, fontsize=8)
    for b, acc, ic in zip(bars, dir_accs, ics):
        ax1.text(
            b.get_x() + b.get_width() / 2,
            acc + 1.2,
            f"{acc:.1f}%\nIC {ic:+.2f}",
            ha="center",
            va="bottom",
            color=_TEXT,
            fontsize=8,
        )

    _style_ax(ax2)
    top_f = feature_importance[:10][::-1]
    fy = np.arange(len(top_f))
    ax2.barh(fy, [v for _, v in top_f], color=_ACCENT, height=0.6, alpha=0.9)
    ax2.set_yticks(fy)
    ax2.set_yticklabels([k for k, _ in top_f], color=_TEXT, fontsize=8.5)
    ax2.set_xlabel("|Standardized Ridge Coefficient|", color=_MUTED, fontsize=9)
    ax2.set_title("Top 10 Predictive Features (Global)", color=_TEXT, fontsize=11, fontweight="bold", pad=10)
    fig.tight_layout()
    p2 = assets_dir / "model_ablation.png"
    fig.savefig(p2, dpi=150, facecolor=_BG)
    plt.close(fig)
    saved["model_ablation"] = p2

    # 3. Sample Price + S/R + n+1 Forecast Fan (Top-buzzed ticker per exchange)
    picks: List[TickerSummary] = []
    for ex_code in ("HKEX", "KRX"):
        ex_rows = sorted([s for s in summaries if s.exchange == ex_code], key=lambda r: r.social_mentions, reverse=True)
        if ex_rows:
            picks.append(ex_rows[0])
    if picks:
        fig, axes = plt.subplots(1, len(picks), figsize=(13, 4.6), facecolor=_BG)
        if len(picks) == 1:
            axes = [axes]
        for ax, s in zip(axes, picks):
            _style_ax(ax)
            bars_list = prices_by_ticker.get(s.ticker, [])[-60:]
            closes = [b.close for b in bars_list]
            xs = np.arange(len(closes))
            ax.plot(xs, closes, color=_ACCENT, linewidth=1.8, label="Close Price")
            for sup in s.sr_levels.support_levels[:1]:
                ax.axhline(sup, color=_BULL, linestyle=":", linewidth=1.1, label=f"S1: {sup:,.2f}" if s.currency == "HKD" else f"S1: {sup:,.0f}")
            for res in s.sr_levels.resistance_levels[:1]:
                ax.axhline(res, color=_BEAR, linestyle=":", linewidth=1.1, label=f"R1: {res:,.2f}" if s.currency == "HKD" else f"R1: {res:,.0f}")
            nx = len(closes) + 4
            ax.plot([len(closes) - 1, nx], [closes[-1], s.prediction.predicted_close_n1], color=_NEU, linewidth=2.0, linestyle="--", label="n+1 Forecast")
            ax.fill_between(
                [len(closes) - 1, nx],
                [closes[-1], s.prediction.lower_90_pct_price],
                [closes[-1], s.prediction.upper_90_pct_price],
                color=_NEU,
                alpha=0.18,
                label="90% OOS Interval",
            )
            ax.set_title(f"{s.ticker} ({s.asset_name}) — {s.exchange}", color=_TEXT, fontsize=11, fontweight="bold")
            ax.set_xlabel("Recent 1h Trading Bars → n+1 Horizon", color=_MUTED, fontsize=8.5)
            ax.set_ylabel(s.currency, color=_MUTED, fontsize=8.5)
            ax.legend(facecolor=_CARD, edgecolor=_GRID, labelcolor=_TEXT, fontsize=7.5, loc="best")
        fig.tight_layout()
        p3 = assets_dir / "price_forecast_showcase.png"
        fig.savefig(p3, dpi=150, facecolor=_BG)
        plt.close(fig)
        saved["price_forecast_showcase"] = p3

    return saved

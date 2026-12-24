"""Command-line interface for the HengSeng & KRX Sentiment Price Prediction Agent."""

from __future__ import annotations

import logging
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from sentiment_agent.agents.orchestrator import run_pipeline
from sentiment_agent.config import RuntimeSettings, load_universe

app = typer.Typer(help="HKEX (Hang Seng) & KRX Sentiment Price Prediction Pipeline")
console = Console()


def _print_summary(result: dict) -> None:
    summaries = result["summaries"]
    metrics = result["metrics"]

    for ex_code in ("HKEX", "KRX"):
        rows = sorted(
            [s for s in summaries if s.exchange == ex_code],
            key=lambda r: r.combined_sentiment,
            reverse=True,
        )
        t = Table(title=f"{ex_code} Sentiment Leaderboard")
        t.add_column("Ticker", style="bold cyan")
        t.add_column("Name")
        t.add_column("Mentions", justify="right")
        t.add_column("Sentiment", justify="right")
        t.add_column("Direction")
        t.add_column("Position")
        t.add_column("Price", justify="right")
        t.add_column("n+1 Forecast", justify="right")
        for r in rows:
            cur = "₩" if r.currency == "KRW" else "HK$"
            px = f"{cur}{r.current_price:,.0f}" if r.currency == "KRW" else f"{cur}{r.current_price:.2f}"
            pred = f"{cur}{r.prediction.predicted_close_n1:,.0f}" if r.currency == "KRW" else f"{cur}{r.prediction.predicted_close_n1:.2f}"
            d_style = "green" if r.direction == "BULLISH" else ("red" if r.direction == "BEARISH" else "yellow")
            t.add_row(
                r.ticker,
                r.asset_name,
                str(r.social_mentions),
                f"{r.combined_sentiment:+.2f}",
                f"[{d_style}]{r.direction}[/{d_style}]",
                r.dominant_position,
                px,
                f"{pred} ({r.prediction.predicted_return_pct:+.2f}%)",
            )
        console.print(t)

    mt = Table(title="Walk-Forward Out-of-Sample Ablation")
    mt.add_column("Model", style="bold")
    mt.add_column("OOS Bars", justify="right")
    mt.add_column("MAPE %", justify="right")
    mt.add_column("Dir Acc %", justify="right")
    mt.add_column("Spearman IC", justify="right")
    for m in metrics:
        mt.add_row(
            m.model_name,
            str(m.n_oos_samples),
            f"{m.mape_pct:.3f}%",
            f"{m.directional_accuracy_pct:.2f}%",
            f"{m.spearman_ic:+.4f}",
        )
    console.print(mt)

    console.print(f"\n[bold green]Reports written:[/bold green]")
    console.print(f"  Interactive HTML : {result['html_report']}")
    console.print(f"  Markdown Summary : {result['markdown']}")
    console.print(f"  CSV / JSON       : {result['csv']} | {result['json']}")
    console.print(f"  Run Manifest     : {result['manifest']}")


@app.command()
def demo(
    config: Path = typer.Option(Path("config/universe.yaml"), help="Path to universe YAML config."),
    output_dir: Path = typer.Option(Path("reports"), help="Directory for generated reports."),
) -> None:
    """Run the complete pipeline end-to-end offline using deterministic synthetic data."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    universe = load_universe(config)
    settings = RuntimeSettings.from_env()
    result = run_pipeline(universe, settings, mode="demo", use_llm=False, output_dir=output_dir)
    _print_summary(result)


@app.command()
def run(
    config: Path = typer.Option(Path("config/universe.yaml"), help="Path to universe YAML config."),
    output_dir: Path = typer.Option(Path("reports"), help="Directory for generated reports."),
    use_llm: bool = typer.Option(False, help="Enable Gemini/OpenAI structured extraction if key is set."),
    include_telegram: bool = typer.Option(False, help="Also scrape optional public Telegram channels via Apify."),
) -> None:
    """Run the LIVE pipeline using Apify social scrapers, Exa/Tavily news, and Yahoo Finance OHLCV."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    universe = load_universe(config)
    settings = RuntimeSettings.from_env()
    result = run_pipeline(
        universe,
        settings,
        mode="live",
        use_llm=use_llm,
        include_telegram=include_telegram,
        output_dir=output_dir,
    )
    _print_summary(result)


@app.command()
def actors(
    config: Path = typer.Option(Path("config/universe.yaml"), help="Path to universe YAML config."),
) -> None:
    """Print all configured Apify Actor IDs for submission documentation."""
    universe = load_universe(config)
    t = Table(title="Configured Apify Actor IDs")
    t.add_column("Source", style="cyan")
    t.add_column("Actor ID", style="bold green")
    t.add_column("Description")
    for k, a in universe.actors.items():
        t.add_row(k, a.actor_id, a.description)
    console.print(t)


if __name__ == "__main__":
    app()

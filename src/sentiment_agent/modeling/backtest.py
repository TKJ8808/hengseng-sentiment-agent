"""
Cost-aware out-of-sample portfolio backtest & moving-block bootstrap significance test.

Design principles (inspired by gym-mtsim fee accounting & Orbit anti-overfitting checks):
- Realistic exchange round-trip fees (HKEX: 18 bps, KRX: 22 bps) charged strictly on turnover
- Deadzone threshold so tiny noise predictions stay flat rather than churning fees
- Moving-block bootstrap (preserves serial correlation) for 95% CIs & honest p-values
- Fee-sensitivity sweep (0 -> 25 bps) showing exact drag and breakeven fee level
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

from sentiment_agent.models import BacktestSummary, BootstrapTestResult

# Round-trip transaction cost estimates in basis points (commission + stamp/tx tax + slippage)
DEFAULT_RT_FEES_BPS: Dict[str, float] = {
    "HKEX": 18.0,
    "KRX": 22.0,
}


def _max_drawdown_pct(equity: np.ndarray) -> float:
    if len(equity) == 0:
        return 0.0
    peaks = np.maximum.accumulate(equity)
    dd = (equity - peaks) / np.where(peaks <= 0, 1.0, peaks)
    return round(float(np.min(dd) * 100.0), 2)


def _moving_block_bootstrap(
    values: np.ndarray,
    block_size: int = 6,
    n_boot: int = 1000,
    seed: int = 42,
) -> np.ndarray:
    """Resample contiguous blocks with replacement to preserve autocorrelation."""
    n = len(values)
    if n == 0:
        return np.array([0.0])
    b = max(1, min(block_size, n))
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / b))
    starts_max = max(1, n - b + 1)
    means = np.empty(n_boot, dtype=float)
    for k in range(n_boot):
        starts = rng.integers(0, starts_max, size=n_blocks)
        idx = np.concatenate([np.arange(s, s + b) for s in starts])[:n]
        means[k] = float(np.mean(values[idx]))
    return means


def _simulate_equity_at_fee(
    oos_df: pd.DataFrame,
    pred_col: str,
    threshold: float,
    fee_override_bps: float | None = None,
) -> tuple[pd.DataFrame, float, float, int]:
    """
    Simulate equal-weight cross-sectional portfolio across UTC timestamps.
    Returns (bar_df, total_fees_pct, win_rate_pct, trade_count).
    """
    df = oos_df.sort_values(["ticker", "timestamp_utc"]).copy()
    raw_pred = df[pred_col].to_numpy(dtype=float)
    # Ternary signal: +1 long, -1 short, 0 flat inside deadzone
    sig = np.where(raw_pred >= threshold, 1.0, np.where(raw_pred <= -threshold, -1.0, 0.0))
    df["pos"] = sig
    df["prev_pos"] = df.groupby("ticker")["pos"].shift(1).fillna(0.0)
    df["turnover"] = (df["pos"] - df["prev_pos"]).abs()

    if fee_override_bps is None:
        rt_bps = df["exchange"].map(DEFAULT_RT_FEES_BPS).fillna(20.0).to_numpy(dtype=float)
    else:
        rt_bps = np.full(len(df), float(fee_override_bps), dtype=float)
    # Half of round-trip bps per 1.0 unit of one-way turnover
    cost = df["turnover"].to_numpy(dtype=float) * (rt_bps / 2.0) * 1e-4

    realized = df["target_ret_next"].to_numpy(dtype=float)
    df["gross_ret"] = df["pos"].to_numpy(dtype=float) * realized
    df["fee_cost"] = cost
    df["net_ret"] = df["gross_ret"] - cost
    df["bh_ret"] = realized

    # Aggregate equal-weight portfolio return per UTC bar
    bar_df = (
        df.groupby("timestamp_utc", as_index=False)[["gross_ret", "net_ret", "fee_cost", "bh_ret"]]
        .mean()
        .sort_values("timestamp_utc")
        .reset_index(drop=True)
    )
    total_fees_pct = float(bar_df["fee_cost"].sum() * 100.0)

    active = df[df["pos"] != 0.0]
    win_rate = float((active["gross_ret"] > 0.0).mean() * 100.0) if len(active) > 0 else 0.0
    trade_count = int((df["turnover"] > 0.0).sum())
    return bar_df, round(total_fees_pct, 3), round(win_rate, 1), trade_count


def run_cost_aware_backtest(
    oos_df: pd.DataFrame,
    pred_col: str = "pred_sent_ensemble",
    interval: str = "1h",
    threshold: float = 0.0005,
    n_bootstrap: int = 1000,
    seed: int = 42,
) -> BacktestSummary:
    """Run cost-aware OOS simulation, fee-sensitivity sweep, and block-bootstrap test."""
    if oos_df is None or oos_df.empty:
        return BacktestSummary()

    # Main net simulation with exchange-specific HKEX/KRX fees
    bar_df, total_fees_pct, win_rate_pct, trade_count = _simulate_equity_at_fee(
        oos_df, pred_col=pred_col, threshold=threshold, fee_override_bps=None
    )

    gross_eq = 100.0 * np.cumprod(1.0 + bar_df["gross_ret"].to_numpy(dtype=float))
    net_eq = 100.0 * np.cumprod(1.0 + bar_df["net_ret"].to_numpy(dtype=float))
    bh_eq = 100.0 * np.cumprod(1.0 + bar_df["bh_ret"].to_numpy(dtype=float))

    gross_total_pct = round(float((gross_eq[-1] / 100.0 - 1.0) * 100.0), 2)
    net_total_pct = round(float((net_eq[-1] / 100.0 - 1.0) * 100.0), 2)
    bh_total_pct = round(float((bh_eq[-1] / 100.0 - 1.0) * 100.0), 2)

    bars_per_year = 1386.0 if interval == "1h" else 252.0
    net_arr = bar_df["net_ret"].to_numpy(dtype=float)
    gross_arr = bar_df["gross_ret"].to_numpy(dtype=float)
    net_std = float(np.std(net_arr, ddof=1)) if len(net_arr) > 1 else 0.0
    gross_std = float(np.std(gross_arr, ddof=1)) if len(gross_arr) > 1 else 0.0
    sharpe_net = round(float(np.mean(net_arr) / net_std * np.sqrt(bars_per_year)), 2) if net_std > 1e-12 else 0.0
    sharpe_gross = round(float(np.mean(gross_arr) / gross_std * np.sqrt(bars_per_year)), 2) if gross_std > 1e-12 else 0.0

    # Downsample equity curve gently if huge (keep crisp visual resolution)
    step = max(1, len(bar_df) // 90)
    curve = []
    for i in range(0, len(bar_df), step):
        curve.append(
            {
                "t": bar_df["timestamp_utc"].iloc[i].strftime("%Y-%m-%dT%H:%MZ"),
                "gross": round(float(gross_eq[i]), 3),
                "net": round(float(net_eq[i]), 3),
                "bh": round(float(bh_eq[i]), 3),
            }
        )
    if curve and curve[-1]["t"] != bar_df["timestamp_utc"].iloc[-1].strftime("%Y-%m-%dT%H:%MZ"):
        curve.append(
            {
                "t": bar_df["timestamp_utc"].iloc[-1].strftime("%Y-%m-%dT%H:%MZ"),
                "gross": round(float(gross_eq[-1]), 3),
                "net": round(float(net_eq[-1]), 3),
                "bh": round(float(bh_eq[-1]), 3),
            }
        )

    # Fee sensitivity sweep (0 -> 25 bps round-trip)
    fee_sweep = []
    for fee_bps in (0.0, 5.0, 10.0, 15.0, 20.0, 25.0):
        bdf, _, _, _ = _simulate_equity_at_fee(oos_df, pred_col=pred_col, threshold=threshold, fee_override_bps=fee_bps)
        eq_end = float(np.prod(1.0 + bdf["net_ret"].to_numpy(dtype=float)) - 1.0) * 100.0
        fee_sweep.append({"fee_bps": int(fee_bps), "net_return_pct": round(eq_end, 2)})

    # Moving-block bootstrap significance test on bar-level directional hit & gross return
    hits = (oos_df["target_ret_next"].to_numpy(dtype=float) != 0)
    hit_vals = (
        np.sign(oos_df[pred_col].to_numpy(dtype=float)[hits])
        == np.sign(oos_df["target_ret_next"].to_numpy(dtype=float)[hits])
    ).astype(float)
    obs_acc = float(np.mean(hit_vals) * 100.0) if len(hit_vals) else 50.0
    boot_acc = _moving_block_bootstrap(hit_vals, block_size=6, n_boot=n_bootstrap, seed=seed) * 100.0
    acc_ci_lo = round(float(np.percentile(boot_acc, 2.5)), 2)
    acc_ci_hi = round(float(np.percentile(boot_acc, 97.5)), 2)
    # One-sided p-value: P(bootstrap mean <= 50%)
    p_acc = round(float(np.mean(boot_acc <= 50.0)), 4)

    boot_ret = _moving_block_bootstrap(gross_arr, block_size=6, n_boot=n_bootstrap, seed=seed + 1) * 100.0
    ret_ci_lo = round(float(np.percentile(boot_ret, 2.5)), 4)
    ret_ci_hi = round(float(np.percentile(boot_ret, 97.5)), 4)
    p_ret = round(float(np.mean(boot_ret <= 0.0)), 4)

    if p_acc < 0.05 and obs_acc > 50.0:
        verdict = "SIGNIFICANT (p < 0.05)"
    elif p_acc < 0.10 and obs_acc > 50.0:
        verdict = "MARGINAL (p < 0.10)"
    else:
        verdict = "NOT SIGNIFICANT"

    boot_res = BootstrapTestResult(
        n_bootstrap=n_bootstrap,
        block_size=6,
        obs_dir_acc_pct=round(obs_acc, 2),
        dir_acc_ci95_low=acc_ci_lo,
        dir_acc_ci95_high=acc_ci_hi,
        p_value_dir_acc=p_acc,
        mean_bar_ret_ci95_low_pct=ret_ci_lo,
        mean_bar_ret_ci95_high_pct=ret_ci_hi,
        p_value_return=p_ret,
        verdict=verdict,
    )

    return BacktestSummary(
        model_name="Tech + Sentiment (Ensemble)",
        signal_threshold_bps=round(threshold * 1e4, 1),
        hkex_fee_bps=DEFAULT_RT_FEES_BPS["HKEX"],
        krx_fee_bps=DEFAULT_RT_FEES_BPS["KRX"],
        n_bars=len(bar_df),
        trade_count=trade_count,
        win_rate_pct=win_rate_pct,
        gross_return_pct=gross_total_pct,
        net_return_pct=net_total_pct,
        buy_hold_return_pct=bh_total_pct,
        total_fees_pct=total_fees_pct,
        sharpe_gross=sharpe_gross,
        sharpe_net=sharpe_net,
        max_drawdown_pct=_max_drawdown_pct(net_eq),
        equity_curve=curve,
        fee_sensitivity=fee_sweep,
        bootstrap=boot_res,
    )

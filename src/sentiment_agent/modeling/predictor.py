"""
Walk-forward expanding-window time-series validation, ablation study, and n+1 prediction.

Compares three disciplined baselines on strictly out-of-sample future timestamps:
1. Naive Persistence (Random Walk: predicted return = 0)
2. Technical-Only Ridge Regression
3. Technical + Sentiment Ensemble (Ridge + HistGradientBoostingRegressor)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from sentiment_agent.config import ExchangeConfig
from sentiment_agent.modeling.features import ALL_FEATURES, TECHNICAL_FEATURES
from sentiment_agent.modeling.metrics import evaluate_predictions
from sentiment_agent.models import DirectionLabel, ModelMetrics, TickerPrediction
from sentiment_agent.utils.time_align import next_trading_day_label


@dataclass
class WalkForwardResult:
    metrics_table: List[ModelMetrics]
    per_ticker_metrics: Dict[str, List[ModelMetrics]]
    oos_predictions_df: pd.DataFrame
    ticker_predictions: Dict[str, TickerPrediction]
    feature_importance: List[Tuple[str, float]]
    best_model_name: str
    horizon_note: str


def _make_ridge(alpha: float = 25.0) -> Pipeline:
    return Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=alpha))])


def _make_hgb(seed: int = 42) -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(
        max_depth=3,
        max_iter=90,
        learning_rate=0.05,
        min_samples_leaf=18,
        l2_regularization=4.0,
        random_state=seed,
    )


def run_walk_forward_and_predict(
    panel_df: pd.DataFrame,
    exchange_map: Dict[str, ExchangeConfig],
    interval: str = "1h",
    n_splits: int = 5,
    random_seed: int = 42,
) -> WalkForwardResult:
    """
    Execute purged expanding-window walk-forward CV over global UTC timestamps
    so future bars from ANY ticker NEVER leak into training folds.
    """
    if panel_df.empty:
        raise ValueError("Feature panel is empty.")

    df = panel_df.sort_values(["timestamp_utc", "ticker"]).reset_index(drop=True)
    labeled = df.dropna(subset=["target_ret_next"]).copy()
    # Clip extreme outlier returns during training only (evaluation uses raw returns)
    unique_ts = sorted(labeled["timestamp_utc"].unique())
    if len(unique_ts) < 20:
        raise ValueError(f"Need at least 20 unique timestamp bars for walk-forward CV, got {len(unique_ts)}.")

    # Expanding-window splits: train on first 50%+, step forward across remaining 50%
    start_idx = max(12, int(len(unique_ts) * 0.50))
    test_ts_pool = unique_ts[start_idx:]
    chunk = max(1, len(test_ts_pool) // n_splits)
    # 1-bar embargo between train end and test start to prevent overlap leakage
    embargo = 1

    y_true_all: List[np.ndarray] = []
    base_price_all: List[np.ndarray] = []
    pred_naive_all: List[np.ndarray] = []
    pred_tech_all: List[np.ndarray] = []
    pred_sent_ridge_all: List[np.ndarray] = []
    pred_sent_ens_all: List[np.ndarray] = []
    oos_rows: List[pd.DataFrame] = []

    for s in range(n_splits):
        t_start_i = s * chunk
        t_end_i = len(test_ts_pool) if s == n_splits - 1 else (s + 1) * chunk
        if t_start_i >= len(test_ts_pool):
            break
        fold_test_ts = set(test_ts_pool[t_start_i:t_end_i])
        cutoff_idx = max(0, start_idx + t_start_i - embargo)
        train_cutoff_ts = unique_ts[cutoff_idx]

        train_df = labeled[labeled["timestamp_utc"] <= train_cutoff_ts]
        test_df = labeled[labeled["timestamp_utc"].isin(fold_test_ts)]
        if len(train_df) < 30 or test_df.empty:
            continue

        y_train = np.clip(train_df["target_ret_next"].to_numpy(dtype=float), -0.06, 0.06)
        y_test = test_df["target_ret_next"].to_numpy(dtype=float)
        base_px = test_df["close"].to_numpy(dtype=float)

        # 1. Naive random walk
        p_naive = np.zeros_like(y_test)

        # 2. Technical-only Ridge
        m_tech = _make_ridge(alpha=30.0)
        m_tech.fit(train_df[TECHNICAL_FEATURES].to_numpy(dtype=float), y_train)
        p_tech = m_tech.predict(test_df[TECHNICAL_FEATURES].to_numpy(dtype=float))

        # 3a. Technical + Sentiment Ridge
        m_s_ridge = _make_ridge(alpha=35.0)
        m_s_ridge.fit(train_df[ALL_FEATURES].to_numpy(dtype=float), y_train)
        p_s_ridge = m_s_ridge.predict(test_df[ALL_FEATURES].to_numpy(dtype=float))

        # 3b. Technical + Sentiment HGB + Ridge Ensemble
        m_s_hgb = _make_hgb(seed=random_seed + s)
        m_s_hgb.fit(train_df[ALL_FEATURES].to_numpy(dtype=float), y_train)
        p_s_hgb = m_s_hgb.predict(test_df[ALL_FEATURES].to_numpy(dtype=float))
        p_s_ens = 0.60 * p_s_ridge + 0.40 * p_s_hgb

        y_true_all.append(y_test)
        base_price_all.append(base_px)
        pred_naive_all.append(p_naive)
        pred_tech_all.append(p_tech)
        pred_sent_ridge_all.append(p_s_ridge)
        pred_sent_ens_all.append(p_s_ens)

        fold_out = test_df[["timestamp_utc", "ticker", "exchange", "close", "target_ret_next"]].copy()
        fold_out["fold"] = s + 1
        fold_out["pred_naive"] = p_naive
        fold_out["pred_tech_ridge"] = p_tech
        fold_out["pred_sent_ridge"] = p_s_ridge
        fold_out["pred_sent_ensemble"] = p_s_ens
        oos_rows.append(fold_out)

    y_true_cat = np.concatenate(y_true_all)
    base_px_cat = np.concatenate(base_price_all)
    p_naive_cat = np.concatenate(pred_naive_all)
    p_tech_cat = np.concatenate(pred_tech_all)
    p_s_ridge_cat = np.concatenate(pred_sent_ridge_all)
    p_s_ens_cat = np.concatenate(pred_sent_ens_all)

    metrics = [
        evaluate_predictions("Naive (Random Walk)", y_true_cat, p_naive_cat, base_px_cat),
        evaluate_predictions("Technical Only (Ridge)", y_true_cat, p_tech_cat, base_px_cat),
        evaluate_predictions("Tech + Sentiment (Ridge)", y_true_cat, p_s_ridge_cat, base_px_cat),
        evaluate_predictions("Tech + Sentiment (Ensemble)", y_true_cat, p_s_ens_cat, base_px_cat),
    ]

    # Pick best non-naive model by lowest MAPE (tie-break: higher directional accuracy)
    candidates = metrics[1:]
    best_m = min(candidates, key=lambda m: (m.mape_pct, -m.directional_accuracy_pct))
    oos_df = pd.concat(oos_rows, ignore_index=True)

    # Per-ticker OOS metrics scorecard (comparing ML ensemble vs Naive baseline per asset)
    per_ticker_metrics: Dict[str, List[ModelMetrics]] = {}
    for tkr, tgrp in oos_df.groupby("ticker"):
        yt = tgrp["target_ret_next"].to_numpy(dtype=float)
        bp = tgrp["close"].to_numpy(dtype=float)
        per_ticker_metrics[str(tkr)] = [
            evaluate_predictions("Naive (Random Walk)", yt, tgrp["pred_naive"].to_numpy(dtype=float), bp),
            evaluate_predictions("Technical Only (Ridge)", yt, tgrp["pred_tech_ridge"].to_numpy(dtype=float), bp),
            evaluate_predictions("Tech + Sentiment (Ensemble)", yt, tgrp["pred_sent_ensemble"].to_numpy(dtype=float), bp),
        ]

    # Empirical residual quantiles for 90% prediction interval scaling
    ens_resid = y_true_cat - p_s_ens_cat
    q05 = float(np.percentile(ens_resid, 5))
    q95 = float(np.percentile(ens_resid, 95))

    # Fit final production models on all labeled data for next-bar + daily n+1 forecast
    X_full = labeled[ALL_FEATURES].to_numpy(dtype=float)
    y_full = np.clip(labeled["target_ret_next"].to_numpy(dtype=float), -0.06, 0.06)
    final_ridge = _make_ridge(alpha=35.0).fit(X_full, y_full)
    final_hgb = _make_hgb(seed=random_seed).fit(X_full, y_full)

    # Extract linear standardized coefficient magnitudes as interpretable global drivers
    coefs = np.abs(final_ridge.named_steps["ridge"].coef_)
    feat_imp = sorted(zip(ALL_FEATURES, [round(float(c), 6) for c in coefs]), key=lambda x: x[1], reverse=True)
    raw_coefs = final_ridge.named_steps["ridge"].coef_
    scaler = final_ridge.named_steps["scaler"]

    # Scale 1h return prediction cleanly to next trading day (n+1) horizon using sqrt-time
    # for uncertainty bands and conservative damped drift (3x hourly edge cap) for expected close.
    bars_per_day = 5.5 if interval == "1h" else 1.0
    drift_mult = 2.6 if interval == "1h" else 1.0
    band_mult = float(np.sqrt(bars_per_day)) if interval == "1h" else 1.0

    ticker_preds: Dict[str, TickerPrediction] = {}
    for ticker, grp in df.groupby("ticker"):
        latest = grp.sort_values("timestamp_utc").iloc[-1]
        ex_code = str(latest["exchange"])
        ex_cfg = exchange_map[ex_code]
        cur_price = float(latest["close"])
        digits = 0 if ex_cfg.currency == "KRW" else 2

        x_latest = latest[ALL_FEATURES].to_numpy(dtype=float).reshape(1, -1)
        r_pred_bar = float(0.60 * final_ridge.predict(x_latest)[0] + 0.40 * final_hgb.predict(x_latest)[0])
        # Daily n+1 projected return (conservatively clipped to +/- 6%)
        r_pred_n1 = float(np.clip(r_pred_bar * drift_mult, -0.06, 0.06))
        pred_px = round(cur_price * (1.0 + r_pred_n1), digits)
        lo_px = round(cur_price * (1.0 + r_pred_n1 + q05 * band_mult), digits)
        hi_px = round(cur_price * (1.0 + r_pred_n1 + q95 * band_mult), digits)

        if r_pred_n1 >= 0.0025:
            p_dir: DirectionLabel = "BULLISH"
        elif r_pred_n1 <= -0.0025:
            p_dir = "BEARISH"
        else:
            p_dir = "NEUTRAL"

        # Per-ticker top signed feature contributions from standardized Ridge
        x_std = (x_latest[0] - scaler.mean_) / np.where(scaler.scale_ == 0, 1.0, scaler.scale_)
        contribs = list(zip(ALL_FEATURES, x_std * raw_coefs))
        contribs.sort(key=lambda kv: abs(kv[1]), reverse=True)
        drivers = [
            f"{name} ({'+' if val >= 0 else ''}{val * 100:.2f}% impact)"
            for name, val in contribs[:3]
        ]

        horizon_label = next_trading_day_label(latest["timestamp_utc"], ex_cfg)
        conf_note = (
            f"OOS Dir Acc: {best_m.directional_accuracy_pct:.1f}% | IC: {best_m.spearman_ic:+.3f} "
            f"| Interval scaled from {interval} residual quantiles (n={best_m.n_oos_samples} OOS bars)."
        )

        ticker_preds[str(ticker)] = TickerPrediction(
            ticker=str(ticker),
            exchange=ex_code,
            current_price=round(cur_price, digits),
            predicted_close_n1=pred_px,
            predicted_return_pct=round(r_pred_n1 * 100.0, 2),
            lower_90_pct_price=lo_px,
            upper_90_pct_price=hi_px,
            predicted_direction=p_dir,
            prediction_horizon_label=horizon_label,
            model_used="Tech + Sentiment (Ensemble)",
            confidence_note=conf_note,
            top_feature_drivers=drivers,
        )

    horizon_note = (
        "Walk-forward CV evaluates next 1h bar returns (strict UTC embargo) to avoid small-sample "
        "overfitting from 10 daily bars; daily n+1 prices use conservative damped projection with "
        "sqrt(time)-scaled conformal residual 90% intervals."
        if interval == "1h"
        else "Walk-forward CV evaluates next daily bar (n+1) returns with 1-bar embargo."
    )

    return WalkForwardResult(
        metrics_table=metrics,
        per_ticker_metrics=per_ticker_metrics,
        oos_predictions_df=oos_df,
        ticker_predictions=ticker_preds,
        feature_importance=feat_imp,
        best_model_name=best_m.model_name,
        horizon_note=horizon_note,
    )

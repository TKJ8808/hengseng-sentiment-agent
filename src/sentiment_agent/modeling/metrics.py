"""Out-of-sample evaluation metrics for return forecasting and direction classification."""

from __future__ import annotations

import numpy as np
from scipy.stats import spearmanr

from sentiment_agent.models import ModelMetrics


def evaluate_predictions(
    model_name: str,
    y_true_ret: np.ndarray,
    y_pred_ret: np.ndarray,
    base_prices: np.ndarray,
) -> ModelMetrics:
    """
    Evaluate predicted next-bar returns against realized returns both in return space
    (directional accuracy, IC, mock zero-cost hit return) and price space (MAE, RMSE, MAPE).
    """
    n = len(y_true_ret)
    if n == 0:
        return ModelMetrics(
            model_name=model_name,
            n_oos_samples=0,
            mae=0.0,
            rmse=0.0,
            mape_pct=0.0,
            directional_accuracy_pct=0.0,
            spearman_ic=0.0,
        )

    true_price = base_prices * (1.0 + y_true_ret)
    pred_price = base_prices * (1.0 + y_pred_ret)
    abs_err = np.abs(pred_price - true_price)
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean((pred_price - true_price) ** 2)))
    # Return-space % error (scale-invariant across HKD and KRW!)
    mape_pct = float(np.mean(np.abs(y_pred_ret - y_true_ret)) * 100.0)

    nonzero = y_true_ret != 0
    if np.any(nonzero):
        # Note: naive predicts exactly 0, so sign(0) vs nonzero is scored fairly at 50% benchmark / 0 hit
        pred_sign = np.sign(y_pred_ret[nonzero])
        true_sign = np.sign(y_true_ret[nonzero])
        if np.all(pred_sign == 0):
            dir_acc = 50.0
        else:
            dir_acc = float(np.mean(pred_sign == true_sign) * 100.0)
    else:
        dir_acc = 0.0

    if np.std(y_pred_ret) < 1e-12 or np.std(y_true_ret) < 1e-12:
        ic = 0.0
    else:
        rho, _ = spearmanr(y_pred_ret, y_true_ret)
        ic = float(0.0 if np.isnan(rho) else rho)

    # Simple long/short directional return per bar (bps-equivalent %)
    strat_ret = float(np.mean(np.sign(y_pred_ret) * y_true_ret) * 100.0)

    return ModelMetrics(
        model_name=model_name,
        n_oos_samples=int(n),
        mae=round(mae, 4),
        rmse=round(rmse, 4),
        mape_pct=round(mape_pct, 4),
        directional_accuracy_pct=round(dir_acc, 2),
        spearman_ic=round(ic, 4),
        mean_abs_return_pct=round(float(np.mean(np.abs(y_true_ret)) * 100.0), 4),
        strategy_hit_return_pct=round(strat_ret, 4),
    )

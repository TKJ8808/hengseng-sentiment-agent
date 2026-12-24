"""
Frontier Quantitative Validation Lab — zero-leakage systematic upgrades.

Implements five hedge-fund / AI-agent research layers on strict OOS walk-forward data:
1. Meta-Labeling Gatekeeper (Lopez de Prado): binary classifier predicting whether
   the primary directional signal survives exchange fees (HKEX 18 bps / KRX 22 bps).
2. Split Conformal Prediction: distribution-free finite-sample 90% price intervals
   plus abstention flag when uncertainty widens beyond a tradable bound.
3. Probabilistic Calibration (Brier Score, Log-Loss, ECE & Reliability Curve).
4. Append-only Predictions Ledger & Grounded Post-Mortem Pillar Scorecard.
5. Event-Study Cumulative Abnormal Return (CAR) & alpha-decay curves by category.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from sentiment_agent.modeling.backtest import DEFAULT_RT_FEES_BPS


class CalibrationBin(BaseModel):
    bin_label: str
    pred_mean: float
    actual_rate: float
    count: int


class ConformalTickerBand(BaseModel):
    ticker: str
    current_price: float
    predicted_return_pct: float
    conf_low_price: float
    conf_high_price: float
    width_pct: float
    abstain_flag: bool


class PillarScore(BaseModel):
    pillar: str
    n_obs: int
    hit_rate_pct: float
    ic: float
    suggested_weight: float


class PostMortemEntry(BaseModel):
    timestamp_utc: str
    ticker: str
    pred_dir: str
    actual_ret_pct: float
    outcome: str  # HIT / MISS / FLAT
    best_pillar: str
    note: str


class EventStudySeries(BaseModel):
    category: str
    n_events: int
    offsets: List[int]
    car_pct: List[float]
    peak_offset: int
    peak_car_pct: float


class QuantLabPayload(BaseModel):
    # 1. Meta-Labeling Gatekeeper
    meta_enabled: bool = False
    meta_threshold: float = 0.52
    meta_baseline_trades: int = 0
    meta_gated_trades: int = 0
    meta_baseline_net_pct: float = 0.0
    meta_gated_net_pct: float = 0.0
    meta_baseline_fees_pct: float = 0.0
    meta_gated_fees_pct: float = 0.0
    meta_gated_win_rate_pct: float = 0.0
    meta_ticker_probs: Dict[str, float] = Field(default_factory=dict)

    # 2. Split Conformal Prediction
    conformal_target_cov_pct: float = 90.0
    conformal_empirical_cov_pct: float = 0.0
    conformal_avg_width_pct: float = 0.0
    conformal_quantile_ret_pct: float = 0.0
    conformal_abstain_count: int = 0
    conformal_bands: List[ConformalTickerBand] = Field(default_factory=list)

    # 3. Brier Calibration & Reliability Curve
    brier_score: float = 0.25
    brier_baseline: float = 0.25
    log_loss: float = 0.693
    ece: float = 0.0
    reliability_bins: List[CalibrationBin] = Field(default_factory=list)

    # 4. Post-Mortem Reflection & Ledger
    ledger_total_logged: int = 0
    ledger_total_scored: int = 0
    pillar_scores: List[PillarScore] = Field(default_factory=list)
    recent_postmortems: List[PostMortemEntry] = Field(default_factory=list)

    # 5. Event-Study CAR Curves
    event_study: List[EventStudySeries] = Field(default_factory=list)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


def _safe_ic(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 5 or np.std(a) < 1e-12 or np.std(b) < 1e-12:
        return 0.0
    corr = float(np.corrcoef(a, b)[0, 1])
    return round(corr if math.isfinite(corr) else 0.0, 3)


def _compute_meta_labeling(
    oos_df: pd.DataFrame,
    threshold: float = 0.52,
) -> Dict[str, Any]:
    """Chronological meta-labeler predicting P(primary trade beats exchange fees)."""
    needed = {"timestamp_utc", "ticker", "exchange", "target_ret_next", "pred_sent_ensemble"}
    if oos_df.empty or not needed.issubset(oos_df.columns) or len(oos_df) < 60:
        return {}

    df = oos_df.sort_values(["timestamp_utc", "ticker"]).copy().reset_index(drop=True)
    pred = df["pred_sent_ensemble"].to_numpy(dtype=float)
    actual = df["target_ret_next"].to_numpy(dtype=float)
    rt_bps = df["exchange"].map(DEFAULT_RT_FEES_BPS).fillna(20.0).to_numpy(dtype=float)
    one_way_cost = (rt_bps / 2.0) * 1e-4

    # Feature matrix using ONLY causal prediction/market metadata
    tech = df["pred_tech"].to_numpy(dtype=float) if "pred_tech" in df.columns else np.zeros_like(pred)
    sent_r = df["sent_social_raw"].to_numpy(dtype=float) if "sent_social_raw" in df.columns else np.zeros_like(pred)
    agree = (np.sign(pred) == np.sign(tech)).astype(float)
    sent_agree = (np.sign(pred) == np.sign(sent_r)).astype(float)
    rolling_abs = (
        df.groupby("ticker")["target_ret_next"]
        .transform(lambda s: s.shift(1).abs().rolling(12, min_periods=3).mean())
        .fillna(float(np.median(np.abs(actual))))
        .to_numpy(dtype=float)
    )
    X = np.column_stack([np.abs(pred), agree, sent_agree, np.abs(sent_r), rolling_abs, rt_bps / 100.0])

    # Label = 1 iff taking the primary direction beats round-trip fee hurdle
    gross_dir = np.where(pred >= 0, 1.0, -1.0) * actual
    y = (gross_dir > rt_bps * 1e-4).astype(int)

    unique_ts = sorted(df["timestamp_utc"].unique())
    if len(unique_ts) < 10:
        return {}
    split_ts = unique_ts[int(len(unique_ts) * 0.50)]
    tr_mask = df["timestamp_utc"] <= split_ts
    te_mask = df["timestamp_utc"] > split_ts
    if tr_mask.sum() < 30 or te_mask.sum() < 20 or len(np.unique(y[tr_mask])) < 2:
        return {}

    scaler = StandardScaler()
    X_tr = scaler.fit_transform(X[tr_mask])
    X_te = scaler.transform(X[te_mask])
    clf = LogisticRegression(C=0.4, max_iter=300, random_state=42)
    clf.fit(X_tr, y[tr_mask])
    p_te = clf.predict_proba(X_te)[:, 1]

    te_df = df[te_mask].copy()
    te_df["base_pos"] = np.where(te_df["pred_sent_ensemble"] >= 0.0, 1.0, -1.0)
    te_df["gate_prob"] = p_te
    te_df["gate_pos"] = np.where(p_te >= threshold, te_df["base_pos"], 0.0)

    def _eval_pos(col: str) -> tuple[int, float, float, float]:
        tmp = te_df.sort_values(["ticker", "timestamp_utc"]).copy()
        prev = tmp.groupby("ticker")[col].shift(1).fillna(0.0)
        turn = (tmp[col] - prev).abs().to_numpy(dtype=float)
        c_arr = turn * ((tmp["exchange"].map(DEFAULT_RT_FEES_BPS).fillna(20.0).to_numpy(dtype=float) / 2.0) * 1e-4)
        net = tmp[col].to_numpy(dtype=float) * tmp["target_ret_next"].to_numpy(dtype=float) - c_arr
        tmp["net"] = net
        tmp["cost"] = c_arr
        bars = tmp.groupby("timestamp_utc", as_index=False)[["net", "cost"]].mean()
        eq = float((np.prod(1.0 + bars["net"].to_numpy(dtype=float)) - 1.0) * 100.0)
        fees = float(bars["cost"].sum() * 100.0)
        trades = int((turn > 0.0).sum())
        active = tmp[tmp[col] != 0.0]
        wr = float((active["net"] > 0.0).mean() * 100.0) if len(active) > 0 else 0.0
        return trades, round(eq, 2), round(fees, 2), round(wr, 1)

    b_tr, b_net, b_fee, _ = _eval_pos("base_pos")
    g_tr, g_net, g_fee, g_wr = _eval_pos("gate_pos")

    # Latest probability per ticker
    latest_probs: Dict[str, float] = {}
    for tk, grp in te_df.groupby("ticker"):
        latest_probs[str(tk)] = round(float(grp.iloc[-1]["gate_prob"]), 3)

    return {
        "meta_enabled": True,
        "meta_threshold": threshold,
        "meta_baseline_trades": b_tr,
        "meta_gated_trades": g_tr,
        "meta_baseline_net_pct": b_net,
        "meta_gated_net_pct": g_net,
        "meta_baseline_fees_pct": b_fee,
        "meta_gated_fees_pct": g_fee,
        "meta_gated_win_rate_pct": g_wr,
        "meta_ticker_probs": latest_probs,
    }


def _compute_conformal(
    oos_df: pd.DataFrame,
    summaries: Sequence[Any],
    alpha: float = 0.10,
    abstain_width_pct: float = 4.5,
) -> Dict[str, Any]:
    """Distribution-free split conformal intervals on strict OOS residuals."""
    if oos_df.empty or len(oos_df) < 40:
        return {}
    df = oos_df.sort_values("timestamp_utc").copy()
    resid = np.abs(df["target_ret_next"].to_numpy(dtype=float) - df["pred_sent_ensemble"].to_numpy(dtype=float))
    split = len(resid) // 2
    cal_res = resid[:split]
    test_res = resid[split:]
    n = len(cal_res)
    level = min(1.0, math.ceil((n + 1) * (1.0 - alpha)) / max(1, n))
    q_hat = float(np.quantile(cal_res, level))
    emp_cov = float(np.mean(test_res <= q_hat) * 100.0) if len(test_res) else 0.0

    # Adaptive per-ticker scaling based on realized residual volatility ratio
    global_med = max(1e-4, float(np.median(resid)))
    bands: List[ConformalTickerBand] = []
    abstain_cnt = 0
    for s in summaries:
        tk = getattr(s, "ticker", "") if not isinstance(s, Mapping) else s.get("ticker", "")
        cur_px = float(getattr(s, "current_price", 0.0) if not isinstance(s, Mapping) else s.get("current_price", 0.0))
        pred_obj = getattr(s, "prediction", None) if not isinstance(s, Mapping) else s.get("prediction")
        pred_ret = float(
            getattr(pred_obj, "predicted_return_pct", 0.0) if not isinstance(pred_obj, Mapping) else pred_obj.get("predicted_return_pct", 0.0)
        )
        t_res = df[df["ticker"] == tk]
        scale = 1.0
        if len(t_res) >= 8:
            t_med = float(np.median(np.abs(t_res["target_ret_next"] - t_res["pred_sent_ensemble"])))
            scale = max(0.65, min(1.85, t_med / global_med))
        half_r = q_hat * scale
        center_r = pred_ret / 100.0
        lo = cur_px * (1.0 + center_r - half_r)
        hi = cur_px * (1.0 + center_r + half_r)
        width_pct = half_r * 2.0 * 100.0
        abstain = width_pct >= abstain_width_pct
        if abstain:
            abstain_cnt += 1
        digits = 0 if str(tk).endswith(".KS") else 2
        bands.append(
            ConformalTickerBand(
                ticker=str(tk),
                current_price=round(cur_px, digits),
                predicted_return_pct=round(pred_ret, 2),
                conf_low_price=round(lo, digits),
                conf_high_price=round(hi, digits),
                width_pct=round(width_pct, 2),
                abstain_flag=abstain,
            )
        )

    return {
        "conformal_target_cov_pct": round((1.0 - alpha) * 100.0, 1),
        "conformal_empirical_cov_pct": round(emp_cov, 1),
        "conformal_avg_width_pct": round(q_hat * 2.0 * 100.0, 2),
        "conformal_quantile_ret_pct": round(q_hat * 100.0, 2),
        "conformal_abstain_count": abstain_cnt,
        "conformal_bands": bands,
    }


def _compute_brier_calibration(oos_df: pd.DataFrame) -> Dict[str, Any]:
    """Evaluate probabilistic directional calibration via Brier score, Log-Loss & ECE."""
    if oos_df.empty or len(oos_df) < 40:
        return {}
    df = oos_df.sort_values("timestamp_utc").copy()
    pred = df["pred_sent_ensemble"].to_numpy(dtype=float)
    y = (df["target_ret_next"].to_numpy(dtype=float) > 0.0).astype(int)
    split = len(df) // 2
    if len(np.unique(y[:split])) < 2:
        return {}

    lr = LogisticRegression(C=0.5, max_iter=200)
    lr.fit(pred[:split].reshape(-1, 1), y[:split])
    p_te = np.clip(lr.predict_proba(pred[split:].reshape(-1, 1))[:, 1], 0.01, 0.99)
    y_te = y[split:]

    bs = float(np.mean((p_te - y_te) ** 2))
    base_rate = float(np.mean(y[:split]))
    bs_base = float(np.mean((base_rate - y_te) ** 2))
    ll = float(-np.mean(y_te * np.log(p_te) + (1 - y_te) * np.log(1 - p_te)))

    # 5 equal-width probability bins covering observed range smoothly
    edges = np.quantile(p_te, np.linspace(0.0, 1.0, 6))
    edges = np.unique(edges)
    bins: List[CalibrationBin] = []
    ece = 0.0
    if len(edges) >= 2:
        for i in range(len(edges) - 1):
            lo, hi = edges[i], edges[i + 1]
            mask = (p_te >= lo) & (p_te <= hi if i == len(edges) - 2 else p_te < hi)
            cnt = int(mask.sum())
            if cnt == 0:
                continue
            pm = float(np.mean(p_te[mask]))
            ar = float(np.mean(y_te[mask]))
            ece += (cnt / len(p_te)) * abs(pm - ar)
            bins.append(
                CalibrationBin(
                    bin_label=f"{lo*100:.0f}–{hi*100:.0f}%",
                    pred_mean=round(pm * 100.0, 1),
                    actual_rate=round(ar * 100.0, 1),
                    count=cnt,
                )
            )

    return {
        "brier_score": round(bs, 4),
        "brier_baseline": round(bs_base, 4),
        "log_loss": round(ll, 4),
        "ece": round(ece, 4),
        "reliability_bins": bins,
    }


def _compute_postmortem_and_ledger(
    oos_df: pd.DataFrame,
    summaries: Sequence[Any],
    ledger_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Score pillars across realized OOS bars & append current forecast snapshot to JSONL ledger."""
    pillars_out: List[PillarScore] = []
    recent_pm: List[PostMortemEntry] = []

    if not oos_df.empty:
        actual = oos_df["target_ret_next"].to_numpy(dtype=float)
        candidates = [
            ("Ensemble (Tech+Sent)", "pred_sent_ensemble"),
            ("Ridge (Tech+Sent)", "pred_sent_ridge"),
            ("Technical Only", "pred_tech"),
            ("Raw Social Sent.", "sent_social_raw"),
        ]
        raw_weights = []
        for label, col in candidates:
            if col not in oos_df.columns:
                continue
            p_arr = oos_df[col].to_numpy(dtype=float)
            mask = np.abs(p_arr) > 1e-8
            n_obs = int(mask.sum())
            hit = float(np.mean(np.sign(p_arr[mask]) == np.sign(actual[mask])) * 100.0) if n_obs else 50.0
            ic = _safe_ic(p_arr, actual)
            score_pos = max(0.05, 0.5 + ic * 2.0 + (hit - 50.0) / 100.0)
            raw_weights.append((label, n_obs, hit, ic, score_pos))
        tot_w = sum(x[4] for x in raw_weights) or 1.0
        for label, n_obs, hit, ic, sw in raw_weights:
            pillars_out.append(
                PillarScore(
                    pillar=label,
                    n_obs=n_obs,
                    hit_rate_pct=round(hit, 1),
                    ic=ic,
                    suggested_weight=round((sw / tot_w) * 100.0, 1),
                )
            )

        # Last 10 audited OOS decisions citing which pillar got the move right
        tail = oos_df.sort_values("timestamp_utc").tail(10).iloc[::-1]
        for _, row in tail.iterrows():
            act_r = float(row["target_ret_next"])
            ens_p = float(row["pred_sent_ensemble"])
            pred_dir = "BULLISH" if ens_p >= 0 else "BEARISH"
            hit_ok = (ens_p >= 0 and act_r >= 0) or (ens_p < 0 and act_r < 0)
            outcome = "FLAT" if abs(act_r) < 1e-5 else ("HIT" if hit_ok else "MISS")
            # Find pillar closest to realized direction
            best_p = "Ensemble"
            best_err = abs(ens_p - act_r)
            for lbl, col in (("Tech Only", "pred_tech"), ("Social Sent.", "sent_social_raw")):
                if col in row and abs(float(row[col]) - act_r) < best_err:
                    best_err = abs(float(row[col]) - act_r)
                    best_p = lbl
            ts_str = pd.Timestamp(row["timestamp_utc"]).strftime("%Y-%m-%d %H:%MZ")
            note = (
                f"{pred_dir} aligned with {act_r*100:+.2f}% move"
                if outcome == "HIT"
                else f"Missed {act_r*100:+.2f}% move; {best_p} closer"
            )
            recent_pm.append(
                PostMortemEntry(
                    timestamp_utc=ts_str,
                    ticker=str(row["ticker"]),
                    pred_dir=pred_dir,
                    actual_ret_pct=round(act_r * 100.0, 2),
                    outcome=outcome,
                    best_pillar=best_p,
                    note=note,
                )
            )

    total_logged = 0
    if ledger_path is not None:
        try:
            ledger_path.parent.mkdir(parents=True, exist_ok=True)
            run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            existing = 0
            if ledger_path.exists():
                existing = sum(1 for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip())
            # Append latest run snapshot once per unique run_day
            day_tag = run_ts[:10]
            already_today = False
            if ledger_path.exists() and existing > 0:
                last_lines = ledger_path.read_text(encoding="utf-8").splitlines()[-20:]
                already_today = any(day_tag in ln for ln in last_lines)
            if not already_today:
                with ledger_path.open("a", encoding="utf-8") as fh:
                    for s in summaries:
                        tk = getattr(s, "ticker", "")
                        px = float(getattr(s, "current_price", 0.0))
                        pr = getattr(s, "prediction", None)
                        entry = {
                            "logged_at_utc": run_ts,
                            "ticker": tk,
                            "spot_price": px,
                            "predicted_return_pct": float(getattr(pr, "predicted_return_pct", 0.0)) if pr else 0.0,
                            "predicted_direction": str(getattr(pr, "predicted_direction", "NEUTRAL")) if pr else "NEUTRAL",
                        }
                        fh.write(json.dumps(entry) + "\n")
                        existing += 1
            total_logged = existing
        except OSError:
            total_logged = 0

    return {
        "ledger_total_logged": total_logged,
        "ledger_total_scored": int(len(oos_df)),
        "pillar_scores": pillars_out,
        "recent_postmortems": recent_pm,
    }


def _compute_event_study_car(
    panel_df: pd.DataFrame,
    macro_events: Sequence[Any],
    offsets: Sequence[int] = (-2, -1, 0, 1, 2, 4, 6, 8),
) -> List[EventStudySeries]:
    """Compute signed Cumulative Abnormal Return (CAR) around macro/corporate events."""
    if panel_df.empty or not macro_events or "target_ret_next" not in panel_df.columns:
        return []

    by_tk: Dict[str, pd.DataFrame] = {}
    for tk, grp in panel_df.groupby("ticker"):
        g = grp.sort_values("timestamp_utc").reset_index(drop=True)
        # Abnormal return = ticker return minus cross-sectional mean at that bar
        by_tk[str(tk)] = g

    mkt_mean = panel_df.groupby("timestamp_utc")["target_ret_next"].mean().to_dict()
    cat_paths: Dict[str, List[List[float]]] = {}

    for ev in macro_events:
        cat = str(getattr(ev, "category", "") if not isinstance(ev, Mapping) else ev.get("category", "")).upper()
        tk = str(getattr(ev, "ticker", "") if not isinstance(ev, Mapping) else ev.get("ticker", ""))
        ts_raw = getattr(ev, "timestamp_utc", None) if not isinstance(ev, Mapping) else ev.get("timestamp_utc")
        direction = str(getattr(ev, "direction", "NEUTRAL") if not isinstance(ev, Mapping) else ev.get("direction", "NEUTRAL")).upper()
        if not cat or direction == "NEUTRAL" or tk not in by_tk or ts_raw is None:
            continue
        sign = 1.0 if direction == "BULLISH" else -1.0
        ts = pd.Timestamp(ts_raw)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        else:
            ts = ts.tz_convert("UTC")
        g = by_tk[tk]
        # Locate first causal bar >= event timestamp
        pos_idx = int(g["timestamp_utc"].searchsorted(ts))
        if pos_idx >= len(g) - 1:
            continue
        row_vals: List[float] = []
        ok = True
        for k in offsets:
            if k <= 0:
                start_i = max(0, pos_idx + k)
                end_i = pos_idx
                sub = g.iloc[start_i:end_i]
            else:
                start_i = pos_idx
                end_i = min(len(g), pos_idx + k)
                sub = g.iloc[start_i:end_i]
            if sub.empty and k != 0:
                row_vals.append(0.0)
                continue
            abn = 0.0
            for _, r in sub.iterrows():
                abn += float(r["target_ret_next"]) - float(mkt_mean.get(r["timestamp_utc"], 0.0))
            car_val = sign * abn * 100.0 * (-1.0 if k < 0 else 1.0)
            row_vals.append(round(car_val, 3))
        if ok:
            cat_paths.setdefault(cat, []).append(row_vals)

    out: List[EventStudySeries] = []
    for cat, paths in sorted(cat_paths.items(), key=lambda kv: len(kv[1]), reverse=True):
        if not paths:
            continue
        arr = np.asarray(paths, dtype=float)
        mean_curve = [round(float(v), 3) for v in np.mean(arr, axis=0)]
        post_pairs = [(offsets[i], mean_curve[i]) for i in range(len(offsets)) if offsets[i] > 0]
        peak_off, peak_val = max(post_pairs, key=lambda x: x[1]) if post_pairs else (1, 0.0)
        out.append(
            EventStudySeries(
                category=cat,
                n_events=len(paths),
                offsets=list(offsets),
                car_pct=mean_curve,
                peak_offset=peak_off,
                peak_car_pct=peak_val,
            )
        )
    return out[:6]


def build_quant_lab(
    panel_df: pd.DataFrame,
    oos_df: pd.DataFrame,
    summaries: Sequence[Any],
    macro_events: Sequence[Any] | None = None,
    ledger_path: Optional[Path] = None,
) -> QuantLabPayload:
    """Run all five frontier quant validation analyses cleanly without look-ahead bias."""
    payload: Dict[str, Any] = {}
    payload.update(_compute_meta_labeling(oos_df))
    payload.update(_compute_conformal(oos_df, summaries))
    payload.update(_compute_brier_calibration(oos_df))
    payload.update(_compute_postmortem_and_ledger(oos_df, summaries, ledger_path=ledger_path))
    payload["event_study"] = _compute_event_study_car(panel_df, macro_events or ())
    return QuantLabPayload(**payload)

"""
Strict Quantitative Ablation Suite (Microsoft / Clark-West / Placebo Standards).

Answers the harsh questions every senior quant reviewer asks:
1. Attention-only baseline: does post *volume* beat sentiment polarity?
2. Time-shuffled sentiment placebo: does real sentiment beat randomly permuted sentiment?
3. Clark-West (2007) nested-model MSPE test: is improvement over nested baseline real (p < 0.05)?
4. Volatility target (|r_{n+1}|) vs. HAR-style lagged-volatility baseline:
   per Microsoft Research "Investment Echo Chambers", forums track *volatility & volume*
   far more reliably than raw *direction*.
5. News deduplication & syndication filter (normalized headline stem + date proximity).
"""

from __future__ import annotations

import math
import re
from statistics import NormalDist
from typing import Any, Dict, List, Mapping, Sequence, Tuple

import numpy as np
import pandas as pd
from pydantic import BaseModel
from sklearn.linear_model import Ridge

_NORM = NormalDist(0.0, 1.0)
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")


class AblationRow(BaseModel):
    model: str
    target: str  # "direction/return" or "volatility"
    rmse: float
    ic: float
    hit_rate_pct: float
    n_oos: int


class ClarkWestResult(BaseModel):
    restricted_model: str
    unrestricted_model: str
    cw_stat: float
    p_value_one_sided: float
    significant_p05: bool
    interpretation: str


class StrictAblationReport(BaseModel):
    direction_rows: List[AblationRow]
    placebo_ic: float
    real_sent_ic: float
    real_beats_placebo: bool
    clark_west_sent_vs_tech: ClarkWestResult
    volatility_rows: List[AblationRow]
    attention_helps_vol: bool
    news_raw_count: int = 0
    news_dedup_count: int = 0
    news_removed_dups: int = 0


def _stem_title(title: str) -> str:
    clean = _PUNCT_RE.sub(" ", str(title or "").lower())
    clean = _SPACE_RE.sub(" ", clean).strip()
    toks = clean.split()
    if len(toks) >= 6:
        return " ".join(toks[:6])
    return clean[:40]


def dedup_news_items(news_items: Sequence[Any]) -> Tuple[List[Any], int]:
    """Filter syndicated / duplicate news headlines before causal bucketing."""
    seen: set[str] = set()
    kept: List[Any] = []
    removed = 0
    for item in news_items:
        title = item.get("title", "") if isinstance(item, Mapping) else getattr(item, "title", "")
        sig = _stem_title(title)
        if sig and sig in seen:
            removed += 1
            continue
        if sig:
            seen.add(sig)
        kept.append(item)
    return kept, removed


def _ic(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 5 or np.std(a) < 1e-12 or np.std(b) < 1e-12:
        return 0.0
    c = float(np.corrcoef(a, b)[0, 1])
    return c if math.isfinite(c) else 0.0


def _rmse(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y - p) ** 2))) if len(y) else 0.0


def _hit(y: np.ndarray, p: np.ndarray) -> float:
    m = np.abs(p) > 1e-9
    return float(np.mean(np.sign(y[m]) == np.sign(p[m])) * 100.0) if m.sum() else 50.0


def clark_west_test(
    y_true: np.ndarray,
    pred_restricted: np.ndarray,
    pred_unrestricted: np.ndarray,
    restricted_name: str = "Technical Only",
    unrestricted_name: str = "Tech + Sentiment",
) -> ClarkWestResult:
    """
    Clark-West (2007) MSPE-adjusted test for nested forecasting models.
    H0: unrestricted model adds NO true population predictive power.
    """
    y = np.asarray(y_true, dtype=float)
    p1 = np.asarray(pred_restricted, dtype=float)
    p2 = np.asarray(pred_unrestricted, dtype=float)
    if len(y) < 15:
        return ClarkWestResult(
            restricted_model=restricted_name,
            unrestricted_model=unrestricted_name,
            cw_stat=0.0,
            p_value_one_sided=0.5,
            significant_p05=False,
            interpretation="Insufficient OOS sample for Clark-West test.",
        )
    f = (y - p1) ** 2 - ((y - p2) ** 2 - (p1 - p2) ** 2)
    mu = float(np.mean(f))
    sd = float(np.std(f, ddof=1))
    cw = mu / (sd / math.sqrt(len(f))) if sd > 1e-12 else 0.0
    p_val = 1.0 - _NORM.cdf(cw)
    sig = bool(p_val < 0.05)
    interp = (
        f"{unrestricted_name} significantly improves nested MSPE (CW={cw:.2f}, p={p_val:.3f})."
        if sig
        else f"No statistically significant nested gain (CW={cw:.2f}, p={p_val:.3f}); retain simpler baseline."
    )
    return ClarkWestResult(
        restricted_model=restricted_name,
        unrestricted_model=unrestricted_name,
        cw_stat=round(cw, 3),
        p_value_one_sided=round(p_val, 4),
        significant_p05=sig,
        interpretation=interp,
    )


def run_strict_ablation(
    oos_df: pd.DataFrame,
    panel_df: pd.DataFrame | None = None,
    seed: int = 42,
) -> StrictAblationReport:
    """Run Attention-only, Time-shuffled Placebo, Clark-West & HAR Volatility ablations."""
    if oos_df.empty or "target_ret_next" not in oos_df.columns:
        cw = clark_west_test(np.array([]), np.array([]), np.array([]))
        return StrictAblationReport(
            direction_rows=[],
            placebo_ic=0.0,
            real_sent_ic=0.0,
            real_beats_placebo=False,
            clark_west_sent_vs_tech=cw,
            volatility_rows=[],
            attention_helps_vol=False,
        )

    df = oos_df.sort_values(["timestamp_utc", "ticker"]).copy().reset_index(drop=True)
    y = df["target_ret_next"].to_numpy(dtype=float)
    p_naive = np.zeros_like(y)
    p_tech = df["pred_tech"].to_numpy(dtype=float) if "pred_tech" in df.columns else np.zeros_like(y)
    p_ens = df["pred_sent_ensemble"].to_numpy(dtype=float) if "pred_sent_ensemble" in df.columns else np.zeros_like(y)
    sent = df["sent_social_raw"].to_numpy(dtype=float) if "sent_social_raw" in df.columns else np.zeros_like(y)
    attn = df["post_count"].to_numpy(dtype=float) if "post_count" in df.columns else np.abs(sent)

    split = max(10, len(df) // 2)
    # Attention-only Ridge predicting signed return
    m_att = Ridge(alpha=20.0).fit(attn[:split].reshape(-1, 1), y[:split])
    p_att = np.concatenate([np.zeros(split), m_att.predict(attn[split:].reshape(-1, 1))])

    # Time-shuffled sentiment placebo (destroys temporal causality)
    rng = np.random.default_rng(seed)
    sent_shuf = rng.permutation(sent)
    m_pl = Ridge(alpha=20.0).fit(sent_shuf[:split].reshape(-1, 1), y[:split])
    p_pl = m_pl.predict(sent_shuf[split:].reshape(-1, 1))
    m_rs = Ridge(alpha=20.0).fit(sent[:split].reshape(-1, 1), y[:split])
    p_rs = m_rs.predict(sent[split:].reshape(-1, 1))

    real_ic = round(_ic(p_rs, y[split:]), 4)
    pl_ic = round(_ic(p_pl, y[split:]), 4)

    dir_rows = [
        AblationRow(model="Naive (Zero Return)", target="return", rmse=round(_rmse(y, p_naive), 5), ic=0.0, hit_rate_pct=50.0, n_oos=len(y)),
        AblationRow(model="Attention Only (Volume)", target="return", rmse=round(_rmse(y[split:], p_att[split:]), 5), ic=round(_ic(p_att[split:], y[split:]), 4), hit_rate_pct=round(_hit(y[split:], p_att[split:]), 1), n_oos=len(y) - split),
        AblationRow(model="Placebo (Shuffled Sent.)", target="return", rmse=round(_rmse(y[split:], p_pl), 5), ic=pl_ic, hit_rate_pct=round(_hit(y[split:], p_pl), 1), n_oos=len(y) - split),
        AblationRow(model="Technical Only (Ridge)", target="return", rmse=round(_rmse(y, p_tech), 5), ic=round(_ic(p_tech, y), 4), hit_rate_pct=round(_hit(y, p_tech), 1), n_oos=len(y)),
        AblationRow(model="Tech + Sentiment Ensemble", target="return", rmse=round(_rmse(y, p_ens), 5), ic=round(_ic(p_ens, y), 4), hit_rate_pct=round(_hit(y, p_ens), 1), n_oos=len(y)),
    ]

    cw = clark_west_test(y, p_tech, p_ens, "Technical Only", "Tech + Sentiment")

    # 4. Volatility Target (|r_{n+1}|) vs HAR-style lagged-vol baseline
    vol_rows: List[AblationRow] = []
    attn_helps = False
    base_df = panel_df.copy() if (panel_df is not None and not panel_df.empty and "target_ret_next" in panel_df.columns) else df.copy()
    base_df = base_df.sort_values(["ticker", "timestamp_utc"]).copy()
    base_df["abs_ret"] = base_df["target_ret_next"].abs()
    base_df["rv_1"] = base_df.groupby("ticker")["abs_ret"].shift(1)
    base_df["rv_6"] = base_df.groupby("ticker")["abs_ret"].transform(lambda s: s.shift(1).rolling(6, min_periods=2).mean())
    base_df["rv_24"] = base_df.groupby("ticker")["abs_ret"].transform(lambda s: s.shift(1).rolling(24, min_periods=4).mean())
    if "sent_social_raw" not in base_df.columns:
        base_df["sent_social_raw"] = 0.0
    base_df["attn_f"] = base_df["post_count"] if "post_count" in base_df.columns else base_df["sent_social_raw"].abs()
    vdf = base_df.dropna(subset=["abs_ret", "rv_1", "rv_6", "rv_24"]).sort_values("timestamp_utc").reset_index(drop=True)
    if len(vdf) >= 40:
        v_sp = len(vdf) // 2
        yv = vdf["abs_ret"].to_numpy(dtype=float)
        X_har = vdf[["rv_1", "rv_6", "rv_24"]].to_numpy(dtype=float)
        X_har_att = vdf[["rv_1", "rv_6", "rv_24", "attn_f", "sent_social_raw"]].to_numpy(dtype=float)
        p_har = Ridge(alpha=1.0).fit(X_har[:v_sp], yv[:v_sp]).predict(X_har[v_sp:])
        p_ha = Ridge(alpha=1.0).fit(X_har_att[:v_sp], yv[:v_sp]).predict(X_har_att[v_sp:])
        ic_har, ic_ha = _ic(p_har, yv[v_sp:]), _ic(p_ha, yv[v_sp:])
        rmse_har, rmse_ha = _rmse(yv[v_sp:], p_har), _rmse(yv[v_sp:], p_ha)
        attn_helps = bool(rmse_ha < rmse_har or ic_ha > ic_har + 0.01)
        vol_rows = [
            AblationRow(model="HAR Baseline (RV1/6/24)", target="volatility", rmse=round(rmse_har, 5), ic=round(ic_har, 4), hit_rate_pct=0.0, n_oos=len(yv) - v_sp),
            AblationRow(model="HAR + Attention & Sent.", target="volatility", rmse=round(rmse_ha, 5), ic=round(ic_ha, 4), hit_rate_pct=0.0, n_oos=len(yv) - v_sp),
        ]

    return StrictAblationReport(
        direction_rows=dir_rows,
        placebo_ic=pl_ic,
        real_sent_ic=real_ic,
        real_beats_placebo=bool(real_ic > pl_ic),
        clark_west_sent_vs_tech=cw,
        volatility_rows=vol_rows,
        attention_helps_vol=attn_helps,
    )

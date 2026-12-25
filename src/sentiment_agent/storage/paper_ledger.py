"""
Automated Forward Paper-Trading Ledger & Outcome Grader.

Appends immutable forward prediction records (`data/memory/predictions_ledger.jsonl`)
and grades past calls strictly against realized future closing prices once available.
Never overwrites history or backfills fake past calls.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

DEFAULT_LEDGER_PATH = Path("data/memory/predictions_ledger.jsonl")
DEFAULT_GRADED_PATH = Path("data/memory/graded_outcomes.jsonl")


class LedgerGradeSummary(BaseModel):
    total_logged: int = 0
    total_graded: int = 0
    total_pending: int = 0
    hit_rate_pct: float = 0.0
    avg_realized_ret_pct: float = 0.0
    avg_strategy_ret_pct: float = 0.0
    brier_score: float = 0.25
    conformal_coverage_pct: float = 0.0
    recent_graded: List[Dict[str, Any]] = Field(default_factory=list)


def load_ledger_entries(ledger_path: Path = DEFAULT_LEDGER_PATH) -> List[Dict[str, Any]]:
    if not ledger_path.exists():
        return []
    out: List[Dict[str, Any]] = []
    for ln in ledger_path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    return out


def grade_ledger_against_closes(
    close_lookup: Dict[str, Dict[str, float]],  # ticker -> {"YYYY-MM-DD": close}
    ledger_path: Path = DEFAULT_LEDGER_PATH,
    graded_path: Path = DEFAULT_GRADED_PATH,
) -> LedgerGradeSummary:
    """
    Grade every logged prediction whose next available trading close date strictly
    exceeds `logged_at_utc[:10]`.
    """
    entries = load_ledger_entries(ledger_path)
    graded: List[Dict[str, Any]] = []
    pending = 0
    brier_terms: List[float] = []
    conf_hits = 0
    conf_tot = 0

    for e in entries:
        tk = str(e.get("ticker", ""))
        log_day = str(e.get("logged_at_utc", ""))[:10]
        spot = float(e.get("spot_price", 0.0) or 0.0)
        pred_ret = float(e.get("predicted_return_pct", 0.0) or 0.0)
        pred_dir = str(e.get("predicted_direction", "NEUTRAL")).upper()
        tk_closes = close_lookup.get(tk, {})
        future_days = sorted(d for d in tk_closes.keys() if d > log_day)
        if not future_days or spot <= 0:
            pending += 1
            continue

        settle_day = future_days[0]
        settle_px = float(tk_closes[settle_day])
        realized_ret = ((settle_px / spot) - 1.0) * 100.0
        sig = 1.0 if pred_dir == "BULLISH" else (-1.0 if pred_dir == "BEARISH" else 0.0)
        strat_ret = sig * realized_ret
        hit = (pred_dir == "BULLISH" and realized_ret > 0) or (pred_dir == "BEARISH" and realized_ret < 0)

        p_up = float(e.get("prob_up", 0.55 if pred_dir == "BULLISH" else (0.45 if pred_dir == "BEARISH" else 0.5)))
        y_up = 1.0 if realized_ret > 0 else 0.0
        brier_terms.append((p_up - y_up) ** 2)

        lo = e.get("conf_low_price")
        hi = e.get("conf_high_price")
        if lo is not None and hi is not None:
            conf_tot += 1
            if float(lo) <= settle_px <= float(hi):
                conf_hits += 1

        graded.append(
            {
                "logged_at_utc": e.get("logged_at_utc", ""),
                "settle_date": settle_day,
                "ticker": tk,
                "spot_price": round(spot, 2),
                "settle_price": round(settle_px, 2),
                "pred_dir": pred_dir,
                "pred_ret_pct": round(pred_ret, 2),
                "realized_ret_pct": round(realized_ret, 2),
                "strategy_ret_pct": round(strat_ret, 2),
                "hit": bool(hit),
            }
        )

    if graded and graded_path is not None:
        graded_path.parent.mkdir(parents=True, exist_ok=True)
        graded_path.write_text("\n".join(json.dumps(g) for g in graded) + "\n", encoding="utf-8")

    n_gr = len(graded)
    active = [g for g in graded if g["pred_dir"] in ("BULLISH", "BEARISH")]
    hit_rate = (sum(1 for g in active if g["hit"]) / len(active) * 100.0) if active else 0.0
    avg_r = (sum(g["realized_ret_pct"] for g in graded) / n_gr) if n_gr else 0.0
    avg_s = (sum(g["strategy_ret_pct"] for g in graded) / n_gr) if n_gr else 0.0
    bs = (sum(brier_terms) / len(brier_terms)) if brier_terms else 0.25
    cc = (conf_hits / conf_tot * 100.0) if conf_tot else 0.0

    return LedgerGradeSummary(
        total_logged=len(entries),
        total_graded=n_gr,
        total_pending=pending,
        hit_rate_pct=round(hit_rate, 1),
        avg_realized_ret_pct=round(avg_r, 3),
        avg_strategy_ret_pct=round(avg_s, 3),
        brier_score=round(bs, 4),
        conformal_coverage_pct=round(cc, 1),
        recent_graded=graded[-10:],
    )

"""
Reproducible Multilingual NLP Evaluation Harness.

Scores `SentimentExtractor` against a labeled golden JSONL benchmark (EN/ZH-HK/KO)
reporting Accuracy, Macro-F1, Cohen's kappa, and per-class confusion counts.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from pydantic import BaseModel, Field

from sentiment_agent.agents.extractor import SentimentExtractor
from sentiment_agent.models import SocialPost

_LABELS = ("BULLISH", "NEUTRAL", "BEARISH")


class NLPEvalReport(BaseModel):
    n_samples: int
    accuracy_pct: float
    macro_f1: float
    cohen_kappa: float
    per_class_f1: Dict[str, float] = Field(default_factory=dict)
    misclassified: List[Dict[str, str]] = Field(default_factory=list)


def _cohen_kappa(y_true: List[str], y_pred: List[str]) -> float:
    n = len(y_true)
    if n == 0:
        return 0.0
    po = sum(1 for a, b in zip(y_true, y_pred) if a == b) / n
    ct_t = Counter(y_true)
    ct_p = Counter(y_pred)
    pe = sum((ct_t[c] / n) * (ct_p[c] / n) for c in _LABELS)
    if abs(1.0 - pe) < 1e-12:
        return 0.0
    return round((po - pe) / (1.0 - pe), 3)


def run_nlp_benchmark(
    golden_path: Path,
    extractor: SentimentExtractor | None = None,
) -> NLPEvalReport:
    """Evaluate extractor against a JSONL file of `{text, lang, label, ref_price}` rows."""
    ext = extractor or SentimentExtractor(use_llm=False)
    rows = [
        json.loads(line)
        for line in golden_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    y_true: List[str] = []
    y_pred: List[str] = []
    misses: List[Dict[str, str]] = []
    now = datetime.now(timezone.utc)

    for i, r in enumerate(rows):
        post = SocialPost(
            post_id=f"gold_{i}",
            source="golden_eval",
            actor_id="golden_eval",
            exchange="HKEX" if r.get("lang") == "zh" else "KRX",
            ticker="0700.HK" if r.get("lang") == "zh" else "005930.KS",
            timestamp_utc=now,
            text=r["text"],
            language=r.get("lang", "en"),
        )
        res = ext.extract_social_batch(
            [post],
            ref_price=float(r.get("ref_price", 100.0)),
            local_code="0700" if r.get("lang") == "zh" else "005930",
        )[0]
        truth = str(r["label"]).upper()
        pred = str(res.direction).upper()
        y_true.append(truth)
        y_pred.append(pred)
        if truth != pred:
            misses.append({"text": r["text"][:80], "lang": r.get("lang", "en"), "true": truth, "pred": pred})

    n = len(y_true)
    acc = round((sum(1 for a, b in zip(y_true, y_pred) if a == b) / max(1, n)) * 100.0, 1)
    per_f1: Dict[str, float] = {}
    for cls in _LABELS:
        tp = sum(1 for a, b in zip(y_true, y_pred) if a == cls and b == cls)
        fp = sum(1 for a, b in zip(y_true, y_pred) if a != cls and b == cls)
        fn = sum(1 for a, b in zip(y_true, y_pred) if a == cls and b != cls)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        per_f1[cls] = round(f1, 3)

    macro_f1 = round(sum(per_f1.values()) / len(_LABELS), 3)
    return NLPEvalReport(
        n_samples=n,
        accuracy_pct=acc,
        macro_f1=macro_f1,
        cohen_kappa=_cohen_kappa(y_true, y_pred),
        per_class_f1=per_f1,
        misclassified=misses,
    )

"""Offline evaluation: new user input -> top-K -> are the hidden games recovered?"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Case:
    """One evaluation user: games given as input and hidden target games."""
    items: np.ndarray  # input game indices
    hours: np.ndarray  # hours for the input games
    targets: np.ndarray  # hidden game indices


def topk(scores: np.ndarray, exclude: np.ndarray, k: int) -> np.ndarray:
    """Top-k indices by score, skipping `exclude`."""
    s = scores.astype(np.float64, copy=True)
    s[exclude] = -np.inf
    k = min(k, len(s) - len(exclude))
    idx = np.argpartition(-s, k - 1)[:k]
    return idx[np.argsort(-s[idx], kind="stable")]


def evaluate(model, cases: list[Case], ks=(10, 20)) -> dict:
    """Per-user Recall/NDCG/HitRate@K and catalog coverage."""
    kmax = max(ks)
    discounts = 1.0 / np.log2(np.arange(2, kmax + 2))
    per_user = {f"{m}@{k}": np.zeros(len(cases)) for k in ks for m in ("recall", "ndcg", "hit")}
    recommended = {k: set() for k in ks}
    for n, case in enumerate(cases):
        top = topk(model.scores(case.items, case.hours), case.items, kmax)
        hits = np.isin(top, case.targets)
        for k in ks:
            h = hits[:k]
            per_user[f"recall@{k}"][n] = h.sum() / len(case.targets)
            per_user[f"ndcg@{k}"][n] = (h * discounts[:k]).sum() / discounts[:min(k, len(case.targets))].sum()
            per_user[f"hit@{k}"][n] = float(h.any())
            recommended[k].update(top[:k].tolist())
    out = {name: float(v.mean()) for name, v in per_user.items()}
    out.update({f"ci95_{name}": float(1.96 * v.std(ddof=1) / np.sqrt(len(v))) for name, v in per_user.items()})
    n_items = len(model.scores(cases[0].items, cases[0].hours))
    out.update({f"coverage@{k}": len(recommended[k]) / n_items for k in ks})
    out["per_user"] = per_user
    return out


def paired_diff_ci(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """Mean difference (a - b) between two models on the same users, with a 95% CI half-width."""
    d = a - b
    return float(d.mean()), float(1.96 * d.std(ddof=1) / np.sqrt(len(d)))

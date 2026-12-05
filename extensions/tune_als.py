"""Re-tune ALS hyperparameters from review data only (for API-collected data).

Protocol A in compare_models.py needs other users' library tables, so it only runs on the public dataset.
API-collected data has reviews only, so here 20% of reviewers are held out of training and one of their
positive reviews is hidden and recovered (protocols B / B').

ALS is very sensitive to reg (on the public data reg=10 is worse than popularity and reg=100 is best).
The right reg depends on data size, so rerun this script when the data changes a lot and update
MODEL_PARAMS in playstyle/config.py.

Usage
    python extensions/tune_als.py
"""
from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compare_models import TOP_POPULAR, Without, manual_cases  # noqa: E402
from playstyle import config  # noqa: E402
from playstyle.dataset import build_trainset  # noqa: E402
from playstyle.evaluate import evaluate  # noqa: E402
from playstyle.model import ALS, Popularity, popularity_prior  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=config.PROCESSED_DIR)
    ap.add_argument("--factors", type=int, nargs="+", default=[64, 128])
    ap.add_argument("--reg", type=float, nargs="+", default=[10, 30, 100, 300, 1000])
    ap.add_argument("--alpha", type=float, nargs="+", default=[1, 5, 20])
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)

    inter = pd.read_parquet(args.data / "interactions.parquet")
    counts = inter[inter.voted_up].user.value_counts()
    eligible = np.sort(counts[counts >= 3].index.to_numpy())
    held = rng.choice(eligible, size=len(eligible) // 5, replace=False)
    train = build_trainset(inter[~inter.user.isin(set(held))])
    cases = manual_cases(inter, train.appids, held, rng)
    hot = np.argsort(-popularity_prior(train.items, train.n_items))[:TOP_POPULAR]
    cases_p = [c for c in cases if c.targets[0] not in set(hot.tolist())]
    print(f"train {train.n_users:,} × {train.n_items:,} / eval B {len(cases):,}, B' {len(cases_p):,} users")

    def score(model) -> tuple[float, float]:
        return (evaluate(model, cases, ks=(10,))["hit@10"],
                evaluate(Without(model, hot), cases_p, ks=(10,))["hit@10"])

    b, bp = score(Popularity().fit(*train.fit_args()))
    print(f"{'Popularity (baseline)':28s} B Hit@10 {b:.3f} | B' Hit@10 {bp:.3f}")
    results = []
    for f, r, a in itertools.product(args.factors, args.reg, args.alpha):
        b, bp = score(ALS(factors=f, reg=r, alpha=a).fit(*train.fit_args()))
        results.append((bp, b, f, r, a))
        print(f"factors={f:<4d} reg={r:<6g} alpha={a:<4g} B Hit@10 {b:.3f} | B' Hit@10 {bp:.3f}")
    bp, b, f, r, a = max(results)
    print(f"\nBest on B': MODEL_PARAMS = {{\"factors\": {f}, \"reg\": {float(r)}, \"alpha\": {float(a)}}}  "
          f"(B' Hit@10 {bp:.3f}, B Hit@10 {b:.3f})")


if __name__ == "__main__":
    main()

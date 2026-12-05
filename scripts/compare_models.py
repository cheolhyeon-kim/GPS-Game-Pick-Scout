"""Compare candidate models: Popularity / ItemKNN / EASE / ALS (fold-in).

Two evaluations mimic the app's two input paths.

    A. Library input (Steam ID -> GetOwnedGames path)
          Users who never wrote a review = new users entirely absent from training.
          Hide 20% of the games they played for 1 h or more and recover them from the rest of their history.
    B. Hand-picked input ("pick the games you like" path)
          Split reviewers into 5 folds and hold one fold out of training at a time (5-fold);
          hide one positive review per held-out user and recover it from the rest (no hours).
    B'. B with the 20 most popular games removed from candidates and targets.
          With hand-picked input we can't know what users own, so guessing well-known hits
          has little practical value. This strips that effect out.

Hyperparameters are chosen on A validation users; the reported numbers come from test users.

Usage
        python scripts/compare_models.py            # writes reports/model_comparison.{md,json}
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playstyle import config  # noqa: E402
from playstyle.dataset import build_trainset  # noqa: E402
from playstyle.evaluate import Case, evaluate, paired_diff_ci, topk  # noqa: E402
from playstyle.model import ALS, EASE, ItemKNN, Popularity, WithPrior, popularity_prior  # noqa: E402

ENGAGED_MIN = 60  # minimum playtime (min) that counts as really played
MIN_ENGAGED = 5  # minimum games an evaluation user must have
HOLDOUT_FRAC = 0.2
SELECT_METRIC = "ndcg@20"
BETAS = [-0.2, -0.1, 0.0, 0.1, 0.2]  # popularity weights to try
TOP_POPULAR = 20  # number of games treated as "everyone knows these"

GRIDS = {
    "itemknn": (ItemKNN, {"k": [50, 100, 300, 100000], "shrink": [0.0, 5.0, 20.0], "input_mode": ["binary", "log"]}),
    "ease": (EASE, {"lam": [1.0, 5.0, 20.0, 50.0, 100.0, 300.0, 1000.0], "input_mode": ["binary", "log"]}),
    "als": (ALS, {"factors": [32, 64, 128], "reg": [10.0, 30.0, 100.0, 300.0, 1000.0],
                  "alpha": [1.0, 5.0, 20.0]}),
}
ORDER = ["popularity", "itemknn", "ease", "als"]
LABELS = {"popularity": "Popularity (baseline)", "itemknn": "ItemKNN", "ease": "EASE", "als": "ALS + fold-in"}


def library_cases(lib: pd.DataFrame, appids: np.ndarray, user_list, rng) -> list[Case]:
    """Protocol A: hide 20% of each user's games played for 1 h or more."""
    sub = lib[lib.user.isin(set(user_list)) & (lib.playtime_forever > 0) & lib.appid.isin(set(appids))]
    cases = []
    for _, g in sub.groupby("user", sort=True):
        idx = np.searchsorted(appids, g.appid.to_numpy())
        minutes = g.playtime_forever.to_numpy()
        engaged = np.flatnonzero(minutes >= ENGAGED_MIN)
        if len(engaged) < MIN_ENGAGED:
            continue
        hide = rng.choice(engaged, size=max(1, int(round(len(engaged) * HOLDOUT_FRAC))), replace=False)
        keep = np.setdiff1d(np.arange(len(idx)), hide)
        cases.append(Case(idx[keep], minutes[keep] / 60.0, idx[hide]))
    return cases


def manual_cases(inter: pd.DataFrame, appids: np.ndarray, user_list, rng) -> list[Case]:
    """Protocol B: hide one positive review and give the rest as 'picked games' (default hours)."""
    pos = inter[inter.voted_up & inter.user.isin(set(user_list)) & inter.appid.isin(set(appids))]
    cases = []
    for _, g in pos.groupby("user", sort=True):
        idx = np.searchsorted(appids, g.appid.to_numpy())
        if len(idx) < 3:
            continue
        hide = rng.integers(len(idx))
        keep = np.delete(np.arange(len(idx)), hide)
        cases.append(Case(idx[keep], np.full(len(keep), config.MANUAL_HOURS), idx[[hide]]))
    return cases


def grid_search(cls, grid: dict, train, val_cases) -> tuple[dict, float, list]:
    """Grid search: pick the setting with the best SELECT_METRIC on validation users."""
    best, best_score, log = None, -1.0, []
    for values in itertools.product(*grid.values()):
        params = dict(zip(grid.keys(), values))
        score = evaluate(cls(**params).fit(*train.fit_args()), val_cases, ks=(20,))[SELECT_METRIC]
        log.append({**params, SELECT_METRIC: round(score, 4)})
        if score > best_score:
            best, best_score = params, score
    return best, best_score, log


def make(name: str, params: dict, seed: int = 0):
    if name == "popularity":
        return Popularity()
    if name == "als":
        return ALS(**params, seed=seed)
    return GRIDS[name][0](**params)


def pooled(evals: list[dict]) -> dict:
    """Concatenate per-user metrics across folds and recompute the mean and 95% CI."""
    keys = evals[0]["per_user"].keys()
    per_user = {k: np.concatenate([e["per_user"][k] for e in evals]) for k in keys}
    out = {k: float(v.mean()) for k, v in per_user.items()}
    out.update({f"ci95_{k}": float(1.96 * v.std(ddof=1) / np.sqrt(len(v))) for k, v in per_user.items()})
    out["coverage@10"] = float(np.mean([e["coverage@10"] for e in evals]))
    out["n"] = len(next(iter(per_user.values())))
    out["per_user"] = per_user
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=config.PROCESSED_DIR)
    ap.add_argument("--out", type=Path, default=config.ROOT / "reports")
    ap.add_argument("--n-eval", type=int, default=3000, help="number of protocol A val/test users (each)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)
    t0 = time.time()

    inter = pd.read_parquet(args.data / "interactions.parquet")
    lib = pd.read_parquet(args.data / "libraries.parquet")
    known = set(pd.read_parquet(args.data / "games.parquet", columns=["appid"]).appid)
    inter = inter[inter.appid.isin(known)]  # same rule as train.py: only games with a known name
    train = build_trainset(inter)
    print(f"[train] {train.n_users:,} reviewers × {train.n_items:,} games, {len(train.users):,} positive reviews "
                f"(density {len(train.users) / train.n_users / train.n_items:.2%})")

    # --- protocol A users: library users who never wrote a review
    reviewers = set(inter.user.unique())
    pool = np.sort(np.array([u for u in lib.user.unique() if u not in reviewers]))
    picked = rng.choice(pool, size=min(len(pool), args.n_eval * 4), replace=False)
    cases_a = library_cases(lib, train.appids, picked, rng)
    rng.shuffle(cases_a)
    val_a, test_a = cases_a[:args.n_eval], cases_a[args.n_eval:args.n_eval * 2]
    print(f"[eval] A val {len(val_a):,} / A test {len(test_a):,} users")

    # --- grid search (A val)
    chosen, search_logs = {"popularity": {}}, {}
    for name, (cls, grid) in GRIDS.items():
        chosen[name], score, search_logs[name] = grid_search(cls, grid, train, val_a)
        print(f"[tune] {name}: {chosen[name]}  (val {SELECT_METRIC}={score:.4f})")

    # --- A test (ALS starts from random values, so average over 3 seeds)
    res_a, per_user_a, fitted = {}, {}, {}
    for name in ORDER:
        seeds = (0, 1, 2) if name == "als" else (0,)
        runs = []
        for seed in seeds:
            model = make(name, chosen[name], seed).fit(*train.fit_args())
            runs.append(evaluate(model, test_a))
            fitted.setdefault(name, model)
        per_user_a[name] = runs[0].pop("per_user")
        res_a[name] = {k: float(np.mean([r[k] for r in runs])) for k in runs[0] if k != "per_user"}
        if name == "als":
            res_a[name]["seed_std_ndcg@20"] = float(np.std([r["ndcg@20"] for r in runs]))

    # --- B: 5-fold (every fold is tested). B' removes the 20 most popular games from candidates and targets
    pos_counts = inter[inter.voted_up].user.value_counts()
    eligible = np.sort(pos_counts[pos_counts >= 3].index.to_numpy())
    folds = np.array_split(rng.permutation(eligible), 5)
    variants = {name: 0.0 for name in ORDER}  # table rows: model name -> beta
    best = max(GRIDS, key=lambda n: max(r[SELECT_METRIC] for r in search_logs[n]))
    sweep = {f"{best} beta={b:+.1f}": b for b in BETAS}
    fold_b = {k: [] for k in [*variants, *sweep]}
    fold_bp = {k: [] for k in [*variants, *sweep]}
    for held in folds:
        tr = build_trainset(inter[~inter.user.isin(set(held))])
        cases = manual_cases(inter, tr.appids, held, rng)
        prior = popularity_prior(tr.items, tr.n_items)
        hot = np.argsort(-prior)[:TOP_POPULAR]
        cases_p = [c for c in cases if c.targets[0] not in set(hot.tolist())]
        models = {name: make(name, chosen[name]).fit(*tr.fit_args()) for name in ORDER}
        for key in fold_b:
            m = models[key] if key in variants else WithPrior(models[best], prior, sweep[key])
            fold_b[key].append(evaluate(m, cases, ks=(10,)))
            fold_bp[key].append(evaluate(Without(m, hot), cases_p, ks=(10,)))
    res_b = {k: pooled(v) for k, v in fold_b.items()}
    res_bp = {k: pooled(v) for k, v in fold_bp.items()}
    for r in (*res_b.values(), *res_bp.values()):
        r.pop("per_user")
    print(f"[eval] B test {res_b[best]['n']:,} / B' test {res_bp[best]['n']:,} users")

    # --- popularity concentration: share of top-10 slots taken by the 20 most popular games (A test)
    prior_all = popularity_prior(train.items, train.n_items)
    hot_all = set(np.argsort(-prior_all)[:TOP_POPULAR].tolist())

    def concentration(model) -> float:
        got = sum(len(hot_all.intersection(topk(model.scores(c.items, c.hours), c.items, 10).tolist())) for c in test_a)
        return got / (10 * len(test_a))

    for name in ORDER:
        res_a[name]["top_popular_share@10"] = concentration(fitted[name])
    beta_rows = []
    for key, b in sweep.items():
        m = WithPrior(fitted[best], prior_all, b)
        ea = evaluate(m, test_a, ks=(20,))
        beta_rows.append({"beta": b, "A_ndcg@20": ea["ndcg@20"], "A_top_popular_share@10": concentration(m),
                          "B_hit@10": res_b[key]["hit@10"], "B_ci95": res_b[key]["ci95_hit@10"],
                          "Bp_hit@10": res_bp[key]["hit@10"], "Bp_ci95": res_bp[key]["ci95_hit@10"]})

    # --- for reference: training on play history instead of reviews (same A test)
    eval_users = set(picked)
    ref_users = rng.choice(np.array([u for u in pool if u not in eval_users]), size=20000, replace=False)
    ref = lib[lib.user.isin(set(ref_users)) & (lib.playtime_forever >= ENGAGED_MIN) & lib.appid.isin(set(train.appids))]
    ru, _ = pd.factorize(ref.user)
    ri = np.searchsorted(train.appids, ref.appid.to_numpy())
    ref_model = EASE(lam=300.0).fit(ru, ri, ref.playtime_forever.to_numpy() / 60.0, ru.max() + 1, train.n_items)
    ref_a = evaluate(ref_model, test_a)
    ref_a.pop("per_user")
    ref_a["top_popular_share@10"] = concentration(ref_model)

    # --- gap between the best and the runner-up (paired on the same users)
    others = sorted([n for n in GRIDS if n != best], key=lambda n: -res_a[n]["ndcg@20"])
    d_a = paired_diff_ci(per_user_a[best]["ndcg@20"], per_user_a[others[0]]["ndcg@20"])

    summary = {
        "data": {"train_users": train.n_users, "items": train.n_items, "train_pos": int(len(train.users)),
                 "A_val": len(val_a), "A_test": len(test_a), "B_test": res_b[best]["n"], "Bp_test": res_bp[best]["n"],
                 "median_inputs_A": float(np.median([len(c.items) for c in test_a]))},
        "chosen_params": chosen, "best_model": best,
        "A": res_a, "B": {k: res_b[k] for k in ORDER}, "Bp": {k: res_bp[k] for k in ORDER},
        "beta_sweep": beta_rows,
        "library_reference": {"params": {"model": "EASE", "lam": 300.0, "train": "play history of 20,000 users"}, "A": ref_a},
        "diff_A_ndcg@20": {"pair": f"{best} - {others[0]}", "diff": d_a[0], "ci95": d_a[1]},
        "search": search_logs,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "model_comparison.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    write_markdown(summary, args.out / "model_comparison.md")
    print(f"[done] {time.time() - t0:.0f}s → {args.out}/model_comparison.md")


class Without:
    """Wrapper that removes some games from the candidates (for B')."""

    def __init__(self, model, drop: np.ndarray):
        self.model, self.drop = model, drop

    def scores(self, items, hours):
        s = np.array(self.model.scores(items, hours), dtype=np.float64)
        s[self.drop] = -1e9
        return s


def write_markdown(s: dict, path: Path) -> None:
    d, best = s["data"], s["best_model"]
    pm = lambda src, m: f"{src[m]:.3f} ± {src['ci95_' + m]:.3f}"  # noqa: E731

    def row(label, a, b, bp, params):
        tail = f"{pm(b, 'hit@10')} | {pm(bp, 'hit@10')}" if b else "– | –"
        return (f"| {label} | {pm(a, 'recall@20')} | {pm(a, 'ndcg@20')} | {pm(a, 'hit@10')} | {a['coverage@20']:.0%} | "
                f"{a['top_popular_share@10']:.0%} | {tail} | `{json.dumps(params, ensure_ascii=False)}` |")

    lines = [
        "# Model comparison", "",
        f"- Training: {d['train_users']:,} reviewers × {d['items']:,} games, {d['train_pos']:,} positive reviews",
        f"- Evaluation A — library input (new users who never reviewed): {d['A_test']:,} test users, median {d['median_inputs_A']:.0f} input games",
        f"- Evaluation B — hand-picked input (reviewers held out of training, 5-fold): {d['B_test']:,} test users",
        f"- Evaluation B' — B without the {TOP_POPULAR} most popular games in candidates and targets: {d['Bp_test']:,} test users",
        "- Hyperparameters chosen by A val NDCG@20. ± is the 95% confidence interval.",
        f"- Popularity concentration = share of top-10 slots taken by the {TOP_POPULAR} most popular games (A test).", "",
        "| Model | A Recall@20 | A NDCG@20 | A Hit@10 | A Coverage@20 | A Popularity conc. | B Hit@10 | B' Hit@10 | Setting |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name in ORDER:
        label = f"**{LABELS[name]}**" if name == best else LABELS[name]
        lines.append(row(label, s["A"][name], s["B"][name], s["Bp"][name], s["chosen_params"][name]))
    ref = s["library_reference"]
    lines.append(row("Reference: EASE trained on play history", ref["A"], None, None, ref["params"]))
    df = s["diff_A_ndcg@20"]
    lines += ["", f"A NDCG@20 difference ({df['pair']}, paired on the same users): {df['diff']:+.4f} ± {df['ci95']:.4f}",
                        f"A NDCG@20 std over 3 ALS seeds: {s['A']['als']['seed_std_ndcg@20']:.5f}", "",
                        f"## Popularity weight (beta) — adding beta × popularity to {LABELS[best]} scores", "",
                        "| beta | A NDCG@20 | A Popularity conc. | B Hit@10 | B' Hit@10 |", "|---|---|---|---|---|"]
    lines += [f"| {r['beta']:+.1f} | {r['A_ndcg@20']:.3f} | {r['A_top_popular_share@10']:.0%} | "
              f"{r['B_hit@10']:.3f} ± {r['B_ci95']:.3f} | {r['Bp_hit@10']:.3f} ± {r['Bp_ci95']:.3f} |" for r in s["beta_sweep"]]
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()

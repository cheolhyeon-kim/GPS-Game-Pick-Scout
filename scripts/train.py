"""Train the models and build everything the app needs.

Input   data/processed/  (interactions, aspect_counts, games, [libraries])
Output  artifacts/
                model_play.npz     play-based model (EASE) weights
                model_review.npz   review-based model (ALS) item vectors
                games.parquet      game table for the app (genres, price, ratings, last-30-day rating, review highlights, characters)
                meta.json          model settings, data date, character baseline shares
                sample_users.json  hand-made example profiles for trying the app (playstyle/examples.py)

Usage
    python scripts/train.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playstyle import config  # noqa: E402
from playstyle.dataset import build_trainset  # noqa: E402
from playstyle.model import MODELS, save_model  # noqa: E402
from playstyle.persona import classify, persona_keys_for, population_baseline, tier_thresholds  # noqa: E402
from playstyle.textstats import ASPECT_NAMES  # noqa: E402


def review_summaries(aspects: pd.DataFrame) -> pd.Series:
    """One-line highlight per game: the 2-3 aspects praised unusually often compared with other games.

    Uses only the share of positive reviews mentioning each aspect, never the review text.
    """
    counts = aspects.set_index("appid")
    global_share = counts[ASPECT_NAMES].sum() / max(counts.n_text.sum(), 1)
    out = {}
    for appid, row in counts.iterrows():
        n = int(row.n_text)
        if n < config.SUMMARY_MIN_REVIEWS:
            continue
        share = row[ASPECT_NAMES] / n
        lift = share / global_share.clip(lower=1e-6)
        ok = (share >= config.SUMMARY_MIN_SHARE) & (row[ASPECT_NAMES] >= 3) & (lift >= 1.15)
        picks = lift[ok].sort_values(ascending=False).head(3)
        if len(picks) == 0:  # no standout aspect: just take the most mentioned ones
            picks = share[share >= config.SUMMARY_MIN_SHARE].sort_values(ascending=False).head(2)
        if len(picks):
            out[appid] = "Praised for: " + ", ".join(f"{name} ({share[name]:.0%})" for name in picks.index)
    return pd.Series(out, dtype=object)


def build_games(games: pd.DataFrame, inter: pd.DataFrame, aspects: pd.DataFrame,
                catalog: np.ndarray) -> tuple[pd.DataFrame, int]:
    """Game table for the app: candidates (catalog) plus the other games used only for character scoring."""
    g = games.copy()
    g["personas"] = g.genres.map(persona_keys_for)
    g["tags"] = g.tags.map(lambda t: list(t)[:5])

    stats = inter.groupby("appid").voted_up.agg(n_pos="sum", n_all="size")
    g = g.merge(stats, left_on="appid", right_index=True, how="left").fillna({"n_pos": 0, "n_all": 0})
    g["n_pos"] = g.n_pos.astype(int)
    g["n_neg"] = (g.n_all - g.n_pos).astype(int)
    g["pos_ratio"] = (g.n_pos / g.n_all.where(g.n_all > 0)).fillna(0.0)

    snapshot = int(inter.timestamp_created.max())  # data date = time of the most recent review
    recent = inter[inter.timestamp_created >= snapshot - config.RECENT_DAYS * 86400]
    rstats = recent.groupby("appid").voted_up.agg(recent_pos="sum", recent_n="size")
    g = g.merge(rstats, left_on="appid", right_index=True, how="left").fillna({"recent_pos": 0, "recent_n": 0})
    g["recent_n"] = g.recent_n.astype(int)
    g["recent_ratio"] = (g.recent_pos / g.recent_n.where(g.recent_n > 0)).fillna(0.0)
    g["recent_good"] = (g.recent_n >= config.RECENT_MIN_REVIEWS) & (g.recent_ratio >= config.RECENT_MIN_RATIO)

    g["summary"] = g.appid.map(review_summaries(aspects)).fillna("")
    g["item_idx"] = g.appid.map({int(a): i for i, a in enumerate(catalog)}).fillna(-1).astype(int)

    # Games without store metadata (genres) are delisted titles or non-games (videos etc.).
    # They still count toward a user's history but are never recommended.
    g["recommendable"] = (g.item_idx >= 0) & (g.genres.map(len) > 0)

    keep = (g.item_idx >= 0) | (g.personas.map(len) > 0)
    cols = ["appid", "name", "genres", "tags", "personas", "price", "currency", "is_free", "release_date",
            "header_image", "item_idx", "recommendable", "n_pos", "n_neg", "pos_ratio", "recent_n",
            "recent_ratio", "recent_good", "summary"]
    return g.loc[keep, cols].reset_index(drop=True), snapshot


def persona_baseline(lib: pd.DataFrame | None, inter: pd.DataFrame, genre_map: dict) -> tuple[dict, str]:
    """Character baseline (average user's genre shares). From the library table if present, else from reviews."""
    if lib is not None:
        played = lib[lib.playtime_forever > 0]
        codes, _ = pd.factorize(played.user)
        return population_baseline(codes, played.appid.to_numpy(), played.playtime_forever.to_numpy(), genre_map), "libraries"
    pos = inter[inter.voted_up]
    codes, _ = pd.factorize(pos.user)
    minutes = pos.playtime_at_review.fillna(pos.playtime_forever).fillna(60.0).clip(lower=1.0)
    return population_baseline(codes, pos.appid.to_numpy(), minutes.to_numpy(), genre_map), "reviews"


def build_examples(table: pd.DataFrame) -> list[dict]:
    """Example profiles from playstyle/examples.py: hand-written, made-up gamers (no real user records).

    Titles are resolved to appids through the game table; unknown titles are skipped.
    """
    from playstyle.examples import EXAMPLES

    appid_of = dict(zip(table.name, table.appid))
    samples = []
    for i, ex in enumerate(EXAMPLES):
        games = [{"appid": int(appid_of[n]), "playtime_forever": int(h * 60), "playtime_2weeks": int(r * 60)}
                 for n, h, r in ex["games"] if n in appid_of]
        samples.append({"label": f"Sample {chr(65 + i)} · {ex['name']} ({len(games)} games)", "games": games})
    return samples


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=config.PROCESSED_DIR)
    ap.add_argument("--out", type=Path, default=config.ARTIFACT_DIR)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    inter = pd.read_parquet(args.data / "interactions.parquet")
    aspects = pd.read_parquet(args.data / "aspect_counts.parquet")
    games = pd.read_parquet(args.data / "games.parquet")
    lib_path = args.data / "libraries.parquet"
    lib = pd.read_parquet(lib_path) if lib_path.exists() else None

    # 1) training data (appids without even a name cannot be shown, so they are dropped)
    inter = inter[inter.appid.isin(set(games.appid))]
    # the candidate set (catalog) is defined by reviews and shared by both models
    train = build_trainset(inter)

    # 2) game table
    table, snapshot = build_games(games, inter, aspects, train.appids)
    table.to_parquet(args.out / "games.parquet", index=False)
    cat = table[table.recommendable]
    print(f"[games] all {len(table):,} / model catalog {int((table.item_idx >= 0).sum()):,} / candidates {len(cat):,}, "
                f"with highlights {int((cat.summary != '').sum()):,}, rated well in last {config.RECENT_DAYS} days {int(cat.recent_good.sum())}")

    # 3) character baseline + samples
    genre_map = {int(a): list(p) for a, p in zip(table.appid, table.personas) if len(p)}
    baseline, source = persona_baseline(lib, inter, genre_map)
    if lib is not None:
        played = lib[lib.playtime_forever > 0]
        codes, _ = pd.factorize(played.user)
        tiers = tier_thresholds(codes, played.appid.to_numpy(), played.playtime_forever.to_numpy(), genre_map, baseline)
    else:
        tiers = {k: list(v) for k, v in config.DEFAULT_TIER_HOURS.items()}
    print("[tier] 1st/2nd class thresholds (h): " + ", ".join(f"{config.PERSONAS[k]['name']} {a:g}/{b:g}" for k, (a, b) in tiers.items()))
    samples = build_examples(table)
    (args.out / "sample_users.json").write_text(json.dumps(samples, ensure_ascii=False), encoding="utf-8")
    print(f"[persona] baseline shares ({source}): " + ", ".join(
            f"{config.PERSONAS[k]['name']} {v:.1%}" for k, v in baseline.items()) + f" / {len(samples)} samples")

    # 4) the two recommenders (play-based / review-based)
    trained = {}
    for key, rc in config.RECOMMENDERS.items():
        if rc["source"] == "reviews":
            args_fit = train.fit_args()
            size = f"{train.n_users:,} reviewers, {len(train.users):,} positive reviews"
        else:
            if lib is None:
                print(f"[model:{key}] skipped: no library table (libraries.parquet)")
                continue
            d = lib[(lib.playtime_forever >= rc["min_minutes"]) & lib.appid.isin(set(train.appids))]
            users, _ = pd.factorize(d.user)
            items = np.searchsorted(train.appids, d.appid.to_numpy())
            args_fit = (users, items, d.playtime_forever.to_numpy() / 60.0, int(users.max()) + 1, train.n_items)
            size = f"{int(users.max()) + 1:,} users, {len(d):,} play records"
        model = MODELS[rc["model"]](**rc["params"]).fit(*args_fit)
        save_model(model, args.out / f"model_{key}.npz")
        trained[key] = {"name": rc["model"], "params": rc["params"], "beta": config.PRIOR_BETA, "label": rc["label"]}
        print(f"[model:{key}] {rc['label']} = {rc['model']} {rc['params']} — {size}, {train.n_items:,} games")
    (args.out / "model.npz").unlink(missing_ok=True)  # remove the old single-model file

    # 5) metadata
    meta = {
        "models": trained,
        "default_model": config.DEFAULT_RECOMMENDER if config.DEFAULT_RECOMMENDER in trained else next(iter(trained)),
        "snapshot": snapshot,
        "snapshot_date": pd.Timestamp(snapshot, unit="s").strftime("%Y-%m-%d"),
        "n_reviews": int(len(inter)), "n_train_users": int(train.n_users), "n_items": int(train.n_items),
        "recent_days": config.RECENT_DAYS,
        "persona_baseline": baseline, "persona_baseline_source": source, "tier_hours": tiers,
    }
    (args.out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[done] data date {meta['snapshot_date']} -> {args.out}/")


if __name__ == "__main__":
    main()

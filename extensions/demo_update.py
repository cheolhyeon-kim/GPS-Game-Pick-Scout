"""[Extension demo] Shows that "collect new data, retrain, and newer games enter the recommendations".

⚠️ The reviews and playtime added here are **simulated data**, not real Steam users.
      Only game names, genres and release dates come from real metadata (Steam Store Games, CC BY 4.0).
      To reflect real recent data, use data collected with extensions/collect_reviews.py (review API)
      and the Steam profile integration (libraries); training is exactly the same as in this script.

What it does
    1) copy data/processed to data/demo_processed
    2) add simulated reviews and playtime for 18 games released after the 2016-09 data date
          - take the 4 existing hits whose genres (character lines) overlap most as "similar games", and assume some
              of their players "tried the new game and reviewed it" (real launches are also picked up by such players first)
          - review dates fall in the 30 days before DEMO_DATE, so they also count as "rated well in the last 30 days"
    3) run scripts/train.py unchanged and save to artifacts_demo/ (meta.json is flagged with demo_synthetic)

See it in the app:  streamlit run app.py  ->  add ?data=demo to the URL  (or the 'Extension demo' switch at the bottom of the sidebar)

Usage:  python extensions/demo_update.py [--seed 7]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playstyle import config  # noqa: E402
from playstyle.persona import persona_keys_for  # noqa: E402

SRC = config.PROCESSED_DIR
DST = config.DATA_DIR / "demo_processed"
OUT = config.ROOT / "artifacts_demo"
DEMO_DATE = datetime(2026, 11, 30, tzinfo=timezone.utc)

# games released after the data date (2016-09-18) and missing from the current model (real Steam appids)
NEW_GAMES = {
    367520: "Hollow Knight", 268910: "Cuphead", 588650: "Dead Cells", 240720: "Getting Over It with Bennett Foddy",
    435150: "Divinity: Original Sin 2", 253230: "A Hat in Time", 481510: "Night in the Woods",
    501300: "What Remains of Edith Finch", 594570: "Total War: WARHAMMER II", 646570: "Slay the Spire",
    644930: "They Are Billions", 466560: "Northgard", 493340: "Planet Coaster", 457140: "Oxygen Not Included",
    558990: "Opus Magnum", 544330: "Snake Pass", 421020: "DiRT 4", 582660: "Black Desert Online",
}
N_REVIEWERS = (150, 400)  # simulated reviewers per game (about the top 1% of existing games)
N_PLAYERS = (4000, 9000)  # simulated players per game (about the top 1% of existing games)
POS_RATE = (0.80, 0.95)  # share of positive reviews


def anchors_for(appid: int, genre_map: dict, popular: pd.Series, k: int = 4) -> list[int]:
    """The k existing hits with the most similar genres (character lines)."""
    mine = set(genre_map[appid])
    scored = []
    for a, n in popular.items():
        other = set(genre_map.get(int(a), []))
        if not other:
            continue
        jac = len(mine & other) / len(mine | other)
        scored.append((jac * np.log1p(n), int(a)))
    return [a for _, a in sorted(scored, reverse=True)[:k]]


def pick(pool: pd.Series, n: int, rng) -> np.ndarray:
    """pool: user -> number of similar games played. Heavier players are more likely to be drawn."""
    n = min(n, len(pool))
    w = pool.to_numpy(dtype=float) ** 2
    return rng.choice(pool.index.to_numpy(), size=n, replace=False, p=w / w.sum())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)

    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST)
    games = pd.read_parquet(DST / "games.parquet")
    inter = pd.read_parquet(DST / "interactions.parquet")
    lib = pd.read_parquet(DST / "libraries.parquet")

    genre_map = {int(a): persona_keys_for(list(g)) for a, g in zip(games.appid, games.genres)}
    meta = games.set_index("appid")
    missing = [a for a in NEW_GAMES if a not in meta.index]
    if missing:
        raise SystemExit(f"Games missing from the metadata: {missing}")

    played = lib[lib.playtime_forever >= 120]
    liked = inter[inter.voted_up]
    popular = played.appid.value_counts().head(300)

    t_end = int(DEMO_DATE.timestamp())
    new_rev, new_lib = [], []
    for appid, name in NEW_GAMES.items():
        personas = genre_map[appid]
        anchors = anchors_for(appid, genre_map, popular)
        # reviews: drawn from reviewers who recommended the similar games
        rev_pool = liked[liked.appid.isin(anchors)].user.value_counts()
        users = pick(rev_pool, int(rng.integers(*N_REVIEWERS)), rng)
        up = rng.random(len(users)) < rng.uniform(*POS_RATE)
        hours = rng.lognormal(np.log(25), 0.9, len(users))
        new_rev.append(pd.DataFrame({
            "user": users, "appid": np.int32(appid), "voted_up": up,
            "playtime_at_review": (hours * 60).astype("float32"), "playtime_forever": (hours * 60 * 1.3).astype("float32"),
            "timestamp_created": t_end - rng.integers(3600, 29 * 86400, len(users)), "language": "english"}))
        # library rows: drawn from users who played the similar games for 2 h or more
        lib_pool = played[played.appid.isin(anchors)].user.value_counts()
        players = pick(lib_pool, int(rng.integers(*N_PLAYERS)), rng)
        mins = (rng.lognormal(np.log(20), 1.0, len(players)) * 60).astype("int32")
        two = np.where(rng.random(len(players)) < 0.35, np.minimum(mins, rng.integers(60, 1200, len(players))), 0)
        new_lib.append(pd.DataFrame({"user": players, "appid": np.int32(appid), "playtime_forever": mins,
                                     "playtime_2weeks": two.astype("int32")}))
        print(f"  + {name:<36} {'/'.join(config.PERSONAS[p]['name'] for p in personas):<16} "
                    f"{len(users):>3} reviews ({up.mean():.0%} positive) · {len(players):,} players · similar: "
              + ", ".join(str(meta.loc[a, "name"])[:18] for a in anchors))

    add_rev, add_lib = pd.concat(new_rev), pd.concat(new_lib)
    inter = pd.concat([inter, add_rev.astype(inter.dtypes.to_dict())], ignore_index=True)
    lib = pd.concat([lib, add_lib.astype(lib.dtypes.to_dict())], ignore_index=True).drop_duplicates(["user", "appid"], keep="first")
    inter.to_parquet(DST / "interactions.parquet", index=False)
    lib.to_parquet(DST / "libraries.parquet", index=False)
    print(f"[demo] added {len(add_rev):,} simulated reviews and {len(add_lib):,} simulated play records -> {DST}")

    subprocess.run([sys.executable, str(ROOT / "scripts" / "train.py"), "--data", str(DST), "--out", str(OUT)], check=True)
    # keep the original example profiles so the before/after comparison uses the same inputs
    shutil.copy(config.ARTIFACT_DIR / "sample_users.json", OUT / "sample_users.json")
    m = json.loads((OUT / "meta.json").read_text(encoding="utf-8"))
    m["demo_synthetic"] = {
        "note": "Retrained on simulated data for the extension demo. Reviews and playtime for the newer games are not from real users.",
        "new_games": {str(a): n for a, n in NEW_GAMES.items()},
        "n_synthetic_reviews": int(len(add_rev)), "n_synthetic_library_rows": int(len(add_lib)), "seed": args.seed}
    (OUT / "meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[demo] done -> {OUT}  (add ?data=demo to the app URL)")


if __name__ == "__main__":
    main()

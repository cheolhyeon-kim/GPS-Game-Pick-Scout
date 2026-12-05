"""Incremental collection from the Steam review API -> data/processed/ (same tables as prepare_ucsd.py).

For each game, reviews are read newest first and reading stops at the first review seen last time.
Review text is never stored: only whether each aspect (story, co-op, ...) is mentioned is counted, then the text is dropped.
Author steamids are stored as hashes.

Usage
    python extensions/collect_reviews.py --apps data/seed_appids.txt --max-pages 3
        python extensions/collect_reviews.py --max-pages 50 --limit 200     # first run, go deep into older reviews

Notes
        - Do not mix with data/processed built from the 2016 public dataset. When switching to API collection,
            start from an empty data/processed (otherwise "last 30 days" ratings are distorted).
        - Without a key, the review API (GetAppReviews) shares a public quota. Keep --pause generous.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playstyle import config  # noqa: E402
from playstyle.steam_api import SteamAPIError, get_appdetails, iter_reviews  # noqa: E402
from playstyle.store import (hash_user, merge_aspect_counts, merge_interactions,  # noqa: E402
                            normalize_interactions, read_parquet_or_none)
from playstyle.textstats import ASPECT_NAMES, aspect_flags, has_text  # noqa: E402


def reviews_to_tables(rows: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """API review list -> (interactions, aspect_counts). The text is dropped here."""
    inter = pd.DataFrame([{
        "user": hash_user(r["steamid"]), "appid": r["appid"], "voted_up": r["voted_up"],
        "playtime_at_review": r["playtime_at_review"], "playtime_forever": r["playtime_forever"],
        "timestamp_created": r["timestamp_created"], "language": r["language"],
    } for r in rows])
    aspect_rows = [(r["appid"], 1, *aspect_flags(r["review"]))
                   for r in rows if r["voted_up"] and has_text(r["review"])]
    aspects = pd.DataFrame(aspect_rows, columns=["appid", "n_text", *ASPECT_NAMES])
    return normalize_interactions(inter), aspects


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apps", type=Path, default=config.DATA_DIR / "seed_appids.txt", help="appids to collect (one per line)")
    ap.add_argument("--out", type=Path, default=config.PROCESSED_DIR)
    ap.add_argument("--max-pages", type=int, default=3, help="max pages per game (100 reviews per page)")
    ap.add_argument("--limit", type=int, default=0, help="games to process in this run (0 = all)")
    ap.add_argument("--pause", type=float, default=1.0, help="seconds between requests")
    ap.add_argument("--no-details", action="store_true", help="skip game metadata (appdetails)")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    appids = [int(x) for x in args.apps.read_text().split() if x.strip().isdigit()]
    state_path = args.out / "collect_state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    # least recently checked games first, so a daily --limit run cycles through all games
    appids.sort(key=lambda a: state.get(str(a), {}).get("checked", 0))
    if args.limit:
        appids = appids[:args.limit]

    rows, failed = [], 0
    for n, appid in enumerate(appids, 1):
        entry = state.setdefault(str(appid), {"since": 0, "checked": 0})
        try:
            new = list(iter_reviews(appid, since=entry["since"], max_pages=args.max_pages, pause=args.pause))
        except SteamAPIError as e:
            failed += 1
            print(f"  [skip] {appid}: {e}")
            continue
        if new:
            entry["since"] = max(r["timestamp_created"] for r in new)
            rows.extend(new)
        entry["checked"] = int(time.time())
        if n % 50 == 0:
            print(f"  {n}/{len(appids)} games, {len(rows):,} new reviews")
        time.sleep(args.pause)

    if rows:
        inter, aspects = reviews_to_tables(rows)
        inter = merge_interactions(read_parquet_or_none(args.out / "interactions.parquet"), inter)
        aspects = merge_aspect_counts(read_parquet_or_none(args.out / "aspect_counts.parquet"), aspects)
        inter.to_parquet(args.out / "interactions.parquet", index=False)
        aspects.to_parquet(args.out / "aspect_counts.parquet", index=False)
    state_path.write_text(json.dumps(state))  # record progress only after the data is saved
    print(f"[reviews] checked {len(appids)} games ({failed} failed), {len(rows):,} new reviews")

    if not args.no_details:
        games = read_parquet_or_none(args.out / "games.parquet")
        known = set(games.appid) if games is not None else set()
        todo = [a for a in appids if a not in known]
        fetched = []
        for appid in todo:
            try:
                d = get_appdetails(appid)
            except SteamAPIError as e:
                print(f"  [skip] appdetails {appid}: {e}")
                continue
            if d:
                fetched.append(d)
            time.sleep(max(args.pause, 1.5))  # appdetails is limited to roughly 200 requests per 5 minutes
        if fetched:
            new_games = pd.DataFrame(fetched)
            games = new_games if games is None else pd.concat([games, new_games], ignore_index=True)
            games.drop_duplicates("appid", keep="last").to_parquet(args.out / "games.parquet", index=False)
        print(f"[games] {len(fetched)} new metadata rows ({len(todo)} requests)")


if __name__ == "__main__":
    main()

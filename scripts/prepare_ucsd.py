"""UCSD Steam public dataset -> the project's common schema.

It carries the same fields as the Steam review API (author ID, recommended or not, playtime, time, review text),
and ends up in the same tables as API collection (extensions/collect_reviews.py), so every later step
runs the same regardless of the data source.

Input (data/raw/ucsd/)
        user_reviews.json.gz   reviews per author: item_id, recommend, posted, review
        users_items.json.gz    libraries per user: playtime_forever, playtime_2weeks (same shape as GetOwnedGames)
        steam_games.json.gz    game metadata: name, genres, tags, price, release date
        steam.csv              (optional) Steam Store Games dataset; fills in genres missing above

Output (data/processed/)
    interactions.parquet, aspect_counts.parquet, games.parquet, libraries.parquet

Usage
    python scripts/prepare_ucsd.py --raw data/raw/ucsd --out data/processed
"""
from __future__ import annotations

import argparse
import ast
import calendar
import gzip
import html
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playstyle.store import hash_user, merge_aspect_counts, merge_interactions, normalize_interactions  # noqa: E402
from playstyle.textstats import ASPECT_NAMES, aspect_flags, has_text  # noqa: E402

MONTHS = {m: i for i, m in enumerate(calendar.month_name) if m}
POSTED_RE = re.compile(r"Posted (\w+) (\d{1,2})(?:, (\d{4}))?")
USER_RE = re.compile(r"^\{'user_id': '([^']*)', 'items_count': (\d+), 'steam_id': '(\d+)'")
ITEM_RE = re.compile(
    r"\{'item_id': '(\d+)', 'item_name': (.*?), 'playtime_forever': (\d+), 'playtime_2weeks': (\d+)\}"
)


def parse_posted(posted: str, crawl_year: int) -> int | None:
    """'Posted November 5, 2011.' -> unix seconds. Without a year, the crawl year is assumed."""
    m = POSTED_RE.search(posted or "")
    if not m or m.group(1) not in MONTHS:
        return None
    year = int(m.group(3)) if m.group(3) else crawl_year
    try:
        ts = pd.Timestamp(year=year, month=MONTHS[m.group(1)], day=int(m.group(2)), tz="UTC")
    except ValueError:  # e.g. February 29 in a non-leap year
        return None
    return int(ts.timestamp())


def load_libraries(path: Path) -> tuple[pd.DataFrame, dict[str, str], dict[int, str]]:
    """users_items -> (library table, user_id -> steam_id, appid -> game name)."""
    users, apps, forever, two_weeks = [], [], [], []
    id_map: dict[str, str] = {}
    names: dict[int, str] = {}
    seen: set[str] = set()
    mismatched = 0
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            m = USER_RE.match(line)
            if not m:
                continue
            user_id, items_count, steam_id = m.group(1), int(m.group(2)), m.group(3)
            if steam_id in seen:  # the source lists some users twice
                continue
            seen.add(steam_id)
            id_map[user_id] = steam_id
            items = ITEM_RE.findall(line)
            mismatched += len(items) != items_count
            key = hash_user(steam_id)
            for item_id, raw_name, pf, p2 in items:
                appid = int(item_id)
                users.append(key)
                apps.append(appid)
                forever.append(int(pf))
                two_weeks.append(int(p2))
                if appid not in names:
                    names[appid] = raw_name[1:-1]  # strip the surrounding quotes
    lib = pd.DataFrame({
        "user": pd.Categorical(users),
        "appid": np.asarray(apps, dtype="int32"),
        "playtime_forever": np.asarray(forever, dtype="int32"),
        "playtime_2weeks": np.asarray(two_weeks, dtype="int32"),
    })
    lib = lib.drop_duplicates(["user", "appid"])
    print(f"[libraries] {len(seen):,} users, {len(lib):,} library rows ({mismatched} users with a mismatched items_count)")
    return lib, id_map, names


def load_reviews(path: Path, id_map: dict[str, str], crawl_year: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """user_reviews -> (interactions, aspect_counts). Review text becomes aspect flags here and is discarded."""
    rows, aspect_rows = [], []
    n_total = n_bad_date = 0
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            d = ast.literal_eval(line)  # Python literal syntax, so literal_eval instead of json.loads
            key = hash_user(id_map.get(d["user_id"], d["user_id"]))
            for r in d["reviews"]:
                n_total += 1
                ts = parse_posted(r.get("posted", ""), crawl_year)
                if ts is None or not str(r.get("item_id", "")).isdigit():
                    n_bad_date += 1
                    continue
                appid = int(r["item_id"])
                voted_up = bool(r["recommend"])
                rows.append((key, appid, voted_up, ts))
                text = r.get("review", "")
                if voted_up and has_text(text):
                    aspect_rows.append((key, appid, 1, *aspect_flags(text)))
    inter = pd.DataFrame(rows, columns=["user", "appid", "voted_up", "timestamp_created"])
    inter["playtime_at_review"] = np.nan  # this dataset has no playtime-at-review
    inter["playtime_forever"] = np.nan  # filled below by joining the library table
    inter["language"] = "english"
    aspects = pd.DataFrame(aspect_rows, columns=["user", "appid", "n_text", *ASPECT_NAMES])
    aspects = aspects.drop_duplicates(["user", "appid"]).drop(columns="user")
    print(f"[reviews] {n_total:,} raw reviews, {n_bad_date} failed date/ID parsing")
    return inter, aspects


def parse_price(value) -> float:
    """Price string -> USD. 'Free to Play' and similar -> 0, unparseable -> NaN."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        if "free" in value.lower():
            return 0.0
        try:
            return float(value.replace("$", ""))
        except ValueError:
            return float("nan")
    return float("nan")


def load_games(path: Path, extra_names: dict[int, str]) -> pd.DataFrame:
    """steam_games -> metadata table. Games missing from the metadata but named in libraries get a name-only row."""
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            if not isinstance(d.get("id"), str) or not d["id"].isdigit():
                continue  # the source starts with blank all-NaN rows
            name = d.get("app_name") if isinstance(d.get("app_name"), str) else d.get("title")
            if not isinstance(name, str):
                continue
            clean = lambda v: [html.unescape(x) for x in v] if isinstance(v, list) else []  # noqa: E731
            price = parse_price(d.get("price"))
            release = d.get("release_date")
            rows.append({
                "appid": int(d["id"]),
                "name": html.unescape(name),
                "genres": clean(d.get("genres")),
                "tags": clean(d.get("tags")),
                "price": price,
                "currency": "USD",
                "is_free": bool(price == 0.0),
                "release_date": release if isinstance(release, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", release) else None,
                "header_image": None,  # if missing, the app builds the default Steam CDN path
            })
    games = pd.DataFrame(rows).drop_duplicates("appid")
    known = set(games.appid)
    extra = [
        {"appid": a, "name": n, "genres": [], "tags": [], "price": float("nan"), "currency": "USD",
         "is_free": False, "release_date": None, "header_image": None}
        for a, n in extra_names.items() if a not in known
    ]
    games = pd.concat([games, pd.DataFrame(extra)], ignore_index=True)
    print(f"[games] {len(known):,} with metadata + {len(extra):,} name-only")
    return games


def fill_from_store_csv(games: pd.DataFrame, path: Path) -> pd.DataFrame:
    """Fill empty genres from the Steam Store Games dataset (steam.csv).

    The UCSD metadata misses some big titles such as Dota 2 and Skyrim. Prices in this CSV are
    in GBP, so the currency is recorded separately.
    """
    store = pd.read_csv(path).drop_duplicates("appid").set_index("appid")
    empty = games.genres.map(len) == 0
    hit = empty & games.appid.isin(store.index)
    rows = store.loc[games.loc[hit, "appid"]]
    split = lambda col: [str(v).split(";") if isinstance(v, str) else [] for v in rows[col]]  # noqa: E731
    games.loc[hit, "genres"] = pd.Series(split("genres"), index=games.index[hit])
    games.loc[hit, "tags"] = pd.Series(split("steamspy_tags"), index=games.index[hit])
    games.loc[hit, "price"] = rows.price.to_numpy(dtype=float)
    games.loc[hit, "currency"] = "GBP"
    games.loc[hit, "is_free"] = rows.price.to_numpy(dtype=float) == 0.0
    games.loc[hit, "release_date"] = rows.release_date.to_numpy()
    print(f"[games] filled {int(hit.sum()):,} of {int(empty.sum()):,} empty genres from the store CSV")
    return games


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", type=Path, default=Path("data/raw/ucsd"))
    ap.add_argument("--out", type=Path, default=Path("data/processed"))
    ap.add_argument("--store-csv", type=Path, default=None,
                    help="(optional) steam.csv from Steam Store Games, used to fill empty genres. Default: <raw>/steam.csv")
    ap.add_argument("--crawl-year", type=int, default=2016,
                    help="year for reviews written without one, e.g. 'Posted June 24.' (crawl year)")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    lib, id_map, names = load_libraries(args.raw / "users_items.json.gz")
    inter, aspects = load_reviews(args.raw / "user_reviews.json.gz", id_map, args.crawl_year)

    # attach playtime to reviews: total playtime from the same user's library
    pt = lib[["user", "appid", "playtime_forever"]].astype({"user": str})
    inter = inter.drop(columns="playtime_forever").merge(pt, on=["user", "appid"], how="left")
    inter = merge_interactions(None, normalize_interactions(inter))
    aspects = merge_aspect_counts(None, aspects)
    games = load_games(args.raw / "steam_games.json.gz", names)
    store_csv = args.store_csv or args.raw / "steam.csv"
    if store_csv.exists():
        games = fill_from_store_csv(games, store_csv)

    inter.to_parquet(args.out / "interactions.parquet", index=False)
    aspects.to_parquet(args.out / "aspect_counts.parquet", index=False)
    games.to_parquet(args.out / "games.parquet", index=False)
    lib.astype({"user": str}).to_parquet(args.out / "libraries.parquet", index=False)

    with_pt = inter.playtime_forever.notna().mean()
    print(f"[done] interactions {len(inter):,} ({inter.user.nunique():,} authors, {inter.appid.nunique():,} games, "
                f"{inter.voted_up.mean():.1%} positive, {with_pt:.1%} with playtime)")
    span = pd.to_datetime(inter.timestamp_created, unit="s")
    print(f"[done] reviews from {span.min().date()} to {span.max().date()} -> {args.out}/")


if __name__ == "__main__":
    main()

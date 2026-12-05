"""Common schema for collected data, plus save/merge helpers.

Whether the data comes from the public dataset (UCSD) or the Steam review API, it is stored as the two tables below.
Everything downstream (training, app) does not need to know the source.

interactions.parquet  (one review per row, no text)
        user                str    salted hash of the steamid (the original ID is never stored)
    appid               int32
        voted_up            bool   recommended (True) / not recommended (False)
        playtime_at_review  float  playtime when the review was written (minutes). NaN if unknown
        playtime_forever    float  total playtime (minutes). NaN if unknown
        timestamp_created   int64  creation time (unix seconds)
    language            str

aspect_counts.parquet (one game per row, positive reviews only)
        appid, n_text, <aspect name>...   number of reviews mentioning each aspect
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np
import pandas as pd

from .textstats import ASPECT_NAMES

INTERACTION_COLUMNS = [
    "user", "appid", "voted_up", "playtime_at_review",
    "playtime_forever", "timestamp_created", "language",
]


def hash_user(steamid: str) -> str:
    """steamid -> anonymous key. Only this value is stored."""
    salt = os.environ.get("STEAM_HASH_SALT", "game-pick-scout")
    return hashlib.sha256(f"{salt}:{steamid}".encode()).hexdigest()[:16]


def normalize_interactions(df: pd.DataFrame) -> pd.DataFrame:
    """Match column order and dtypes to the schema."""
    out = pd.DataFrame({
        "user": df["user"].astype(str),
        "appid": df["appid"].astype("int32"),
        "voted_up": df["voted_up"].astype(bool),
        "playtime_at_review": pd.to_numeric(df.get("playtime_at_review"), errors="coerce").astype("float32"),
        "playtime_forever": pd.to_numeric(df.get("playtime_forever"), errors="coerce").astype("float32"),
        "timestamp_created": df["timestamp_created"].astype("int64"),
        "language": df.get("language", "unknown"),
    })
    return out[INTERACTION_COLUMNS]


def merge_interactions(old: pd.DataFrame | None, new: pd.DataFrame) -> pd.DataFrame:
    """Merge new reviews into an existing table. A user has one review per game, so when
    (user, appid) collides the more recently created/updated row wins."""
    df = new if old is None or old.empty else pd.concat([old, new], ignore_index=True)
    df = df.sort_values("timestamp_created").drop_duplicates(["user", "appid"], keep="last")
    return df.reset_index(drop=True)


def empty_aspect_counts() -> pd.DataFrame:
    return pd.DataFrame(columns=["appid", "n_text", *ASPECT_NAMES]).astype("int64")


def merge_aspect_counts(old: pd.DataFrame | None, new: pd.DataFrame) -> pd.DataFrame:
    """Aspect counts merge incrementally by simple addition."""
    df = new if old is None or old.empty else pd.concat([old, new], ignore_index=True)
    return df.groupby("appid", as_index=False)[["n_text", *ASPECT_NAMES]].sum()


def read_parquet_or_none(path: Path) -> pd.DataFrame | None:
    return pd.read_parquet(path) if Path(path).exists() else None


def playtime_hours(df: pd.DataFrame) -> np.ndarray:
    """Hours used for training: playtime at review if known, else total playtime, else 0."""
    minutes = df["playtime_at_review"].fillna(df["playtime_forever"]).fillna(0.0)
    return (minutes.to_numpy(dtype=np.float64) / 60.0).clip(min=0.0)

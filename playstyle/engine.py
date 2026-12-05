"""Recommendation engine: reads the training output (artifacts/) and produces picks, reasons and characters.

The app (app.py) only talks to Engine. Needs numpy and pandas only.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .model import WithPrior, load_model
from .persona import Persona, classify


@dataclass
class Recommendation:
    appid: int
    name: str
    score: float
    genres: list[str]
    price: float
    currency: str
    pos_ratio: float
    n_reviews: int
    summary: str
    recent_good: bool  # rated well in the last 30 days?
    recent_n: int  # reviews in the last 30 days
    recent_ratio: float  # positive share in the last 30 days
    header_image: str
    reason_name: str | None  # the user's game that drove this pick
    reason_minutes: float  # playtime of that game (minutes)

    @property
    def store_url(self) -> str:
        return f"https://store.steampowered.com/app/{self.appid}/"


@dataclass
class Result:
    items: list[Recommendation]
    n_inputs: int  # user games used as model input
    n_candidates: int  # candidates left after filters
    cold: bool  # no usable input, fell back to popularity


def header_url(appid: int) -> str:
    return f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg"


class Engine:
    def __init__(self, artifact_dir: Path = config.ARTIFACT_DIR):
        artifact_dir = Path(artifact_dir)
        self.meta = json.loads((artifact_dir / "meta.json").read_text(encoding="utf-8"))
        self.games = pd.read_parquet(artifact_dir / "games.parquet").set_index("appid", drop=False)

        catalog = self.games[self.games.item_idx >= 0].sort_values("item_idx")
        self.catalog_appids = catalog.appid.to_numpy()
        self.index_of = {int(a): i for i, a in enumerate(self.catalog_appids)}
        prior = catalog.n_pos.to_numpy(dtype=np.float64)
        self.prior = (prior / max(prior.max(), 1.0)).astype(np.float32)
        # several recommenders (play-based / review-based); the app chooses one
        self.models = {}
        for key, m in self.meta["models"].items():
            base = load_model(m["name"], artifact_dir / f"model_{key}.npz", m["params"])
            self.models[key] = WithPrior(base, self.prior, float(m.get("beta", 0.0)))
        self.default_model = self.meta.get("default_model", next(iter(self.models)))
        self.model = self.models[self.default_model]

        self.genre_map = {int(a): list(p) for a, p in zip(self.games.appid, self.games.personas) if len(p)}
        self.baseline = self.meta.get("persona_baseline")
        self._catalog = catalog
        self._persona_mask = {
            key: catalog.personas.map(lambda ps, k=key: k in ps).to_numpy() for key in config.PERSONAS
        }
        self.all_genres = sorted({g for gs in catalog.genres for g in gs})
        samples = artifact_dir / "sample_users.json"
        self.samples = json.loads(samples.read_text(encoding="utf-8")) if samples.exists() else []

    # ------------------------------------------------------------ character
    def persona(self, library: list[dict]) -> Persona | None:
        """library: [{appid, playtime_forever (min), playtime_2weeks (min)}]"""
        appids = [g["appid"] for g in library]
        forever = [g.get("playtime_forever", 0) for g in library]
        recent = [g.get("playtime_2weeks", 0) for g in library]
        return classify(appids, forever, recent, self.genre_map, self.baseline, self.meta.get("tier_hours"))

    # ------------------------------------------------------------ recommendations
    def recommend(self, library: list[dict], top_n: int = 10, lens: str | None = None,
                  genres: list[str] | None = None, exclude_owned: bool = True,
                  recent_good_only: bool = False, model: str | None = None) -> Result:
        """Recommend for a new user, scoring straight from the library without retraining (fold-in).

        lens              character key. If given, only games in that character's genres are candidates.
        genres            genre filter (passes if any genre matches)
        exclude_owned     hide owned games. If off, owned-but-unplayed games can be recommended.
        recent_good_only  only games rated well in the last 30 days
        model             "play" (play-based) | "review" (review-based). Default model if omitted
        """
        rec_model = self.models.get(model or self.default_model, self.model)
        played = [(self.index_of[g["appid"]], g["playtime_forever"]) for g in library
                  if g["appid"] in self.index_of and g.get("playtime_forever", 0) > 0]
        items = np.array([i for i, _ in played], dtype=np.int64)
        minutes = np.array([m for _, m in played], dtype=np.float64)
        cold = len(items) == 0
        scores = self.prior.astype(np.float64) if cold else rec_model.scores(items, minutes / 60.0).astype(np.float64)

        ok = self._catalog.recommendable.to_numpy().copy()  # games without store info are never candidates
        ok[items] = False  # games already played are always excluded
        if exclude_owned:
            owned = [self.index_of[g["appid"]] for g in library if g["appid"] in self.index_of]
            ok[owned] = False
        if lens:
            ok &= self._persona_mask[lens]
        if genres:
            wanted = set(genres)
            ok &= self._catalog.genres.map(lambda gs: bool(wanted.intersection(gs))).to_numpy()
        if recent_good_only:
            ok &= self._catalog.recent_good.to_numpy()

        candidates = np.flatnonzero(ok)
        order = candidates[np.argsort(-scores[candidates], kind="stable")][:top_n]
        recs = []
        for idx in order:
            row = self._catalog.iloc[idx]
            reason_name, reason_minutes = None, 0.0
            if not cold:
                why = rec_model.explain(items, minutes / 60.0, int(idx), topk=1)
                if why:
                    src = why[0][0]
                    reason_name = self._catalog.iloc[src]["name"]
                    reason_minutes = float(minutes[np.flatnonzero(items == src)[0]])
            recs.append(Recommendation(
                appid=int(row.appid), name=row["name"], score=float(scores[idx]), genres=list(row.genres),
                price=float(row.price), currency=row.currency, pos_ratio=float(row.pos_ratio),
                n_reviews=int(row.n_pos + row.n_neg), summary=row.summary or "",
                recent_good=bool(row.recent_good), recent_n=int(row.recent_n), recent_ratio=float(row.recent_ratio),
                header_image=row.header_image or header_url(int(row.appid)),
                reason_name=reason_name, reason_minutes=reason_minutes,
            ))
        return Result(recs, len(items), len(candidates), cold)

    # ------------------------------------------------------------ manual picks
    def manual_library(self, liked: list[int], heavy: list[int] | None = None) -> list[dict]:
        """Turn hand-picked games into library rows. With no playtime, default hours are used."""
        heavy_set = set(heavy or [])
        return [{
            "appid": int(a),
            "playtime_forever": int((config.MANUAL_HOURS_HEAVY if a in heavy_set else config.MANUAL_HOURS) * 60),
            "playtime_2weeks": 0,
        } for a in liked]

    def profile_options(self) -> pd.DataFrame:
        """Games for building a profile: candidates + any game with at least one review (genre known), most-reviewed first."""
        g = self.games
        keep = (g.item_idx >= 0) | (((g.n_pos + g.n_neg) > 0) & (g.personas.map(len) > 0))
        return g[keep].sort_values(["n_pos", "name"], ascending=[False, True])[["appid", "name"]]

    def game_options(self) -> pd.DataFrame:
        """Manual pick list: catalog games, most-reviewed first."""
        return self._catalog.sort_values("n_pos", ascending=False)[["appid", "name"]]

    @property
    def n_recommendable(self) -> int:
        return int(self._catalog.recommendable.sum())

    def name_of(self, appid: int) -> str | None:
        return self.games.at[appid, "name"] if appid in self.games.index else None

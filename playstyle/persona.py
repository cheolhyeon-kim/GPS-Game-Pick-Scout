"""Play-style character assignment.

1) Compress each game's playtime with log(1 + hours) and split it evenly across the characters of its genres.
      (So that one game played for 3,000 hours does not drown out everything else.)
2) Turn the per-character sums into shares.
3) Divide each share by the average user's share (= how many times more than average).
      About half of all Steam games are Action, so without step 3, 89% of users would be
      Chargers (67,971 users in the public data). We look for the genre a user plays unusually often.
4) Genres below 10% of a user's play are not eligible, so a short try of one racing game
      does not make someone a Racer.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import config

KEYS: list[str] = list(config.PERSONAS)
MIN_SHARE = 0.10  # lower bound from step 4


@dataclass
class Persona:
    key: str  # main character
    secondary: str | None = None  # second character when hybrid
    recent: str | None = None  # "lately in ___ mode" (when the last 2 weeks differ)
    shares: dict[str, float] = field(default_factory=dict)  # my share per character
    lifts: dict[str, float] = field(default_factory=dict)  # times the average share
    n_games: int = 0  # games used for the decision
    tier: int = 0  # class: 0 base, 1 first, 2 second
    tier_hours: float = 0.0  # hours played in the main character's genres
    next_hours: float | None = None  # hours needed for the next class; None at 2nd class

    @property
    def tier_name(self) -> str:
        return config.TIER_NAMES[self.key][self.tier]

    @property
    def tier_label(self) -> str:
        return config.TIER_LABELS[self.tier]

    @property
    def name(self) -> str:
        return config.PERSONAS[self.key]["name"]

    @property
    def title(self) -> str:
        if self.secondary:
            return f"{self.name} × {config.PERSONAS[self.secondary]['name']}"
        return self.name


def persona_keys_for(genres) -> list[str]:
    """List of genres -> matching character keys (deduplicated)."""
    return sorted({config.GENRE_TO_PERSONA[g] for g in genres if g in config.GENRE_TO_PERSONA})


def genre_shares(appids, minutes, genre_map: dict[int, list[str]]) -> tuple[np.ndarray, int]:
    """Share per character (sums to 1) and the number of games used. (zero vector, 0) if none can be used."""
    score = np.zeros(len(KEYS))
    used = 0
    for appid, m in zip(appids, minutes):
        keys = genre_map.get(int(appid))
        if not keys or m <= 0:
            continue
        w = np.log1p(m / 60.0) / len(keys)  # a game with several genres is split evenly
        for k in keys:
            score[KEYS.index(k)] += w
        used += 1
    total = score.sum()
    return (score / total if total > 0 else score), used


def genre_hours(appids, minutes, genre_map: dict[int, list[str]]) -> np.ndarray:
    """Actual hours per character. Games with several genres split their hours evenly."""
    hours = np.zeros(len(KEYS))
    for appid, m in zip(appids, minutes):
        keys = genre_map.get(int(appid))
        if keys and m > 0:
            for k in keys:
                hours[KEYS.index(k)] += m / 60.0 / len(keys)
    return hours


def tier_of(hours: float, thresholds) -> tuple[int, float | None]:
    """Hours -> (class, hours needed for the next class)."""
    first, second = thresholds
    if hours >= second:
        return 2, None
    if hours >= first:
        return 1, float(second)
    return 0, float(first)


def _rank(shares: np.ndarray, baseline: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Lift over the average, and the ranking order after the eligibility rule."""
    lifts = shares / np.maximum(baseline, 1e-6)
    eligible = np.where(shares >= MIN_SHARE, lifts, -1.0)
    return lifts, np.argsort(-eligible, kind="stable")


def classify(appids, minutes_forever, minutes_2weeks, genre_map: dict[int, list[str]],
             baseline: dict[str, float] | None = None,
             tier_hours: dict[str, list[float]] | None = None) -> Persona | None:
    """Decide the character and class from a library with playtime. None if no game can be used."""
    base = np.array([(baseline or {}).get(k, 1.0 / len(KEYS)) for k in KEYS])
    shares, used = genre_shares(appids, minutes_forever, genre_map)
    if used < config.PERSONA_MIN_GAMES:
        return None
    lifts, order = _rank(shares, base)
    top, second = order[0], order[1]

    result = Persona(
        key=KEYS[top],
        shares=dict(zip(KEYS, shares.round(4).tolist())),
        lifts=dict(zip(KEYS, lifts.round(3).tolist())),
        n_games=used,
    )
    # class: based on actual hours in the main character's genres
    hours = genre_hours(appids, minutes_forever, genre_map)[top]
    thresholds = (tier_hours or config.DEFAULT_TIER_HOURS)[KEYS[top]]
    result.tier, result.next_hours = tier_of(hours, thresholds)
    result.tier_hours = round(float(hours), 1)
    # hybrid: the runner-up is eligible too and its lift is close to the top one
    if shares[second] >= MIN_SHARE and lifts[second] >= config.MIXED_RATIO * lifts[top]:
        result.secondary = KEYS[second]

    # lately mode: score the last 2 weeks separately and flag it if it differs
    if minutes_2weeks is not None:
        recent_hours = float(np.sum(np.asarray(minutes_2weeks, dtype=float))) / 60.0
        if recent_hours >= config.RECENT_MODE_MIN_HOURS:
            r_shares, r_used = genre_shares(appids, minutes_2weeks, genre_map)
            if r_used:
                _, r_order = _rank(r_shares, base)
                recent_key = KEYS[r_order[0]]
                if recent_key not in (result.key, result.secondary):
                    result.recent = recent_key
    return result


def population_baseline(user_codes: np.ndarray, appids: np.ndarray, minutes: np.ndarray,
                        genre_map: dict[int, list[str]]) -> dict[str, float]:
    """Average user's share per character, computed over many users."""
    import scipy.sparse as sp

    if len(user_codes) == 0:
        return {k: 1.0 / len(KEYS) for k in KEYS}
    uniq, inv = np.unique(appids, return_inverse=True)
    M = np.zeros((len(uniq), len(KEYS)))  # game x character weights
    for j, appid in enumerate(uniq):
        keys = genre_map.get(int(appid))
        if keys:
            M[j, [KEYS.index(k) for k in keys]] = 1.0 / len(keys)
    w = np.log1p(np.asarray(minutes, dtype=float) / 60.0)
    W = sp.csr_matrix((w, (user_codes, inv)), shape=(int(user_codes.max()) + 1, len(uniq)))
    S = W @ M  # user x character scores
    S = S[S.sum(axis=1) > 0]
    if len(S) == 0:
        return {k: 1.0 / len(KEYS) for k in KEYS}
    shares = S / S.sum(axis=1, keepdims=True)
    return dict(zip(KEYS, shares.mean(axis=0).round(5).tolist()))


def tier_thresholds(user_codes: np.ndarray, appids: np.ndarray, minutes: np.ndarray,
                    genre_map: dict[int, list[str]], baseline: dict[str, float]) -> dict[str, list[float]]:
    """Class thresholds: quantiles (top 50% / 15%) of genre hours among users with the same character."""
    import scipy.sparse as sp

    uniq, inv = np.unique(appids, return_inverse=True)
    M = np.zeros((len(uniq), len(KEYS)))
    for j, appid in enumerate(uniq):
        keys = genre_map.get(int(appid))
        if keys:
            M[j, [KEYS.index(k) for k in keys]] = 1.0 / len(keys)
    n_users = int(user_codes.max()) + 1
    minutes = np.asarray(minutes, dtype=float)
    S = np.asarray(sp.csr_matrix((np.log1p(minutes / 60.0), (user_codes, inv)), shape=(n_users, len(uniq))) @ M)
    H = np.asarray(sp.csr_matrix((minutes / 60.0, (user_codes, inv)), shape=(n_users, len(uniq))) @ M)
    ok = S.sum(axis=1) > 0
    S, H = S[ok], H[ok]
    shares = S / S.sum(axis=1, keepdims=True)
    base = np.array([baseline.get(k, 1.0 / len(KEYS)) for k in KEYS])
    top = np.where(shares >= MIN_SHARE, shares / np.maximum(base, 1e-6), -1.0).argmax(axis=1)
    out = {}
    for i, k in enumerate(KEYS):
        h = H[top == i, i]
        if len(h) < 50:  # too few users: fall back to defaults
            out[k] = list(config.DEFAULT_TIER_HOURS[k])
            continue
        out[k] = [_nice(np.quantile(h, q)) for q in config.TIER_QUANTILES]
    return out


def _nice(x: float) -> float:
    """Round thresholds to friendly numbers (27 -> 27, 332 -> 330, 1305 -> 1300)."""
    step = 1 if x < 100 else (10 if x < 1000 else 50)
    return float(max(step, round(x / step) * step))

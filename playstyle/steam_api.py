"""Steam API calls.

- Reviews:       api.steampowered.com/IUserReviewsService/GetAppReviews/v1  (no key)
                                Note: the old store.steampowered.com/appreviews/{appid}?json=1 was retired on 2026-10-22;
                                  calling it now redirects to the store front page (HTML).
- Game details:  store.steampowered.com/api/appdetails?appids={appid}       (no key)
- Owned games:   api.steampowered.com/IPlayerService/GetOwnedGames/v1       (key required)
- Vanity URLs:   api.steampowered.com/ISteamUser/ResolveVanityURL/v1        (key required)

Get an API key at https://steamcommunity.com/dev/apikey and put it in the STEAM_API_KEY environment variable
(.streamlit/secrets.toml for Streamlit).
"""
from __future__ import annotations

import json
import re
import time
from typing import Iterator

import requests

STORE = "https://store.steampowered.com"
API = "https://api.steampowered.com"
TIMEOUT = 15
HEADERS = {"User-Agent": "game-pick-scout (course project)"}


class SteamAPIError(RuntimeError):
    """The call itself failed: network error, bad key and so on."""


class PrivateProfile(SteamAPIError):
    """The profile's game details are private, so the library cannot be read."""


def _redact(text: str) -> str:
    """Hide the API key inside error messages (request URLs may carry key=...)."""
    return re.sub(r"(key=)[^&\s'\"]+", r"\1***", text)


def _get(url: str, params: dict, retries: int = 3) -> dict:
    """GET + JSON. Retries briefly on 429/5xx."""
    last = None
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            if r.status_code in (401, 403):
                raise SteamAPIError("The API key is invalid or not authorised.")
            if r.status_code == 429 or r.status_code >= 500:
                last = SteamAPIError(f"HTTP {r.status_code}")
                time.sleep(2 ** attempt * 2)
                continue
            r.raise_for_status()
            if "json" not in r.headers.get("content-type", ""):
                # Retired endpoints and block pages come back as 200 + HTML. Retrying will not help.
                raise SteamAPIError(f"Non-JSON response ({r.headers.get('content-type')}) — final URL {_redact(r.url)}")
            return r.json() or {}
        except SteamAPIError:
            raise
        except (requests.RequestException, ValueError) as e:
            last = SteamAPIError(_redact(str(e)))
            time.sleep(2 ** attempt)
    raise last or SteamAPIError("Request failed")


# ------------------------------------------------------------------ users
def resolve_steamid(text: str, key: str) -> str:
    """Turn user input (17-digit ID, profile URL, custom URL name) into a steamid64."""
    text = text.strip().rstrip("/")
    m = re.search(r"(7656119\d{10})", text)
    if m:
        return m.group(1)
    m = re.search(r"steamcommunity\.com/id/([^/?#]+)", text)
    vanity = m.group(1) if m else text
    if not re.fullmatch(r"[A-Za-z0-9_\-]{2,64}", vanity):
        raise SteamAPIError("Please enter a Steam ID (17 digits) or a profile URL.")
    data = _get(f"{API}/ISteamUser/ResolveVanityURL/v1/", {"key": key, "vanityurl": vanity}).get("response", {})
    if data.get("success") != 1:
        raise SteamAPIError(
            f"No profile has the custom URL '{vanity}'. Login names and display names don't work here — "
            "paste your profile URL (Steam → your profile → right-click → Copy Page URL) or your 17-digit Steam ID.")
    return data["steamid"]


def get_owned_games(steamid: str, key: str) -> list[dict]:
    """Owned games: [{appid, name, playtime_forever (min), playtime_2weeks (min)}]."""
    params = {"key": key, "steamid": steamid, "include_appinfo": 1,
              "include_played_free_games": 1, "format": "json"}
    resp = _get(f"{API}/IPlayerService/GetOwnedGames/v1/", params).get("response", {})
    if not resp:  # private profiles return an empty response object
        raise PrivateProfile("The profile's 'Game details' are private, so the library can't be read.")
    if "games" not in resp:  # visible profile without games: {"game_count": 0}
        return []
    return [
        {"appid": int(g["appid"]), "name": g.get("name", ""),
         "playtime_forever": int(g.get("playtime_forever", 0)),
         "playtime_2weeks": int(g.get("playtime_2weeks", 0))}
        for g in resp["games"]
    ]


# ------------------------------------------------------------------ reviews
def parse_review(appid: int, r: dict) -> dict:
    """One review from GetAppReviews -> flat dict (field names as in the API)."""
    author = r.get("author", {})
    return {
        "recommendationid": str(r.get("recommendationid", "")),
        "appid": int(appid),
        "steamid": str(author.get("steamid", "")),
        "voted_up": bool(r.get("voted_up", False)),
        "playtime_at_review": author.get("playtime_at_review"),
        "playtime_forever": author.get("playtime_forever"),
        "last_played": author.get("last_played"),
        "timestamp_created": int(r.get("timestamp_created", 0)),
        "language": r.get("language", "unknown"),
        "review": r.get("review", ""),
    }


REVIEW_FILTER = {"helpful": 0, "recent": 1, "updated": 2, "funny": 3}


def iter_reviews(appid: int, since: int = 0, max_pages: int = 10, language: str = "all",
                 pause: float = 1.0) -> Iterator[dict]:
    """Yield reviews newest first. Stops at the first review older than `since` (unix s) = incremental collection.

    IUserReviewsService/GetAppReviews takes all parameters as JSON in a single input_json.
    """
    cursor = "*"
    for _ in range(max_pages):
        body = {
            "appid": int(appid), "filter": REVIEW_FILTER["recent"], "languages": [language],
            "review_type": 0, "purchase_type": 1, "num_per_page": 100, "cursor": cursor,
            "filter_offtopic_activity": False,
        }
        data = _get(f"{API}/IUserReviewsService/GetAppReviews/v1/", {"input_json": json.dumps(body)})
        data = data.get("response", data)  # Steam WebAPI usually wraps results in {"response": {...}}
        reviews = data.get("reviews") or []
        if not reviews:
            return
        for r in reviews:
            row = parse_review(appid, r)
            if row["timestamp_created"] <= since:
                return
            yield row
        next_cursor = data.get("cursor")
        if not next_cursor or next_cursor == cursor:
            return
        cursor = next_cursor
        time.sleep(pause)


# ------------------------------------------------------------------ game details
def get_appdetails(appid: int, cc: str = "kr", lang: str = "english") -> dict | None:
    """Metadata for one game. None if it is not a game or has been removed from the store.

    Genre names must be English because the character mapping (config.PERSONAS) uses them, so lang=english.
    Prices come in the currency of `cc` (country)."""
    data = _get(f"{STORE}/api/appdetails", {"appids": appid, "cc": cc, "l": lang}).get(str(appid), {})
    if not data.get("success"):
        return None
    d = data["data"]
    if d.get("type") != "game":
        return None
    price = d.get("price_overview") or {}
    return {
        "appid": int(appid),
        "name": d.get("name", ""),
        "genres": [g["description"] for g in d.get("genres", [])],
        "tags": [c["description"] for c in d.get("categories", [])][:8],
        "price": 0.0 if d.get("is_free") else (price.get("final", 0) / 100 if price else float("nan")),
        "currency": price.get("currency", "KRW" if cc == "kr" else "USD"),
        "is_free": bool(d.get("is_free", False)),
        "release_date": (d.get("release_date") or {}).get("date"),
        "header_image": d.get("header_image"),
    }

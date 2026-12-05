"""Steam API code: parsing and incremental logic against documented response shapes, without the network."""
import pytest

from playstyle import steam_api
from playstyle.steam_api import PrivateProfile, SteamAPIError


def fake_review(ts, steamid="76561198000000001", up=True, text="great co-op game with friends"):
    return {"recommendationid": str(ts), "author": {"steamid": steamid, "playtime_forever": 600, "playtime_at_review": 300},
            "language": "english", "review": text, "timestamp_created": ts, "voted_up": up}


def test_resolve_steamid_without_network():
    assert steam_api.resolve_steamid("76561198000000001", "k") == "76561198000000001"
    assert steam_api.resolve_steamid("https://steamcommunity.com/profiles/76561198000000001/", "k") == "76561198000000001"
    with pytest.raises(SteamAPIError):
        steam_api.resolve_steamid("this is not an id!", "k")


def test_resolve_vanity_name(monkeypatch):
    calls = []
    monkeypatch.setattr(steam_api, "_get", lambda url, params: calls.append(params) or {"response": {"success": 1, "steamid": "76561198000000002"}})
    assert steam_api.resolve_steamid("https://steamcommunity.com/id/some_name", "k") == "76561198000000002"
    assert calls[0]["vanityurl"] == "some_name"


def test_owned_games_and_private_profile(monkeypatch):
    games = {"response": {"game_count": 2, "games": [
        {"appid": 620, "name": "Portal 2", "playtime_forever": 1200, "playtime_2weeks": 30},
        {"appid": 570, "name": "Dota 2", "playtime_forever": 0}]}}
    monkeypatch.setattr(steam_api, "_get", lambda url, params: games)
    out = steam_api.get_owned_games("76561198000000001", "k")
    assert out[0] == {"appid": 620, "name": "Portal 2", "playtime_forever": 1200, "playtime_2weeks": 30}
    assert out[1]["playtime_2weeks"] == 0  # the field is missing when there is no recent playtime
    monkeypatch.setattr(steam_api, "_get", lambda url, params: {"response": {}})
    with pytest.raises(PrivateProfile):
        steam_api.get_owned_games("76561198000000001", "k")


def test_iter_reviews_stops_at_last_seen(monkeypatch):
    """Incremental collection: stop requesting once a review older than the last seen time (since) appears.
    The new API (GetAppReviews) takes parameters in input_json and wraps the response in {"response": {...}}."""
    import json as _json
    pages = {"*": {"response": {"cursor": "c2", "reviews": [fake_review(500), fake_review(400)]}},
             "c2": {"response": {"cursor": "c3", "reviews": [fake_review(300), fake_review(200)]}},
             "c3": {"response": {"cursor": "c4", "reviews": [fake_review(100)]}}}
    asked = []

    def fake_get(url, params):
        assert "IUserReviewsService/GetAppReviews" in url
        body = _json.loads(params["input_json"])
        assert body["appid"] == 620 and body["filter"] == 1 and body["languages"] == ["all"]
        asked.append(body["cursor"])
        return pages[body["cursor"]]

    monkeypatch.setattr(steam_api, "_get", fake_get)
    rows = list(steam_api.iter_reviews(620, since=250, max_pages=10, pause=0))
    assert [r["timestamp_created"] for r in rows] == [500, 400, 300]
    assert asked == ["*", "c2"]
    assert rows[0]["playtime_at_review"] == 300 and rows[0]["steamid"] == "76561198000000001"


def test_html_response_is_reported_not_parsed(monkeypatch):
    """A 200 + HTML response (like a retired endpoint) raises an explanatory error without retrying."""
    class Resp:
        status_code, url = 200, "https://store.steampowered.com/"
        headers = {"content-type": "text/html; charset=UTF-8"}
        def raise_for_status(self): pass
        def json(self): raise ValueError("Expecting value")
    calls = []
    monkeypatch.setattr(steam_api.requests, "get", lambda *a, **k: calls.append(1) or Resp())
    with pytest.raises(SteamAPIError, match="Non-JSON response"):
        steam_api._get("https://example.com", {})
    assert len(calls) == 1


def test_collected_tables_keep_no_text_and_no_steamid(monkeypatch):
    """Collected tables keep neither review text nor original steamids."""
    from collect_reviews import reviews_to_tables

    rows = [steam_api.parse_review(620, fake_review(500)), steam_api.parse_review(620, fake_review(400, up=False, text="bad"))]
    inter, aspects = reviews_to_tables(rows)
    assert "review" not in inter.columns and "steamid" not in inter.columns
    assert not inter.user.str.contains("7656119").any()
    assert list(inter.voted_up) == [True, False]
    assert len(aspects) == 1 and aspects["Co-op & multiplayer"].iloc[0] == 1 and aspects.n_text.iloc[0] == 1
    assert aspects.select_dtypes("object").empty


def test_api_key_is_redacted_from_errors():
    msg = steam_api._redact("HTTPSConnectionPool: /IPlayerService/GetOwnedGames/v1/?key=ABCDEF123456&steamid=7656")
    assert "ABCDEF123456" not in msg and "key=***" in msg and "steamid=7656" in msg


def test_owned_games_private_vs_empty(monkeypatch):
    """Empty response object = private profile; {"game_count": 0} = public profile without games."""
    from playstyle.steam_api import PrivateProfile
    monkeypatch.setattr(steam_api, "_get", lambda url, params: {"response": {}})
    with pytest.raises(PrivateProfile):
        steam_api.get_owned_games("76561198000000001", "k")
    monkeypatch.setattr(steam_api, "_get", lambda url, params: {"response": {"game_count": 0}})
    assert steam_api.get_owned_games("76561198000000001", "k") == []

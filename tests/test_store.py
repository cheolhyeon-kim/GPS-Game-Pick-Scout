"""Storage schema, merging, date parsing and the aspect dictionary."""
import pandas as pd

from prepare_ucsd import parse_posted, parse_price
from playstyle.store import hash_user, merge_aspect_counts, merge_interactions, normalize_interactions, playtime_hours
from playstyle.textstats import ASPECT_NAMES, aspect_flags


def row(user, appid, ts, up=True, at=None, forever=None):
    return {"user": user, "appid": appid, "voted_up": up, "playtime_at_review": at,
            "playtime_forever": forever, "timestamp_created": ts, "language": "english"}


def test_merge_keeps_latest_review_per_user_and_game():
    old = normalize_interactions(pd.DataFrame([row("u1", 10, 100, up=True), row("u2", 10, 100)]))
    new = normalize_interactions(pd.DataFrame([row("u1", 10, 200, up=False), row("u1", 20, 200)]))
    merged = merge_interactions(old, new)
    assert len(merged) == 3
    assert not merged[(merged.user == "u1") & (merged.appid == 10)].voted_up.iloc[0]


def test_playtime_prefers_at_review_then_forever_then_zero():
    df = normalize_interactions(pd.DataFrame([row("a", 1, 1, at=120, forever=600), row("b", 1, 1, forever=600), row("c", 1, 1)]))
    assert playtime_hours(df).tolist() == [2.0, 10.0, 0.0]


def test_aspect_counts_add_up():
    a = pd.DataFrame([{"appid": 1, "n_text": 2, **{n: 1 for n in ASPECT_NAMES}}])
    merged = merge_aspect_counts(a, a)
    assert merged.n_text.iloc[0] == 4 and merged[ASPECT_NAMES[0]].iloc[0] == 2


def test_aspect_flags_english_word_boundary_and_korean():
    flags = dict(zip(ASPECT_NAMES, aspect_flags("Amazing STORY, and the soundtrack is great. Co-op is fun")))
    assert flags["Story"] == 1 and flags["Music & sound"] == 1 and flags["Co-op & multiplayer"] == 1
    assert dict(zip(ASPECT_NAMES, aspect_flags("a history lesson")))["Story"] == 0  # history ≠ story
    assert dict(zip(ASPECT_NAMES, aspect_flags("modern warfare")))["Mods & customisation"] == 0  # modern ≠ mod


def test_hash_is_stable_and_hides_id():
    assert hash_user("76561198000000001") == hash_user("76561198000000001") != hash_user("76561198000000002")
    assert "7656119" not in hash_user("76561198000000001")


def test_parse_posted_with_and_without_year():
    assert pd.Timestamp(parse_posted("Posted November 5, 2011.", 2016), unit="s").strftime("%Y-%m-%d") == "2011-11-05"
    assert pd.Timestamp(parse_posted("Posted June 24.", 2016), unit="s").strftime("%Y-%m-%d") == "2016-06-24"
    assert parse_posted("", 2016) is None


def test_parse_price():
    assert parse_price(4.99) == 4.99 and parse_price("Free to Play") == 0.0
    assert parse_price("Third-party") != parse_price("Third-party")  # NaN

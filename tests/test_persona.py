"""Character assignment rules."""
from playstyle.persona import KEYS, classify, genre_shares

GENRE_MAP = {1: ["charger"], 2: ["charger"], 3: ["racer"], 4: ["strategist"], 5: ["charger", "explorer"]}
BASE = {"charger": 0.5, "explorer": 0.1, "adventurer": 0.1, "strategist": 0.1, "builder": 0.1,
        "chiller": 0.04, "racer": 0.02, "guildmaster": 0.04}
H = 60  # minutes


def test_shares_sum_to_one_and_split_multi_genre():
    shares, used = genre_shares([5], [10 * H], GENRE_MAP)
    assert used == 1 and shares.sum() == 1.0
    assert shares[KEYS.index("charger")] == shares[KEYS.index("explorer")] == 0.5


def test_log_compresses_playtime():
    """One 3,000-hour game does not drown out the rest: shares are far flatter than hour shares."""
    shares, _ = genre_shares([1, 4], [3000 * H, 30 * H], GENRE_MAP)
    assert 0.25 < shares[KEYS.index("strategist")] < 0.5


def test_distinctive_genre_beats_common_one():
    """Even with more Action, the unusually frequent Strategy becomes the character."""
    p = classify([1, 4], [100 * H, 60 * H], [0, 0], GENRE_MAP, BASE)
    assert p.shares["charger"] > p.shares["strategist"]
    assert p.key == "strategist"


def test_tiny_share_is_not_a_persona():
    """A short try of a racing game does not make you a Racer (under 10% of play is not eligible)."""
    p = classify([1, 2, 3], [500 * H, 500 * H, 1 * H], [0, 0, 0], GENRE_MAP, BASE)
    assert p.shares["racer"] < 0.10 and p.lifts["racer"] > p.lifts["charger"]
    assert p.key == "charger"


def test_mixed_and_recent_mode():
    base = {k: 1 / 8 for k in KEYS}
    p = classify([1, 4], [50 * H, 50 * H], [0, 0], GENRE_MAP, base)
    assert {p.key, p.secondary} == {"charger", "strategist"}
    assert "×" in p.title and p.recent is None
    # usually Action, Racing only in the last 2 weeks -> same main character, "lately in Racer mode"
    p2 = classify([1, 3], [100 * H, 12 * H], [0, 10 * H], GENRE_MAP, base)
    assert p2.key == "charger" and p2.secondary is None and p2.recent == "racer"


def test_recent_mode_needs_enough_play():
    base = {k: 1 / 8 for k in KEYS}
    p = classify([1, 3], [100 * H, 5 * H], [0, 30], GENRE_MAP, base)  # only 30 minutes recently
    assert p.recent is None


def test_no_known_games_gives_none():
    assert classify([999], [100 * H], [0], GENRE_MAP, BASE) is None
    assert classify([], [], [], GENRE_MAP, BASE) is None


def test_tier_by_genre_hours():
    from playstyle.persona import tier_of
    assert tier_of(10, (50, 300)) == (0, 50.0)
    assert tier_of(50, (50, 300)) == (1, 300.0)
    assert tier_of(1000, (50, 300)) == (2, None)
    tiers = {k: [50, 300] for k in KEYS}
    p = classify([4], [120 * H], [0], GENRE_MAP, BASE, tiers)
    assert p.key == "strategist" and p.tier == 1 and p.tier_hours == 120 and p.next_hours == 300
    assert p.tier_name == "Strategist" and p.tier_label == "1st class"
    assert classify([4], [400 * H], [0], GENRE_MAP, BASE, tiers).tier_name == "Grand Tactician"


def test_every_tier_draws():
    from playstyle.avatars import avatar_svg
    from playstyle.config import TIER_NAMES
    for k in KEYS:
        assert len(TIER_NAMES[k]) == 3
        for t in range(3):
            svg = avatar_svg(k, t)
            assert svg.startswith("<svg") and svg.endswith("</svg>")


def test_character_images_exist_for_every_tier():
    from playstyle.avatars import ASSET_DIR, avatar_data_uri, avatar_html, has_motion
    for k in KEYS:
        for t in range(3):
            assert (ASSET_DIR / f"{k}_{t}.png").exists()
            assert avatar_data_uri(k, t).startswith("data:image/png;base64,")
            assert has_motion(k, t)
            html = avatar_html(k, t, 120)
            assert f"{k}_{t}.webp" in html and f"{k}_{t}_hover.webp" in html


def test_static_serving_enabled():
    from pathlib import Path
    cfg = (Path(__file__).resolve().parents[1] / ".streamlit" / "config.toml").read_text()
    assert "enableStaticServing = true" in cfg

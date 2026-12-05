"""Engine: real recommendations, filters and reasons from the trained artifacts follow the rules."""
import pytest

from playstyle import config
from playstyle.engine import Engine

pytestmark = pytest.mark.skipif(not (config.ARTIFACT_DIR / "meta.json").exists(),
                                reason="no artifacts/ — run python scripts/train.py first")


@pytest.fixture(scope="module")
def engine():
    return Engine()


@pytest.fixture(scope="module")
def library(engine):
    return engine.samples[0]["games"]


def test_never_recommends_played_or_owned(engine, library):
    owned = {g["appid"] for g in library}
    recs = engine.recommend(library, top_n=20).items
    assert len(recs) == 20 and owned.isdisjoint(r.appid for r in recs)
    played = {g["appid"] for g in library if g["playtime_forever"] > 0}
    backlog_ok = engine.recommend(library, top_n=50, exclude_owned=False).items
    assert played.isdisjoint(r.appid for r in backlog_ok)


def test_scores_are_sorted_and_reasons_come_from_my_games(engine, library):
    result = engine.recommend(library, top_n=10)
    scores = [r.score for r in result.items]
    assert scores == sorted(scores, reverse=True)
    my_names = {engine.name_of(g["appid"]) for g in library if g["playtime_forever"] > 0}
    for r in result.items:
        assert r.reason_name in my_names and r.reason_minutes > 0


@pytest.mark.parametrize("lens", list(config.PERSONAS))
def test_lens_only_returns_that_personas_genres(engine, library, lens):
    wanted = set(config.PERSONAS[lens]["genres"])
    recs = engine.recommend(library, top_n=10, lens=lens).items
    assert recs, f"no recommendations through the {lens} lens"
    assert all(wanted.intersection(r.genres) for r in recs)


def test_genre_and_recent_filters(engine, library):
    recs = engine.recommend(library, top_n=10, genres=["Strategy"]).items
    assert recs and all("Strategy" in r.genres for r in recs)
    recent = engine.recommend(library, top_n=10, recent_good_only=True).items
    assert recent and all(r.recent_good and r.recent_n >= config.RECENT_MIN_REVIEWS
                          and r.recent_ratio >= config.RECENT_MIN_RATIO for r in recent)


def test_every_recommendation_has_store_metadata(engine):
    for sample in engine.samples:
        for r in engine.recommend(sample["games"], top_n=20).items:
            assert r.name and r.genres


def test_cold_start_falls_back_to_popular(engine):
    result = engine.recommend([{"appid": -1, "playtime_forever": 100, "playtime_2weeks": 0}], top_n=5)
    assert result.cold and len(result.items) == 5 and result.items[0].reason_name is None


def test_manual_pick_personalizes(engine):
    opts = engine.game_options()
    pick = lambda names: opts[opts.name.isin(names)].appid.tolist()  # noqa: E731
    a = engine.recommend(engine.manual_library(pick(["Sid Meier's Civilization® V", "Europa Universalis IV"])), top_n=10)
    b = engine.recommend(engine.manual_library(pick(["Left 4 Dead 2", "PAYDAY 2"])), top_n=10)
    assert a.n_inputs == 2 and b.n_inputs == 2
    assert [r.appid for r in a.items] != [r.appid for r in b.items]


def test_samples_cover_all_personas(engine):
    keys = {engine.persona(s["games"]).key for s in engine.samples}
    assert keys == set(config.PERSONAS)


def test_samples_cover_all_tiers(engine):
    tiers = {engine.persona(s["games"]).tier for s in engine.samples}
    assert tiers == {0, 1, 2}


def test_profile_builder_input_gets_tier(engine):
    """Custom profiles carry playtime too, so they get a class."""
    opts = engine.profile_options()
    assert 500 < len(opts) < 10000
    civ = opts[opts.name.str.contains("Civilization")].appid.tolist()[:2]
    lib = [{"appid": a, "playtime_forever": 900 * 60, "playtime_2weeks": 0} for a in civ]
    p = engine.persona(lib)
    assert p.key == "strategist" and p.tier == 2


@pytest.mark.parametrize("model", ["play", "review"])
def test_both_recommenders_work(engine, library, model):
    """Both play-based and review-based: owned games excluded, scores descending, reasons are my own games."""
    assert model in engine.models
    result = engine.recommend(library, top_n=10, model=model)
    owned = {g["appid"] for g in library}
    assert len(result.items) == 10 and owned.isdisjoint(r.appid for r in result.items)
    scores = [r.score for r in result.items]
    assert scores == sorted(scores, reverse=True)
    my_names = {engine.name_of(g["appid"]) for g in library if g["playtime_forever"] > 0}
    assert all(r.reason_name in my_names for r in result.items)


def test_recommenders_differ(engine, library):
    play = [r.appid for r in engine.recommend(library, top_n=10, model="play").items]
    review = [r.appid for r in engine.recommend(library, top_n=10, model="review").items]
    assert play != review


def test_demo_artifacts_mark_synthetic_and_add_new_games():
    """Extension demo model: flagged as simulated, and the new games are candidates."""
    from playstyle import config
    from playstyle.engine import Engine
    demo_dir = config.ROOT / "artifacts_demo"
    if not (demo_dir / "meta.json").exists():
        import pytest
        pytest.skip("no artifacts_demo")
    d = Engine(demo_dir)
    info = d.meta["demo_synthetic"]
    assert "simulated" in info["note"]
    new = {int(a) for a in info["new_games"]}
    assert new <= set(int(a) for a in d.catalog_appids)

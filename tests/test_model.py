"""Models: fold-in formula, reason decomposition and closed-form solutions."""
import numpy as np
import pytest
import scipy.sparse as sp

from playstyle.evaluate import topk
from playstyle.model import ALS, EASE, ItemKNN, Popularity, WithPrior, confidence, popularity_prior


@pytest.fixture(scope="module")
def toy():
    """200 users x 30 games. One group likes the first 15 games, the other the last 15."""
    rng = np.random.default_rng(0)
    users, items = [], []
    for u in range(200):
        pool = np.arange(15) if u % 2 == 0 else np.arange(15, 30)
        for i in rng.choice(pool, size=6, replace=False):
            users.append(u)
            items.append(i)
    hours = rng.gamma(2.0, 20.0, size=len(users))
    return np.array(users), np.array(items), hours, 200, 30


def test_als_foldin_matches_implicit(toy):
    """Our own fold-in gives the same vector as implicit's recalculate_user."""
    from implicit.als import AlternatingLeastSquares

    users, items, hours, n_users, n_items = toy
    alpha, reg = 5.0, 1.0
    ours = ALS(factors=8, reg=reg, alpha=alpha, seed=1).fit(*toy)
    ref = AlternatingLeastSquares(factors=8, regularization=reg, alpha=1.0, iterations=20, random_state=1, num_threads=1)
    C = sp.csr_matrix((confidence(hours, alpha).astype(np.float32), (users, items)), shape=(n_users, n_items))
    ref.fit(C, show_progress=False)

    new_items, new_hours = np.array([0, 3, 7]), np.array([10.0, 0.5, 120.0])
    row = sp.csr_matrix((confidence(new_hours, alpha).astype(np.float32), (np.zeros(3, int), new_items)), shape=(1, n_items))
    expected = ref.recalculate_user(0, row)
    assert np.allclose(ours.user_vector(new_items, new_hours), np.ravel(expected), atol=1e-4)


def test_als_explain_sums_to_score(toy):
    """Contributions (reasons) add up to the pick's score."""
    model = ALS(factors=8, reg=1.0, alpha=5.0).fit(*toy)
    items, hours = np.array([0, 3, 7, 9]), np.array([10.0, 0.5, 120.0, 3.0])
    target = 5
    A, Yu, c = model._system(items, hours)
    contrib = c * (Yu @ np.linalg.solve(A, model.Y[target].astype(np.float64)))
    assert contrib.sum() == pytest.approx(model.scores(items, hours)[target], abs=1e-4)
    top = model.explain(items, hours, target, topk=1)
    assert top and top[0][0] in items.tolist()


@pytest.mark.parametrize("cls", [ALS, EASE, ItemKNN])
def test_models_recommend_within_taste_group(toy, cls):
    """A user who played only the first games gets the first games recommended."""
    model = cls().fit(*toy) if cls is not ALS else ALS(factors=8, reg=1.0).fit(*toy)
    items, hours = np.array([0, 1, 2]), np.array([20.0, 20.0, 20.0])
    top = topk(model.scores(items, hours), items, 5)
    assert set(top.tolist()).isdisjoint(items.tolist())
    assert (top < 15).mean() >= 0.8


def test_ease_has_zero_diagonal(toy):
    model = EASE(lam=5.0).fit(*toy)
    assert np.allclose(np.diag(model.B), 0.0)


def test_prior_changes_only_ranking_weight(toy):
    users, items, hours, n_users, n_items = toy
    prior = popularity_prior(items, n_items)
    assert prior.max() == pytest.approx(1.0) and prior.min() >= 0
    base = Popularity().fit(*toy)
    mine, h = np.array([0]), np.array([1.0])
    assert np.allclose(WithPrior(base, prior, 0.0).scores(mine, h), base.scores(mine, h))
    assert np.allclose(WithPrior(base, prior, 2.0).scores(mine, h), base.scores(mine, h) + 2.0 * prior)

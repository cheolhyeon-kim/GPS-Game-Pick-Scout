"""Recommenders. They share three methods:

        fit(users, items, hours, n_users, n_items)   train (COO coordinates of positive interactions + hours)
        scores(items, hours) -> array of n_items      scores for one new user (no retraining = fold-in)
        explain(items, hours, target, topk)          reasons: which of my games pulled this pick in

Serving (the app) needs numpy only. `implicit` is needed only to train ALS.
"""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp


def confidence(hours: np.ndarray, alpha: float) -> np.ndarray:
    """ALS confidence: c = 1 + alpha * log(1 + hours)."""
    return 1.0 + alpha * np.log1p(np.asarray(hours, dtype=np.float64))


def input_weights(hours: np.ndarray, mode: str) -> np.ndarray:
    """Input-vector values for item-based models (EASE/KNN)."""
    hours = np.asarray(hours, dtype=np.float64)
    if mode == "binary":
        return np.ones_like(hours)
    if mode == "log":
        return np.log1p(hours)
    raise ValueError(f"unknown input mode: {mode}")


def _binary_matrix(users, items, n_users, n_items) -> sp.csr_matrix:
    X = sp.csr_matrix((np.ones(len(users), dtype=np.float32), (users, items)), shape=(n_users, n_items))
    X.data[:] = 1.0  # stop duplicate coordinates from summing to 2+
    return X


class Popularity:
    """Baseline: most positive reviews first. No personalisation."""

    name = "popularity"

    def fit(self, users, items, hours, n_users, n_items):
        self.counts = np.bincount(items, minlength=n_items).astype(np.float32)
        return self

    def scores(self, items, hours):
        return self.counts.copy()

    def explain(self, items, hours, target, topk=3):
        return []

    def state(self):
        return {"counts": self.counts}

    @classmethod
    def from_state(cls, state, params=None):
        obj = cls()
        obj.counts = state["counts"]
        return obj


class ItemKNN:
    """Item-based collaborative filtering: cosine similarity, keeping K neighbours per target game."""

    name = "itemknn"

    def __init__(self, k: int = 50, shrink: float = 0.0, input_mode: str = "binary"):
        self.k, self.shrink, self.input_mode = k, shrink, input_mode

    def fit(self, users, items, hours, n_users, n_items):
        X = _binary_matrix(users, items, n_users, n_items)
        G = (X.T @ X).toarray().astype(np.float64)  # users who liked both games of each pair
        norm = np.sqrt(np.diag(G))
        S = G / (np.outer(norm, norm) + self.shrink + 1e-9)
        np.fill_diagonal(S, 0.0)
        if self.k < n_items:  # keep only the top K neighbours per column (target game)
            cut = np.partition(S, -self.k, axis=0)[-self.k]
            S[S < cut] = 0.0
        self.S = S.astype(np.float32)
        return self

    def scores(self, items, hours):
        return input_weights(hours, self.input_mode).astype(np.float32) @ self.S[items]

    def explain(self, items, hours, target, topk=3):
        contrib = input_weights(hours, self.input_mode) * self.S[items, target]
        order = np.argsort(-contrib)[:topk]
        return [(int(items[j]), float(contrib[j])) for j in order if contrib[j] > 0]

    def state(self):
        return {"S": self.S}

    @classmethod
    def from_state(cls, state, params=None):
        obj = cls(**{k: v for k, v in (params or {}).items() if k in ("k", "shrink", "input_mode")})
        obj.S = state["S"]
        return obj


class EASE:
    """EASE^R (Steck, 2019): a linear model whose item-item weights B have a closed-form solution.

        B = argmin ||X - XB||² + λ||B||²,  diag(B) = 0
        P = (XᵀX + λI)⁻¹,  B_ij = -P_ij / P_jj

    A new user's scores are a single product x·B, so no separate fold-in is needed.
    B[j, i] says "how much liking j pushes i", which doubles as the explanation.
    """

    name = "ease"

    def __init__(self, lam: float = 20.0, input_mode: str = "binary"):
        self.lam, self.input_mode = lam, input_mode

    def fit(self, users, items, hours, n_users, n_items):
        X = _binary_matrix(users, items, n_users, n_items)
        G = (X.T @ X).toarray().astype(np.float64)
        G[np.diag_indices(n_items)] += self.lam
        P = np.linalg.inv(G)
        B = P / (-np.diag(P))  # divide column j by P_jj
        np.fill_diagonal(B, 0.0)
        self.B = B.astype(np.float32)
        return self

    def scores(self, items, hours):
        return input_weights(hours, self.input_mode).astype(np.float32) @ self.B[items]

    def explain(self, items, hours, target, topk=3):
        contrib = input_weights(hours, self.input_mode) * self.B[items, target]
        order = np.argsort(-contrib)[:topk]
        return [(int(items[j]), float(contrib[j])) for j in order if contrib[j] > 0]

    def state(self):
        return {"B": self.B}

    @classmethod
    def from_state(cls, state, params=None):
        obj = cls(**{k: v for k, v in (params or {}).items() if k in ("lam", "input_mode")})
        obj.B = state["B"]
        return obj


class ALS:
    """Implicit ALS (Hu et al., 2008). Positive interactions only, confidence = 1 + α·log(1 + hours).

    A new user is solved in closed form with the item vectors Y fixed (fold-in):
        x_u = (YᵀY + Yᵀ(C_u - I)Y + λI)⁻¹ Yᵀ C_u p_u
    """

    name = "als"

    def __init__(self, factors: int = 64, reg: float = 0.05, alpha: float = 10.0,
                 iterations: int = 20, seed: int = 42):
        self.factors, self.reg, self.alpha = factors, reg, alpha
        self.iterations, self.seed = iterations, seed

    def fit(self, users, items, hours, n_users, n_items):
        from implicit.als import AlternatingLeastSquares  # needed only for training

        conf = confidence(hours, self.alpha).astype(np.float32)
        C = sp.csr_matrix((conf, (users, items)), shape=(n_users, n_items))
        model = AlternatingLeastSquares(
            factors=self.factors, regularization=self.reg, alpha=1.0,  # matrix values are the confidence
            iterations=self.iterations, random_state=self.seed, num_threads=1,
        )
        model.fit(C, show_progress=False)
        self._set_factors(np.asarray(model.item_factors, dtype=np.float32))
        return self

    def _set_factors(self, Y: np.ndarray) -> None:
        self.Y = Y
        self.YtY = (Y.T @ Y).astype(np.float64)

    def _system(self, items, hours):
        """A matrix and confidences of the fold-in linear system."""
        Yu = self.Y[items].astype(np.float64)
        c = confidence(hours, self.alpha)
        A = self.YtY + (Yu.T * (c - 1.0)) @ Yu + self.reg * np.eye(self.Y.shape[1])
        return A, Yu, c

    def user_vector(self, items, hours) -> np.ndarray:
        """Fold-in: compute a new user vector without retraining."""
        A, Yu, c = self._system(items, hours)
        return np.linalg.solve(A, Yu.T @ c)

    def scores(self, items, hours):
        return (self.Y @ self.user_vector(items, hours)).astype(np.float32)

    def explain(self, items, hours, target, topk=3):
        """Split a pick's score into contributions from each of my games.

                score(target) = y_tᵀ A⁻¹ Σ_j c_j y_j  ->  contribution of game j = c_j · (y_jᵀ A⁻¹ y_t)

        Similar item vectors and longer playtime (larger c_j) mean a larger contribution.
        Plain cosine similarity would happily cite a game played for 5 minutes, so we use the real decomposition.
        """
        A, Yu, c = self._system(items, hours)
        contrib = c * (Yu @ np.linalg.solve(A, self.Y[target].astype(np.float64)))
        order = np.argsort(-contrib)[:topk]
        return [(int(items[j]), float(contrib[j])) for j in order if contrib[j] > 0]

    def state(self):
        return {"Y": self.Y}

    @classmethod
    def from_state(cls, state, params=None):
        obj = cls(**{k: v for k, v in (params or {}).items() if k in ("factors", "reg", "alpha")})
        obj._set_factors(state["Y"])
        return obj


class WithPrior:
    """Add a popularity prior to model scores: score = model + beta * prior.

    prior is the 0-1 normalised count of positive reviews. With few input games the model scores are small and
    popularity leads; with more input the model scores grow and the prior naturally matters less.
    """

    def __init__(self, model, prior: np.ndarray, beta: float):
        self.model, self.prior, self.beta = model, prior.astype(np.float32), beta
        self.name = model.name

    def scores(self, items, hours):
        return self.model.scores(items, hours) + self.beta * self.prior

    def explain(self, items, hours, target, topk=3):
        return self.model.explain(items, hours, target, topk)


def popularity_prior(items: np.ndarray, n_items: int) -> np.ndarray:
    """Positive reviews per game divided by the maximum (0-1)."""
    counts = np.bincount(items, minlength=n_items).astype(np.float64)
    return (counts / max(counts.max(), 1.0)).astype(np.float32)


MODELS = {cls.name: cls for cls in (Popularity, ItemKNN, EASE, ALS)}


def save_model(model, path) -> None:
    np.savez_compressed(path, **model.state())


def load_model(name: str, path, params: dict | None = None):
    with np.load(path) as z:
        state = {k: z[k] for k in z.files}
    return MODELS[name].from_state(state, params)

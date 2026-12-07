"""The running example shared by the explanation figures.

Participant X: predicted 32% risk of the outcome against a 5% average, described by three
exposures (PFAS, fibre intake and green space). Everything here is computed, nothing is
drawn by hand, so the slides can quote the numbers.
"""
import itertools

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score


# ---- the wavy model shared by LIME and counterfactuals ------------------------------
def risk(x, y):
    """Probability of the outcome as a function of (PFAS, fibre), both standardised."""
    return 1 / (1 + np.exp(-1.7 * (x - np.sin(1.3 * y))))


X0 = np.array([0.45, -0.3])
LIM = (-2.5, 2.5)
GX, GY = np.meshgrid(np.linspace(*LIM, 400), np.linspace(*LIM, 400))
GRID = risk(GX, GY)

# ---- the coalition game behind SHAP --------------------------------------------------
# Predicted risk for participant X when only some exposures are known (the rest averaged).
V = {(): 0.05, ("P",): 0.20, ("F",): 0.03, ("G",): 0.07, ("P", "F"): 0.18,
     ("P", "G"): 0.34, ("F", "G"): 0.05, ("P", "F", "G"): 0.32}
NAMES = {"P": "PFAS", "F": "fibre", "G": "green space"}


def v(coalition):
    return V[tuple(sorted(coalition, key="PFG".index))]


def shapley_game(value, players):
    """Exact Shapley values of any game: each player's average marginal gain over every order."""
    orders = list(itertools.permutations(players))
    marg = {k: [] for k in players}
    for order in orders:
        seen = []
        for k in order:
            marg[k].append(value(seen + [k]) - value(seen))
            seen.append(k)
    phi = {k: float(np.mean(marg[k])) for k in players}
    assert abs(sum(phi.values()) - (value(players) - value(()))) < 1e-9
    return phi, marg, orders


def shapley():
    """Exact Shapley values of the exposure game behind participant X."""
    return shapley_game(v, "PFG")


# ---- a first game, before any model: three friends split a pub-quiz prize ------------
# What each team would win. Ana and Ben together win more than their two solo prizes (they cover
# each other's gaps). Carla wins nothing alone and, worse, keeps chatting and distracting her
# teammates: every team she joins loses €6.
QUIZ = {(): 0, ("A",): 20, ("B",): 10, ("C",): 0, ("A", "B"): 40, ("A", "C"): 14,
        ("B", "C"): 4, ("A", "B", "C"): 34}
QUIZ_NAMES = {"A": "Ana", "B": "Ben", "C": "Carla"}


def quiz(coalition):
    return QUIZ[tuple(sorted(coalition, key="ABC".index))]


# ---- a toy cohort with a gradient boosting model -------------------------------------
FEATURES = ["PFAS", "fibre", "green space", "random 1", "random 2"]
CUT = 1000


def cohort(n=1600, seed=11):
    rng = np.random.default_rng(seed)
    pfas, fibre, green, r1, r2 = (rng.normal(size=n) for _ in range(5))
    logit = -3.0 + 1.5 * pfas - 0.9 * fibre + 0.5 * green + 0.5 * pfas * (fibre < 0)
    y = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return np.column_stack([pfas, fibre, green, r1, r2]), y


def fit(X, y):
    return GradientBoostingClassifier(n_estimators=120, max_depth=2, random_state=0).fit(X[:CUT], y[:CUT])


def permutation_drops(model, X, y, repeats=20, seed=2):
    """Drop in held-out AUC when each column is shuffled, one row per repeat."""
    Xt, yt = X[CUT:], y[CUT:]
    base = roc_auc_score(yt, model.predict_proba(Xt)[:, 1])
    rng = np.random.default_rng(seed)
    drops = np.zeros((repeats, X.shape[1]))
    for r in range(repeats):
        for j in range(X.shape[1]):
            Xp = Xt.copy()
            Xp[:, j] = rng.permutation(Xp[:, j])
            drops[r, j] = base - roc_auc_score(yt, model.predict_proba(Xp)[:, 1])
    return base, drops

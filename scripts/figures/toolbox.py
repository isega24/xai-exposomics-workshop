"""Block 04, the toolbox: one defining picture per method, on the running example."""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle
from sklearn.linear_model import LinearRegression

from . import toy
from .style import (GREY, NAVY, SAND, SAND_LIGHT, TEAL, TEAL_LIGHT, TERRA, TERRA_LIGHT, arrow, bare,
                    panel_title, save)


def make(out):
    return {
        "permutation": _permutation(out),
        "lime": _lime(out),
        "game": _game(out),
        "shap": _shap(out),
        "pdp": _pdp(out),
        "counterfactual": _counterfactual(out),
        "formulas": _formulas(out),
    }


# One formula per method, drawn as a strip under its figure: the formula on the first line,
# every symbol defined on the second. The order form of Shapley matches the SHAP figure.
FORMULAS = {
    "permutation": (r"$\mathrm{PI}_j \;=\; s(f;\,X,\,y) \;-\; \frac{1}{K}\sum_{k=1}^{K} s(f;\,X^{(k)}_{\pi j},\,y)$",
                    r"$s$: held-out score (here AUC)   ·   $X^{(k)}_{\pi j}$: $X$ with column $j$ shuffled, repeat $k = 1,\dots,K$"),
    "lime": (r"$g^{*} \;=\; \arg\min_{g\,\in\,G}\; \sum_{z} \pi_x(z)\,\left(f(z)-g(z)\right)^2 \;+\; \Omega(g),"
             r"\qquad \pi_x(z) = e^{-d(x,z)^2/\sigma^2}$",
             r"$G$: sparse linear models   ·   $z$: perturbed samples   ·   $\pi_x$: weight by closeness to $x$, width $\sigma$   ·   $\Omega$: penalty on size"),
    "shap": (r"$\phi_j \;=\; \frac{1}{p!}\sum_{\pi\,\in\,\Pi}\left[\,v\left(P^{\pi}_j\cup\{j\}\right)-v\left(P^{\pi}_j\right)\right],"
             r"\qquad f(x) \;=\; \phi_0+\sum_{j=1}^{p}\phi_j$",
             r"$\Pi$: the $p!$ orders   ·   $P^{\pi}_j$: exposures before $j$ in order $\pi$   ·   $v(S)$: prediction knowing only $S$   ·   $\phi_0 = \mathrm{E}[f(X)]$"),
    "pdp": (r"$\mathrm{ICE}_i(v) \;=\; f\left(v,\,x_{i,-j}\right),\qquad"
            r"\mathrm{PD}_j(v) \;=\; \frac{1}{n}\sum_{i=1}^{n} f\left(v,\,x_{i,-j}\right)$",
            r"$v$: the value exposure $j$ is set to   ·   $x_{i,-j}$: participant $i$'s other exposures, as observed   ·   the PDP is the mean of the ICE"),
    "counterfactual": (r"$x' \;=\; \arg\min_{x'}\; d(x,\,x') \quad \mathrm{subject\ to} \quad f(x') < t$",
                       r"$d$: distance between profiles (L1 keeps the change to few exposures)   ·   $t$: decision threshold"),
}


def _formulas(out):
    for name, (formula, legend) in FORMULAS.items():
        with plt.rc_context({"mathtext.fontset": "cm"}):
            fig = plt.figure(figsize=(12.1, 1.15))
            fig.text(0.0, 0.63, formula, fontsize=21, color=NAVY, va="center", ha="left")
            fig.text(0.0, 0.08, legend, fontsize=14, color=GREY, va="center", ha="left")
            fig.savefig(out / f"formula_{name}.png", dpi=200, facecolor="white")
            plt.close(fig)
    return sorted(FORMULAS)


def euro(x):
    """Euros with a real minus sign: €24, −€4."""
    return f"−€{abs(x):.0f}" if x < 0 else f"€{x:.0f}"


def _game(out):
    phi, _, orders = toy.shapley_game(toy.quiz, "ABC")
    names = toy.QUIZ_NAMES
    solo = {k: toy.quiz(k) for k in "ABC"}
    synergy = toy.quiz("AB") - solo["A"] - solo["B"]
    penalty = solo["A"] + solo["C"] - toy.quiz("AC")              # what Carla's chatter costs a team
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.6, 4.7), gridspec_kw={"width_ratios": [1.1, 1]})
    teams = ["A", "B", "C", "AB", "AC", "BC", "ABC"]
    for i, team in enumerate(teams):
        y = len(teams) - 1 - i
        own = sum(solo[k] for k in team)
        bonus = synergy if set("AB") <= set(team) else 0
        lost = own + bonus - toy.quiz(team)
        a1.barh(y, own, color=TEAL, height=0.6)
        if bonus:
            a1.barh(y, bonus, left=own, color=TERRA, height=0.6)
        if lost:
            a1.barh(y, lost, left=toy.quiz(team), color="white", edgecolor=GREY, hatch="///", height=0.6, lw=1)
        a1.text(own + bonus + 0.8, y, euro(toy.quiz(team)), va="center", fontsize=14, color=NAVY,
                fontweight="bold")
    a1.set_yticks(range(len(teams)))
    a1.set_yticklabels([" + ".join(names[k] for k in t) for t in reversed(teams)], fontsize=13)
    a1.set_xticks([])
    a1.spines["bottom"].set_visible(False)
    a1.set_xlim(0, 62)
    a1.text(toy.quiz("AB") + 6.5, 3.0, f"(+€{synergy:.0f} together)", color=TERRA, fontsize=13,
            fontweight="bold", va="center")
    a1.text(solo["A"] + 6.5, 2.0, f"(−€{penalty:.0f} with Carla)", color=GREY, fontsize=13,
            fontweight="bold", va="center")
    panel_title(a1, "What each team would win")

    people = list("ABC")
    for i, k in enumerate(people):
        half = synergy / 2 if k in "AB" else 0
        cost = phi[k] - solo[k] - half                             # this player's share of the chatter cost
        a2.bar(i, solo[k], color=TEAL, width=0.6)
        if half:
            a2.bar(i, half, bottom=solo[k], color=TERRA, width=0.6)
        a2.bar(i, cost, bottom=solo[k] + half, color="white", edgecolor=GREY, hatch="///", width=0.6, lw=1)
        top = max(solo[k] + half, 0)
        a2.text(i, top + 0.8, euro(phi[k]), ha="center", fontsize=16, fontweight="bold",
                color=TERRA if phi[k] < 0 else NAVY)
    a2.axhline(0, color=SAND, lw=1.2)
    a2.set_xticks(range(3))
    a2.set_xticklabels([names[k] for k in people], fontsize=14)
    a2.tick_params(axis="x", length=0)
    a2.set_yticks([])
    a2.spines["left"].set_visible(False)
    a2.spines["bottom"].set_visible(False)
    a2.set_ylim(-7, 33)
    a2.text(0.75, 31.3, "own prize", color=TEAL, fontsize=13, fontweight="bold")
    a2.text(0.75, 29.1, "half the synergy each", color=TERRA, fontsize=13, fontweight="bold")
    a2.text(0.75, 26.9, "share of the chatter cost", color=GREY, fontsize=13, fontweight="bold")
    panel_title(a2, f"Shapley split of the €{toy.quiz('ABC')}")
    fig.subplots_adjust(wspace=0.35)
    save(fig, out, "tool_game.png")
    return {"phi": phi, "prize": toy.quiz("ABC"), "synergy": synergy, "penalty": penalty,
            "orders": len(orders), "solo": solo}


def _draw_model(ax, alpha=1.0):
    ax.contourf(toy.GX, toy.GY, toy.GRID, levels=[0, 0.5, 1], colors=[TEAL_LIGHT, TERRA_LIGHT], alpha=alpha)
    ax.contour(toy.GX, toy.GY, toy.GRID, levels=[0.5], colors=[NAVY], linewidths=1.4)
    ax.set_xlim(*toy.LIM)
    ax.set_ylim(*toy.LIM)
    ax.set_xlabel("PFAS")
    ax.set_ylabel("fibre intake")
    bare(ax)


def _permutation(out):
    X, y = toy.cohort()
    model = toy.fit(X, y)
    auc, drops = toy.permutation_drops(model, X, y)
    names = toy.FEATURES
    order = np.argsort(drops.mean(0))

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.6, 4.5), gridspec_kw={"width_ratios": [1.15, 1]})
    a1.set_xlim(0, 1)
    a1.set_ylim(0, 1)
    a1.axis("off")
    panel_title(a1, "Shuffle one column, keep the rest")
    cols = ["PFAS", "fibre", "green"]
    grid = np.random.default_rng(4).random((6, 3))

    def draw_grid(x0, data, shuffled_col=None, title=""):
        cw, ch = 0.11, 0.095
        for j, name in enumerate(cols):
            a1.text(x0 + j * cw + cw / 2, 0.80, name, ha="center", fontsize=12, color=GREY)
            for i in range(6):
                face = TERRA if j == shuffled_col else TEAL
                a1.add_patch(Rectangle((x0 + j * cw + 0.006, 0.66 - i * ch), cw - 0.012, ch - 0.012,
                                       fc=face, alpha=0.18 + 0.75 * data[i, j], lw=0))
        a1.text(x0 + 1.5 * cw, 0.07, title, ha="center", fontsize=14, fontweight="bold", color=NAVY)

    shuffled = grid.copy()
    shuffled[:, 0] = np.random.default_rng(9).permutation(grid[:, 0])
    draw_grid(0.02, grid, title="original")
    draw_grid(0.56, shuffled, shuffled_col=0, title="PFAS shuffled")
    arrow(a1, (0.40, 0.45), (0.53, 0.45), lw=2.4, scale=22)
    a1.text(0.465, 0.52, "AUC\ndrops", ha="center", fontsize=13, color=GREY)

    real = {"PFAS", "fibre", "green space"}
    a2.barh(range(len(names)), drops.mean(0)[order], xerr=drops.std(0)[order],
            color=[TERRA if names[i] in real else SAND for i in order], height=0.62,
            error_kw={"ecolor": NAVY, "lw": 1.6, "capsize": 4})
    a2.set_yticks(range(len(names)))
    a2.set_yticklabels([names[i] for i in order], fontsize=14)
    a2.set_xlabel("drop in AUC (mean and spread over 20 shuffles)", fontsize=13)
    a2.spines["left"].set_visible(False)
    a2.tick_params(axis="y", length=0)
    panel_title(a2, "The bigger the drop, the more the model used it", x=-0.2)
    fig.subplots_adjust(wspace=0.3)
    save(fig, out, "tool_permutation.png")
    return {"auc": float(auc), "drop": dict(zip(names, drops.mean(0).tolist()))}


def _lime(out):
    rng = np.random.default_rng(5)
    sigma = 0.5
    x0 = toy.X0
    samples = x0 + rng.normal(0, sigma, (110, 2))
    weights = np.exp(-((samples - x0) ** 2).sum(1) / (2 * sigma ** 2))
    lin = LinearRegression().fit(samples, toy.risk(samples[:, 0], samples[:, 1]), sample_weight=weights)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.6, 4.7))
    _draw_model(a1)
    a1.add_patch(Circle(x0, 2 * sigma, fill=False, ec=NAVY, lw=1.6, ls=(0, (4, 3))))
    a1.scatter(*x0, s=170, color=TERRA, ec="white", lw=2, zorder=5)
    a1.text(x0[0] + 0.25, x0[1] + 0.3, "X", fontsize=18, fontweight="bold", color=TERRA)
    a1.text(x0[0], x0[1] - 2 * sigma - 0.12, "neighbourhood", ha="center", va="top", fontsize=13, color=NAVY)
    panel_title(a1, "The model: complicated")
    a2.set_xlim(x0[0] - 2.3 * sigma, x0[0] + 2.3 * sigma)
    a2.set_ylim(x0[1] - 2.3 * sigma, x0[1] + 2.3 * sigma)
    a2.set_aspect("equal")
    bare(a2)
    a2.contourf(toy.GX, toy.GY, toy.GRID, levels=[0, 0.5, 1], colors=[TEAL_LIGHT, TERRA_LIGHT], alpha=0.55)
    high = toy.risk(samples[:, 0], samples[:, 1]) >= 0.5
    a2.contour(toy.GX, toy.GY, toy.GRID, levels=[0.5], colors=[GREY], linewidths=1.6, linestyles=[(0, (3, 3))])
    a2.scatter(samples[:, 0], samples[:, 1], s=20 + 160 * weights, c=np.where(high, TERRA, TEAL),
               alpha=0.85, lw=0, zorder=3)
    # the local line: where the fitted linear surrogate crosses 0.5
    b0, (b1, b2) = lin.intercept_, lin.coef_
    ys = np.linspace(x0[1] - 2.3 * sigma, x0[1] + 2.3 * sigma, 50)
    xs = (0.5 - b0 - b2 * ys) / b1
    inside = (xs > x0[0] - 2.3 * sigma) & (xs < x0[0] + 2.3 * sigma)
    a2.plot(xs[inside], ys[inside], color=NAVY, lw=3.2, zorder=4)
    a2.scatter(*x0, s=170, color=TERRA, ec="white", lw=2, zorder=6)
    panel_title(a2, "Zoom in: a straight line is enough")
    a2.set_xlabel("PFAS")
    a2.set_ylabel("fibre intake")
    fig.subplots_adjust(wspace=0.12)
    save(fig, out, "tool_lime.png")
    return {"coef_pfas": float(b1), "coef_fibre": float(b2)}


def _shap(out):
    phi, marg, orders = toy.shapley()
    gains = marg["P"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.6, 4.9), gridspec_kw={"width_ratios": [1.05, 1]})
    a1.set_xlim(0, 1)
    a1.set_ylim(-1.3, len(orders) + 0.6)
    a1.axis("off")
    panel_title(a1, "PFAS joins the team in every order")
    for i, order in enumerate(orders):
        y = len(orders) - 1 - i
        for j, k in enumerate(order):
            x = 0.05 + j * 0.115
            a1.scatter([x], [y], s=900, fc=TERRA if k == "P" else SAND_LIGHT,
                       ec=TERRA if k == "P" else SAND, lw=1.2, zorder=3)
            a1.text(x, y, k, ha="center", va="center", fontsize=13, fontweight="bold",
                    color="white" if k == "P" else GREY)
        gain = marg["P"][i]
        a1.add_patch(Rectangle((0.5, y - 0.22), gain * 1.6, 0.44, fc=TERRA, lw=0))
        a1.text(0.5 + gain * 1.6 + 0.015, y, f"+{gain * 100:.0f}", va="center", fontsize=13, color=NAVY)
    avg = 0.5 + phi["P"] * 1.6
    a1.plot([avg, avg], [-0.45, len(orders) - 0.4], color=NAVY, lw=1.6, ls=(0, (4, 3)))
    a1.text(avg, -0.55, f"average +{phi['P'] * 100:.0f}", ha="center", va="top",
            fontsize=14, fontweight="bold", color=NAVY)
    a1.text(0.5, len(orders) - 0.3, "gain from adding PFAS", fontsize=12, color=GREY)
    a1.text(0.0, -1.15, "P = PFAS   F = fibre   G = green space", fontsize=12, color=GREY)

    steps = [("average\nparticipant", toy.v(()), None), ("PFAS", phi["P"], TERRA),
             ("green\nspace", phi["G"], TERRA), ("fibre", phi["F"], TEAL),
             ("participant\nX", toy.v("PFG"), None)]
    level = 0.0
    for i, (label, val, color) in enumerate(steps):
        if color is None:
            a2.bar(i, val, color=NAVY if i else SAND, width=0.62)
            a2.text(i, val + 0.012, f"{val * 100:.0f}%", ha="center", fontsize=15, fontweight="bold", color=NAVY)
            level = val
        else:
            a2.bar(i, val, bottom=level, color=color, width=0.62)
            a2.text(i, level + max(val, 0) + 0.012, f"{val * 100:+.0f}".replace("-", "−"),
                    ha="center", fontsize=15, fontweight="bold", color=NAVY)
            level += val
    a2.set_xticks(range(len(steps)))
    a2.set_xticklabels([s[0] for s in steps], fontsize=13)
    a2.set_yticks([])
    a2.spines["left"].set_visible(False)
    a2.set_ylim(0, 0.38)
    panel_title(a2, "Fair shares add up to the prediction")
    fig.subplots_adjust(wspace=0.12)
    save(fig, out, "tool_shap.png")
    return {"phi": phi, "base": toy.v(()), "prediction": toy.v("PFG"),
            "gain_min": float(min(gains)), "gain_max": float(max(gains))}


def _pdp(out):
    X, y = toy.cohort()
    model = toy.fit(X, y)
    vals = np.linspace(-2, 2, 40)
    sel = np.random.default_rng(3).choice(np.arange(toy.CUT, len(X)), 30, replace=False)
    ice = []
    for i in sel:
        rows = np.tile(X[i], (len(vals), 1))
        rows[:, 0] = vals
        ice.append(model.predict_proba(rows)[:, 1])
    pdp = []
    for val in vals:
        Xa = X[toy.CUT:].copy()
        Xa[:, 0] = val
        pdp.append(model.predict_proba(Xa)[:, 1].mean())

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.6, 4.6))
    for curve in ice:
        a1.plot(vals, curve, color=TEAL_LIGHT, lw=1.6)
    a1.plot(vals, pdp, color=TERRA, lw=4.2)
    a1.set_xlabel("PFAS (everyone set to each value)")
    a1.set_ylabel("predicted risk")
    a1.set_yticks([])
    a1.text(0.02, 0.97, "average (PDP)", transform=a1.transAxes, color=TERRA, va="top", fontsize=15, fontweight="bold")
    a1.text(0.02, 0.87, "one curve per participant (ICE)", transform=a1.transAxes, color=TEAL, fontsize=14, va="top")
    panel_title(a1, "Sweep one exposure")
    corr = np.random.default_rng(6).multivariate_normal([0, 0], [[1, 0.92], [0.92, 1]], 300)
    a2.scatter(corr[:, 0], corr[:, 1], s=26, color=TEAL_LIGHT, lw=0)
    level_x = 1.8
    a2.axvline(level_x, color=NAVY, lw=1.3, ls=(0, (4, 3)))
    a2.scatter(np.full(60, level_x), corr[:60, 1], s=55, fc="white", ec=TERRA, lw=1.8, zorder=3)
    a2.set_xlim(-3, 4.4)
    a2.set_ylim(-3, 3)
    a2.set_xlabel("PFOS")
    a2.set_ylabel("PFOA")
    a2.set_xticks([])
    a2.set_yticks([])
    a2.text(2.05, -2.0, "profiles never\nseen in the data", fontsize=14, color=TERRA, fontweight="bold",
            va="center", ha="left")
    panel_title(a2, "…but correlated exposures move together")
    fig.subplots_adjust(wspace=0.22)
    save(fig, out, "tool_pdp.png")
    return {"ice_curves": len(sel)}


def _counterfactual(out):
    x0 = toy.X0
    cloud = np.random.default_rng(8).normal(0, 0.95, (160, 2))
    cand = np.column_stack([toy.GX.ravel(), toy.GY.ravel()])[toy.GRID.ravel() < 0.5]
    nearest = cand[((cand - x0) ** 2).sum(1).argmin()]
    row = toy.GRID[np.abs(toy.GY[:, 0] - x0[1]).argmin()]
    pfas_only = np.array([toy.GX[0][np.where((row < 0.5) & (toy.GX[0] < x0[0]))[0].max()], x0[1]])
    col = toy.GRID[:, np.abs(toy.GX[0] - x0[0]).argmin()]
    ok = np.where(col < 0.5)[0]
    fibre_only = np.array([x0[0], toy.GY[ok[np.abs(toy.GY[ok, 0] - x0[1]).argmin()], 0]])

    fig, ax = plt.subplots(figsize=(6.4, 4.9))
    _draw_model(ax, alpha=0.8)
    ax.scatter(cloud[:, 0], cloud[:, 1], s=14, color=GREY, alpha=0.35, lw=0)
    for tgt, style in ((nearest, "-"), (pfas_only, (0, (3, 3))), (fibre_only, (0, (3, 3)))):
        arrow(ax, x0, tgt, lw=2.6, ls=style, scale=22, zorder=4, shrinkA=9, shrinkB=2)
        ax.scatter(*tgt, s=90, color="white", ec=NAVY, lw=2.2, zorder=5)
    labels = ((nearest, "smallest change", (-0.15, 0.32), "right"),
              (pfas_only, "PFAS only", (-0.05, -0.45), "right"),
              (fibre_only, "fibre only", (0.35, 0.2), "left"))
    for tgt, tag, off, ha in labels:
        ax.text(tgt[0] + off[0], tgt[1] + off[1], tag, fontsize=13, color=NAVY, fontweight="bold", ha=ha,
                bbox={"fc": "white", "ec": "none", "alpha": 0.75, "pad": 1.5}, zorder=7)
    ax.scatter(*x0, s=190, color=TERRA, ec="white", lw=2, zorder=6)
    ax.text(x0[0] + 0.2, x0[1] - 0.35, "X", fontsize=18, fontweight="bold", color=TERRA, zorder=7)
    ax.text(-2.4, 2.25, "low risk", fontsize=14, color=TEAL, fontweight="bold")
    ax.text(2.4, -2.35, "high risk", fontsize=14, color=TERRA, fontweight="bold", ha="right")
    save(fig, out, "tool_counterfactual.png")
    return {"nearest": nearest.tolist(), "pfas_only": pfas_only.tolist(), "fibre_only": fibre_only.tolist()}

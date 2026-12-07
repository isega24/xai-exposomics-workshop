"""Block 05, exposomics: where the default assumptions of the toolbox break.

Every panel except the causal diagrams is computed on a simulated cohort, so the slide can
quote what the simulation shows.
"""
import matplotlib.pyplot as plt
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Lasso, RidgeCV
from sklearn.metrics import r2_score

from .style import GREY, NAVY, SAND, SAND_LIGHT, TEAL, TEAL_LIGHT, TERRA_LIGHT, TERRA, arrow, card, panel_title, save

EXPOSURES = ["PFAS", "NO2", "fibre", "PM2.5", "cotinine", "mercury", "BPA", "green space", "lead",
             "phthalates"]


def make(out):
    return {
        "instability": _instability(out),
        "correlated": _correlated(out),
        "blocks": _blocks(out),
        "causal": _causal(out),
    }


def _instability(out):
    """Small n, many features: the top-5 list across bootstrap resamples of one cohort."""
    rng = np.random.default_rng(31)
    n, p = 150, 50
    names = EXPOSURES + [f"exposure {i}" for i in range(len(EXPOSURES) + 1, p + 1)]
    X = rng.normal(size=(n, p))
    X[:, 3] = 0.8 * X[:, 1] + 0.6 * rng.normal(size=n)      # PM2.5 moves with NO2
    X[:, 9] = 0.7 * X[:, 6] + 0.7 * rng.normal(size=n)      # phthalates move with BPA
    effects = {0: 1.0, 1: 0.4, 2: -0.4, 4: 0.3, 6: 0.3}     # every other column is noise or a proxy
    y = sum(b * X[:, j] for j, b in effects.items()) + rng.normal(0, 1.2, n)
    resamples, top_k = 5, 5
    tops = []
    for r in range(resamples):
        idx = rng.integers(0, n, n)
        oob = np.setdiff1d(np.arange(n), idx)
        model = RandomForestRegressor(n_estimators=200, min_samples_leaf=3, random_state=r, n_jobs=-1)
        model.fit(X[idx], y[idx])
        imp = permutation_importance(model, X[oob], y[oob], n_repeats=5, random_state=r).importances_mean
        tops.append([names[j] for j in np.argsort(imp)[::-1][:top_k]])

    fig, ax = plt.subplots(figsize=(11.6, 4.4))
    ax.set_xlim(0, 11.6)
    ax.set_ylim(0, 4.4)
    ax.axis("off")
    cw, gap, x0 = 1.95, 0.15, 1.1
    for r, top in enumerate(tops):
        x = x0 + r * (cw + gap)
        ax.text(x + cw / 2, 4.15, f"resample {r + 1}", ha="center", fontsize=14, color=GREY, fontweight="bold")
        for k, name in enumerate(top):
            y = 3.35 - k * 0.72
            lead = name == tops[0][0]
            card(ax, x, y - 0.27, cw, 0.54, face=TERRA if lead else "white", edge=TERRA if lead else SAND,
                 lw=1.4, r=0.1)
            ax.text(x + cw / 2, y, name, ha="center", va="center", fontsize=15,
                    color="white" if lead else NAVY, fontweight="bold" if lead else "normal")
    for k in range(top_k):
        ax.text(0.85, 3.35 - k * 0.72, f"#{k + 1}", ha="right", va="center", fontsize=15, color=GREY)
    save(fig, out, "expo_instability.png")
    lead_kept = sum(t[0] == tops[0][0] for t in tops)
    distinct = len({name for t in tops for name in t[1:]})
    numbered = set(names[len(EXPOSURES):])               # the numbered columns carry no effect at all
    noise_rest = len({name for t in tops for name in t[1:] if name in numbered})
    return {"tops": tops, "lead": tops[0][0], "lead_kept": lead_kept, "distinct_rest": distinct,
            "signals": [names[j] for j in effects], "noise_rest": noise_rest,
            "n": n, "p": p, "resamples": resamples}


def _correlated(out):
    """Two correlated PFAS share one effect; a sparse model credits them in any proportion."""
    rng = np.random.default_rng(41)

    def draw(n):
        shared = rng.normal(size=n)
        pfoa, pfos = (np.sqrt(0.95) * shared + np.sqrt(0.05) * rng.normal(size=n) for _ in range(2))
        other = rng.normal(size=(n, 4))
        y = 0.5 * pfoa + 0.5 * pfos + 0.3 * other[:, 0] + rng.normal(0, 1.0, n)
        return np.column_stack([pfoa, pfos, other]), y

    X, y = draw(300)
    Xt, yt = draw(2000)
    coefs, r2 = [], []
    for _ in range(50):
        idx = rng.integers(0, len(X), len(X))
        model = Lasso(alpha=0.2).fit(X[idx], y[idx])
        coefs.append(model.coef_[:2])
        r2.append(r2_score(yt, model.predict(Xt)))
    coefs, r2 = np.clip(np.array(coefs), 0, None), np.array(r2)
    share = coefs[:, 1] / coefs.sum(1)
    order = np.argsort(share)
    picks = [order[0], order[len(order) // 2], order[-1]]
    corr = float(np.corrcoef(X[:, 0], X[:, 1])[0, 1])

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.6, 4.6), gridspec_kw={"width_ratios": [1, 1.5]})
    a1.scatter(X[:, 1], X[:, 0], s=22, color=TEAL_LIGHT, lw=0)
    a1.set_xlabel("PFOS")
    a1.set_ylabel("PFOA")
    a1.set_xticks([])
    a1.set_yticks([])
    a1.text(0.04, 0.94, f"r = {corr:.2f}", transform=a1.transAxes, fontsize=18, fontweight="bold",
            color=NAVY, va="top")
    panel_title(a1, "PFOA and PFOS rise and fall together")
    # Shares of the credit, each bar summing to 100%: the truth first, then three refits.
    bars = [("truth", 0.5, None)] + [(f"refit {i + 1}", 1 - share[b], r2[b]) for i, b in enumerate(picks)]
    for i, (label, oa, _) in enumerate(bars):
        os_ = 1 - oa
        truth = label == "truth"
        a2.bar(i, oa, color=TEAL_LIGHT if truth else TEAL, width=0.6, edgecolor="white")
        a2.bar(i, os_, bottom=oa, color=TERRA_LIGHT if truth else TERRA, width=0.6, edgecolor="white")
        for name, val, base in (("PFOA", oa, 0), ("PFOS", os_, oa)):
            if val > 0.12:
                a2.text(i, base + val / 2, f"{name}\n{val:.0%}", ha="center", va="center", fontsize=13,
                        color=NAVY if truth else "white", fontweight="bold")
    a2.axvline(0.5, color=SAND, lw=1.4, ls=(0, (4, 3)))
    a2.set_xticks(range(len(bars)))
    a2.set_xticklabels(["the truth\n(simulated)"] + [f"{label}\nR² = {r:.2f}" for label, _, r in bars[1:]],
                       fontsize=14)
    a2.tick_params(axis="x", length=0)
    a2.set_ylabel("share of the credit")
    a2.set_yticks([])
    a2.set_ylim(0, 1)
    panel_title(a2, "Same accuracy, a different favourite each time")
    fig.subplots_adjust(wspace=0.22)
    save(fig, out, "expo_correlated.png")
    return {"corr": corr, "pfos_share": [float(share[b]) for b in picks], "r2": [float(r2[b]) for b in picks],
            "share_range": [float(share.min()), float(share.max())], "resamples": len(share)}


def _blocks(out):
    """A metabolome block carries the signal together, so no single metabolite looks important."""
    rng = np.random.default_rng(51)
    n = 600
    expo = rng.normal(size=(n, 8))
    latent = rng.normal(size=n)
    metab = latent[:, None] + rng.normal(size=(n, 60))
    prot = rng.normal(size=(n, 15))
    y = 0.45 * expo[:, 0] + 0.8 * latent + 0.35 * prot[:, 0] + rng.normal(0, 0.8, n)
    X = np.hstack([expo, metab, prot])
    names = (EXPOSURES[:8] + [f"metabolite {i + 1}" for i in range(60)] + [f"protein {i + 1}" for i in range(15)])
    block_of = ["exposome"] * 8 + ["metabolome"] * 60 + ["proteome"] * 15
    colors = {"exposome": TERRA, "metabolome": TEAL, "proteome": NAVY}
    cut = 400
    model = RidgeCV(alphas=np.logspace(-2, 3, 30)).fit(X[:cut], y[:cut])
    Xt, yt = X[cut:], y[cut:]
    base = r2_score(yt, model.predict(Xt))
    prng = np.random.default_rng(5)

    def drop(cols, repeats=10):
        out_ = []
        for _ in range(repeats):
            Xp = Xt.copy()
            Xp[:, cols] = Xt[prng.permutation(len(Xt))][:, cols]
            out_.append(base - r2_score(yt, model.predict(Xp)))
        return float(np.mean(out_))

    single = np.array([drop([j]) for j in range(X.shape[1])])
    blocks = {b: drop([j for j, bb in enumerate(block_of) if bb == b]) for b in colors}
    top = np.argsort(single)[::-1][:8]

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.6, 4.6), gridspec_kw={"width_ratios": [1.25, 1]})
    a1.barh(range(8), single[top][::-1], color=[colors[block_of[j]] for j in top[::-1]], height=0.62)
    a1.set_yticks(range(8))
    a1.set_yticklabels([names[j] for j in top[::-1]], fontsize=14)
    a1.tick_params(axis="y", length=0)
    a1.spines["left"].set_visible(False)
    a1.set_xlabel("drop in R² when shuffled")
    panel_title(a1, "One feature at a time", x=-0.3)
    xmax = max(blocks.values()) * 1.15
    a1.set_xlim(0, xmax)
    names_b = list(colors)
    a2.barh(range(3), [blocks[b] for b in names_b][::-1], color=[colors[b] for b in names_b][::-1], height=0.55)
    a2.set_yticks(range(3))
    a2.set_yticklabels(names_b[::-1], fontsize=15)
    a2.tick_params(axis="y", length=0)
    a2.spines["left"].set_visible(False)
    a2.set_xlim(0, xmax)
    a2.set_xlabel("drop in R² when shuffled")
    panel_title(a2, "One block at a time", x=-0.3)
    fig.subplots_adjust(wspace=0.45)
    save(fig, out, "expo_blocks.png")
    return {"r2": float(base), "blocks": blocks, "top_single": [names[j] for j in top],
            "best_metabolite": float(single[8:68].max()),
            "n_metabolites": int(metab.shape[1]), "n_proteins": int(prot.shape[1])}


def _node(ax, x, y, text, w=2.3, h=0.8, color=NAVY):
    card(ax, x - w / 2, y - h / 2, w, h, face="white", edge=color, lw=2.0, r=0.12, zorder=3)
    ax.text(x, y, text, ha="center", va="center", fontsize=16, fontweight="bold", color=color, zorder=4)


def _causal(out):
    fig, ax = plt.subplots(figsize=(11.6, 4.4))
    ax.set_xlim(0, 11.6)
    ax.set_ylim(0, 4.4)
    ax.axis("off")
    # confounding
    ax.text(0.1, 4.15, "Confounding", fontsize=18, fontweight="bold", color=NAVY)
    _node(ax, 2.75, 3.15, "deprivation", color=GREY)
    _node(ax, 1.2, 0.75, "green space")
    _node(ax, 4.3, 0.75, "BMI")
    arrow(ax, (2.4, 2.72), (1.5, 1.2), color=GREY, lw=2.4)
    arrow(ax, (3.1, 2.72), (4.0, 1.2), color=GREY, lw=2.4)
    arrow(ax, (2.4, 0.75), (3.1, 0.75), color=TERRA, lw=2.6, ls=(0, (4, 3)))
    ax.text(2.75, 0.05, "the model credits green space", ha="center", fontsize=14, color=TERRA, fontweight="bold")
    # reverse causation
    ax.text(6.4, 4.15, "Reverse causation", fontsize=18, fontweight="bold", color=NAVY)
    _node(ax, 7.4, 2.0, "metabolite")
    _node(ax, 10.4, 2.0, "early disease", w=2.4)
    arrow(ax, (10.2, 2.45), (7.6, 2.45), color=GREY, lw=2.4, connectionstyle="arc3,rad=0.35")
    arrow(ax, (7.6, 1.55), (10.2, 1.55), color=TERRA, lw=2.6, ls=(0, (4, 3)), connectionstyle="arc3,rad=0.35")
    ax.text(8.9, 3.35, "what really happens", ha="center", fontsize=14, color=GREY, fontweight="bold")
    ax.text(8.9, 0.45, "what the model credits", ha="center", fontsize=14, color=TERRA, fontweight="bold")
    save(fig, out, "expo_causal.png")
    return {}

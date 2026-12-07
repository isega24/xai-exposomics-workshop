"""Block 06, trustworthy explanations: the label-randomisation sanity check."""
import matplotlib.pyplot as plt
import numpy as np

from . import toy
from .style import NAVY, SAND, TERRA, panel_title, save


def make(out):
    X, y = toy.cohort()
    auc, drops = toy.permutation_drops(toy.fit(X, y), X, y)
    y_null = np.random.default_rng(0).permutation(y)
    auc_null, drops_null = toy.permutation_drops(toy.fit(X, y_null), X, y_null)
    real = {"PFAS", "fibre", "green space"}
    names = toy.FEATURES
    xmax = drops.mean(0).max() * 1.25

    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.4), sharey=True)
    panels = (("Trained on the real labels", auc, drops), ("Trained on shuffled labels", auc_null, drops_null))
    for ax, (title, score, d) in zip(axes, panels):
        rows = range(len(names))[::-1]
        ax.barh(rows, d.mean(0), xerr=d.std(0), height=0.6,
                color=[TERRA if nm in real else SAND for nm in names],
                error_kw={"ecolor": NAVY, "lw": 1.5, "capsize": 4})
        ax.axvline(0, color=NAVY, lw=1)
        ax.set_xlim(-0.03, xmax)
        ax.set_xlabel("drop in AUC when shuffled")
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.text(0.97, 0.06, f"AUC {score:.2f}", transform=ax.transAxes, ha="right", fontsize=18,
                fontweight="bold", color=NAVY)
        panel_title(ax, title, x=0.0)
    axes[0].set_yticks(list(range(len(names))[::-1]))
    axes[0].set_yticklabels(names, fontsize=14)
    fig.subplots_adjust(wspace=0.12)
    save(fig, out, "trust_sanity.png")
    return {"auc": float(auc), "auc_null": float(auc_null),
            "max_drop_null": float(drops_null.mean(0).max()), "drop_pfas": float(drops.mean(0)[0])}

"""Block 01, machine-learning basics: two tasks, one pipeline, two classic headaches."""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

from .style import (GREY, NAVY, SAND, SAND_LIGHT, TEAL, TEAL_LIGHT, TERRA, TERRA_LIGHT, arrow, card,
                    panel_title, save)


def make(out):
    _tasks(out)
    numbers = {"imbalance": _imbalance(out)}
    _levers(out)
    numbers["missing"] = _missing(out)
    _imputers(out)
    return numbers


def _panels(width_ratios=(1, 1), wspace=0.16):
    """The two top panels of a basics slide; the strip under them is its own figure."""
    fig = plt.figure(figsize=(11.6, 3.9))
    gs = fig.add_gridspec(1, 2, width_ratios=list(width_ratios), wspace=wspace)
    return fig, fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])


def _strip_figure(out, name, label, chips, **kw):
    """The chip strip a basics slide reveals on the second click."""
    fig, ax = plt.subplots(figsize=(11.6, 0.75))
    _strip(ax, label, chips, **kw)
    save(fig, out, name)


def _strip(ax, label, chips, x0=2.3, gap=0.35, arrows=False):
    """A row of rounded chips under a figure: a label, then the chips (optionally chained)."""
    ax.set_xlim(0, 11.6)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.05, 0.5, label, fontsize=15, fontweight="bold", color=NAVY, va="center")
    x = x0
    for i, (text, width) in enumerate(chips):
        card(ax, x, 0.12, width, 0.76, face=SAND_LIGHT, edge=SAND, r=0.12)
        ax.text(x + width / 2, 0.5, text, ha="center", va="center", fontsize=15, color=NAVY)
        if arrows and i < len(chips) - 1:
            arrow(ax, (x + width + 0.04, 0.5), (x + width + gap - 0.04, 0.5), color=GREY, lw=1.8, scale=16)
        x += width + gap


def _tasks(out):
    fig, a1, a2 = _panels()
    rng = np.random.default_rng(4)

    x = rng.uniform(0, 10, 60)
    y = 1.2 + 0.32 * x + rng.normal(0, 0.55, 60)
    slope, intercept = np.polyfit(x, y, 1)
    a1.scatter(x, y, s=36, color=TEAL_LIGHT, lw=0)
    a1.plot([0, 10], [intercept, intercept + slope * 10], color=NAVY, lw=3)
    i = int(np.argmax(y - (intercept + slope * x)))
    a1.plot([x[i], x[i]], [y[i], intercept + slope * x[i]], color=TERRA, lw=2.6)
    a1.scatter([x[i]], [y[i]], s=60, color=TERRA, lw=0, zorder=3)
    a1.text(x[i] + 0.25, (y[i] + intercept + slope * x[i]) / 2, "error", color=TERRA, fontsize=14,
            fontweight="bold", va="center")
    a1.set_xlabel("exposure")
    a1.set_ylabel("HOMA-IR")
    a1.set_xticks([])
    a1.set_yticks([])
    panel_title(a1, "Regression: predict a number")

    x2 = rng.uniform(0, 10, 70)
    case = rng.random(70) < 1 / (1 + np.exp(-1.1 * (x2 - 6)))
    jitter = rng.uniform(-0.04, 0.04, 70)
    a2.scatter(x2[~case], (case + jitter)[~case], s=36, color=TEAL_LIGHT, lw=0)
    a2.scatter(x2[case], (case + jitter)[case], s=36, color=TERRA, lw=0)
    xs = np.linspace(0, 10, 200)
    a2.plot(xs, 1 / (1 + np.exp(-1.1 * (xs - 6))), color=NAVY, lw=3)
    a2.axhline(0.5, color=GREY, lw=1.4, ls=(0, (4, 3)))
    a2.text(0.1, 0.55, "threshold", fontsize=13, color=GREY)
    a2.set_yticks([0, 1])
    a2.set_yticklabels(["no case", "case"])
    a2.set_xticks([])
    a2.set_xlabel("exposure")
    panel_title(a2, "Classification: a probability, then a label")

    save(fig, out, "basics_tasks.png")
    _strip_figure(out, "basics_tasks_strip.png", "Same pipeline",
                  [("split", 1.3), ("fit", 1.3), ("tune", 1.3), ("evaluate on held-out data", 3.6)],
                  arrows=True, gap=0.45)


def _imbalance(out):
    fig, a1, a2 = _panels((1, 1.7), wspace=0.25)

    counts = {"no case": 950, "case": 50}
    bars = a1.bar(list(counts), list(counts.values()), color=[TEAL_LIGHT, TERRA], width=0.6)
    for b, n in zip(bars, counts.values()):
        a1.text(b.get_x() + b.get_width() / 2, n + 25, f"{n}", ha="center", fontsize=19, fontweight="bold",
                color=NAVY)
    a1.set_ylim(0, 1150)
    a1.set_yticks([])
    a1.spines["left"].set_visible(False)
    a1.tick_params(axis="x", labelsize=15, length=0)
    panel_title(a1, "Classification: 5% cases")

    outcome = np.random.default_rng(12).lognormal(mean=0.8, sigma=0.55, size=1000)
    cut = np.quantile(outcome, 0.9)
    bins = np.linspace(0, outcome.max() * 1.01, 45)
    _, edges, patches = a2.hist(outcome, bins=bins, color=TEAL_LIGHT, lw=0)
    for left, patch in zip(edges[:-1], patches):
        if left >= cut:
            patch.set_facecolor(TERRA)
    a2.axvline(cut, color=NAVY, lw=1.3, ls=(0, (4, 3)))
    top = a2.get_ylim()[1]
    a2.text(cut + 0.6, top * 0.92, "90% of participants:\nthe average loss follows them",
            fontsize=14, color=TEAL, fontweight="bold", va="top")
    arrow(a2, (cut + 0.5, top * 0.84), (np.median(outcome) + 0.9, top * 0.72), color=TEAL, lw=1.8, scale=16)
    a2.text(cut + 0.6, top * 0.45, "top 10%: sparse,\noften the clinical target",
            fontsize=14, color=TERRA, fontweight="bold", va="top")
    a2.set_yticks([])
    a2.spines["left"].set_visible(False)
    a2.set_xlabel("HOMA-IR")
    panel_title(a2, "Regression: a sparse tail")

    save(fig, out, "basics_imbalance.png")
    _strip_figure(out, "basics_imbalance_strip.png", "Levers",
                  [("class weights", 2.2), ("resampling (SMOTE, SMOGN)", 3.6), ("weighted loss", 2.2)],
                  x0=1.3, gap=0.35)
    return {"cases": counts["case"], "n": sum(counts.values()), "tail_cut": float(cut)}


def _missing(out):
    """Participants by variables: scattered gaps, and two blocks that rarely overlap."""
    fig, a1, a2 = _panels((1.5, 1), wspace=0.08)

    n_rows = 12
    blocks = [("exposome", 3), ("metabolome", 3), ("accel.", 2), ("PGS", 2)]
    observed = np.ones((n_rows, 10), bool)
    for r, c in [(1, 1), (3, 4), (4, 0), (6, 5), (8, 2), (9, 3), (10, 1)]:
        observed[r, c] = False
    observed[7:, 6:8] = False     # no accelerometry for the bottom rows
    observed[:5, 8:10] = False    # no PGS for the top rows
    both = int((observed[:, 6:8].all(1) & observed[:, 8:10].all(1)).sum())
    complete = int(observed.all(1).sum())

    cw, ch, gap, top = 0.5, 0.24, 0.25, n_rows * 0.24
    col = 0
    for b, (name, width) in enumerate(blocks):
        bx = col * cw + b * gap
        a1.text(bx + width * cw / 2, top + 0.1, name, ha="center", va="bottom", fontsize=12, color=GREY,
                fontweight="bold", linespacing=0.95)
        for j in range(width):
            for r in range(n_rows):
                ok = observed[r, col + j]
                a1.add_patch(Rectangle((bx + j * cw + 0.02, top - (r + 1) * ch + 0.02), cw - 0.04, ch - 0.04,
                                       fc=TEAL if ok else "white", ec=TEAL if ok else SAND, lw=1.2,
                                       alpha=0.85 if ok else 1))
        col += width
    a1.set_xlim(-0.2, 10 * cw + 3 * gap + 0.2)
    a1.set_ylim(-0.1, top + 0.7)
    a1.set_aspect("equal")
    a1.axis("off")
    a1.text(-0.1, top / 2, "participants", rotation=90, ha="right", va="center", fontsize=13, color=GREY)

    a2.set_xlim(0, 4.6)
    a2.set_ylim(0, 3.4)
    a2.axis("off")
    stats = [("single gaps", "a value below the detection limit", TEAL),
             ("whole blocks", f"accelerometry and PGS together: {both} of {n_rows}", TERRA),
             ("complete cases", f"{complete} of {n_rows} participants", NAVY)]
    for i, (head, body, color) in enumerate(stats):
        y = 3.05 - i * 1.15
        a2.text(0.1, y, head, fontsize=17, fontweight="bold", color=color, va="center")
        a2.text(0.1, y - 0.42, body, fontsize=14, color=NAVY, va="center")

    save(fig, out, "basics_missing.png")
    _strip_figure(out, "basics_missing_strip.png", "Why is it missing?",
                  [("MCAR: chance", 2.2), ("MAR: observed data", 2.7), ("MNAR: the missing value", 3.1)],
                  x0=2.75, gap=0.3)
    return {"rows": n_rows, "both_blocks": both, "complete": complete}


def _four(titles):
    """Four small panels side by side, each with a bold title."""
    fig, axes = plt.subplots(1, 4, figsize=(12.4, 3.9))
    for ax, t in zip(axes, titles):
        panel_title(ax, t)
        ax.set_xticks([])
        ax.set_yticks([])
    fig.subplots_adjust(wspace=0.12)
    return fig, axes


def _caption(ax, text, color=NAVY):
    ax.text(0.5, -0.06, text, transform=ax.transAxes, ha="center", va="top", fontsize=14, color=color,
            linespacing=1.15)


def _levers(out):
    """What each imbalance lever does to the data or to the loss, on one toy sample."""
    rng = np.random.default_rng(5)
    maj = rng.normal([0, 0], [1.0, 1.0], (60, 2))
    mino = rng.normal([1.9, 1.6], [0.45, 0.45], (5, 2))
    fig, axes = _four(["Class weights", "Undersampling", "SMOTE", "Weighted loss"])
    a1, a2, a3, a4 = axes

    a1.scatter(*maj.T, s=26, color=TEAL_LIGHT, lw=0)
    a1.scatter(*mino.T, s=230, color=TERRA, lw=0, alpha=0.9)
    _caption(a1, "each case weighs more\nin the loss")

    keep = rng.random(60) < 0.25
    a2.scatter(*maj[~keep].T, s=26, fc="white", ec=SAND, lw=1.0)
    a2.scatter(*maj[keep].T, s=26, color=TEAL, lw=0)
    a2.scatter(*mino.T, s=60, color=TERRA, lw=0)
    _caption(a2, "drop part of the majority\n(and its information)")

    a3.scatter(*maj.T, s=26, color=TEAL_LIGHT, lw=0)
    order = np.argsort(mino[:, 0])
    for i, j in zip(order[:-1], order[1:]):
        a3.plot(*np.c_[mino[i], mino[j]], color=TERRA_LIGHT, lw=1.4, zorder=1)
        for t in (0.35, 0.7):
            p = mino[i] + t * (mino[j] - mino[i])
            a3.scatter(*p, s=55, fc="white", ec=TERRA, lw=1.6, zorder=3)
    a3.scatter(*mino.T, s=60, color=TERRA, lw=0, zorder=4)
    _caption(a3, "new cases on the line\nbetween real neighbours")

    y = np.random.default_rng(12).lognormal(mean=0.8, sigma=0.55, size=1000)
    a4.hist(y, bins=40, color=TEAL_LIGHT, lw=0)
    grid = np.linspace(0, y.max(), 200)
    relevance = 1 / (1 + np.exp(-2.2 * (grid - np.quantile(y, 0.9))))
    top = a4.get_ylim()[1]
    a4.plot(grid, relevance * top * 0.95, color=TERRA, lw=3)
    a4.text(grid[-1], top * 0.82, "relevance", ha="right", fontsize=13, color=TERRA, fontweight="bold")
    _caption(a4, "tail errors cost more\n(SMOTER, SMOGN resample it)")
    for ax in axes:
        for sp in ax.spines.values():
            sp.set_visible(False)
    save(fig, out, "basics_levers.png")


def _imputers(out):
    """How four common imputers fill the same gaps."""
    rng = np.random.default_rng(8)
    x = rng.uniform(0, 10, 40)
    y = 1.0 + 0.4 * x + rng.normal(0, 0.5, 40)
    gap = np.zeros(40, bool)
    gap[[3, 11, 19, 27, 35]] = True
    fig, axes = _four(["Mean", "Nearest neighbours", "Chained equations", "Missingness flag"])
    a1, a2, a3, a4 = axes

    def observed(ax):
        ax.scatter(x[~gap], y[~gap], s=30, color=TEAL, lw=0, alpha=0.85)
        ax.set_xlim(-0.5, 10.5)
        ax.set_ylim(-0.3, 6.8)

    observed(a1)
    mean = y[~gap].mean()
    a1.axhline(mean, color=SAND, lw=1.4, ls=(0, (4, 3)))
    a1.scatter(x[gap], np.full(gap.sum(), mean), s=70, fc="white", ec=TERRA, lw=2, zorder=3)
    _caption(a1, "every gap gets the same value:\nthe spread shrinks")

    observed(a2)
    target = int(np.flatnonzero(gap)[2])
    near = np.argsort(np.where(gap, np.inf, np.abs(x - x[target])))[:3]
    guess = y[near].mean()
    for k in near:
        a2.plot([x[k], x[target]], [y[k], guess], color=TERRA_LIGHT, lw=1.4, zorder=1)
    a2.scatter(x[near], y[near], s=60, color=TEAL, ec=NAVY, lw=1.2, zorder=3)
    a2.scatter([x[target]], [guess], s=90, fc="white", ec=TERRA, lw=2, zorder=4)
    _caption(a2, "borrow the value of\nsimilar participants")

    observed(a3)
    slope, intercept = np.polyfit(x[~gap], y[~gap], 1)
    a3.plot([0, 10], [intercept, intercept + 10 * slope], color=NAVY, lw=2)
    for m in range(3):
        draw = intercept + slope * x[gap] + np.random.default_rng(30 + m).normal(0, 0.5, gap.sum())
        a3.scatter(x[gap], draw, s=45, fc="white", ec=TERRA, lw=1.4, alpha=0.9, zorder=3)
    _caption(a3, "predict each gap from the rest,\nwith noise, several times (MICE)")

    a4.set_xlim(0, 4)
    a4.set_ylim(0, 6.8)
    heads = [("PGS", 1.0), ("PGS\nmissing", 2.9)]
    for name, cx in heads:
        a4.text(cx, 6.2, name, ha="center", va="center", fontsize=13, fontweight="bold", color=NAVY)
    rows = [0.4, None, -1.1, None, 0.8, 1.6]
    for r, val in enumerate(rows):
        cy = 5.1 - r * 0.85
        miss = val is None
        card(a4, 0.35, cy - 0.33, 1.3, 0.66, face="white" if miss else TEAL_LIGHT, edge=SAND, r=0.06)
        a4.text(1.0, cy, "?" if miss else f"{val:+.1f}", ha="center", va="center", fontsize=13,
                color=TERRA if miss else NAVY, fontweight="bold" if miss else "normal")
        card(a4, 2.25, cy - 0.33, 1.3, 0.66, face=TERRA_LIGHT if miss else SAND_LIGHT, edge=SAND, r=0.06)
        a4.text(2.9, cy, "1" if miss else "0", ha="center", va="center", fontsize=13, color=NAVY)
    _caption(a4, "let the model see the gap\nwhen it is not MCAR")
    for ax in axes:
        for sp in ax.spines.values():
            sp.set_visible(False)
    save(fig, out, "basics_imputers.png")

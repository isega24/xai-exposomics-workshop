"""Block 02, metrics: one toy cohort of 100 participants, 5 of them with the condition."""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve

from .style import GREY, NAVY, SAND, SAND_LIGHT, TEAL, TEAL_LIGHT, TERRA, TERRA_LIGHT, save

# Scores are built band by band so the counts at each threshold are exact and the
# confusion matrix on the slide is the one this data produces at threshold 0.5.
_rng = np.random.default_rng(10)
CASE_SCORES = np.array([0.82, 0.74, 0.55, 0.38, 0.21])
_BANDS = [(0.70, 1.00, 1), (0.50, 0.70, 4), (0.30, 0.50, 10), (0.00, 0.30, 80)]
SCORES = np.concatenate([CASE_SCORES] + [_rng.uniform(lo, hi, n) for lo, hi, n in _BANDS])
N_CASES = len(CASE_SCORES)
N_TOTAL = len(SCORES)
N_NON_CASES = N_TOTAL - N_CASES
IS_CASE = np.concatenate([np.ones(N_CASES, bool), np.zeros(N_NON_CASES, bool)])


def confusion(threshold):
    flagged = SCORES >= threshold
    return (int((flagged & IS_CASE).sum()), int((flagged & ~IS_CASE).sum()),
            int((~flagged & IS_CASE).sum()), int((~flagged & ~IS_CASE).sum()))


def rates(threshold):
    tp, fp, fn, tn = confusion(threshold)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "recall": tp / (tp + fn),
            "precision": tp / (tp + fp), "accuracy": (tp + tn) / N_TOTAL}


def make(out):
    numbers = {"toy": {str(t): rates(t) for t in (0.7, 0.5, 0.3)},
               "cohort": {"n": N_TOTAL, "cases": N_CASES, "non_cases": N_NON_CASES},
               # The trivial rule that always answers "no case": it is right on every
               # participant without the condition and finds none of the cases.
               "trivial": {"accuracy": N_NON_CASES / N_TOTAL, "recall": 0.0}}
    _dots(out)
    _confusion(out)
    _threshold(out)
    numbers["rarity"] = _roc_pr(out)
    numbers["regression"] = _regression(out)
    numbers["simpson"] = _simpson(out)
    return numbers


def _dots(out):
    fig, ax = plt.subplots(figsize=(4.6, 4.9))
    case_cells = np.random.default_rng(10).choice(N_TOTAL, N_CASES, replace=False)
    for i in range(N_TOTAL):
        r, c = divmod(i, 10)
        ax.add_patch(Circle((c, 9 - r), 0.38, color=TERRA if i in case_cells else TEAL_LIGHT, lw=0))
    ax.set_xlim(-0.6, 10.4)
    ax.set_ylim(-1.8, 9.6)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(Circle((0.0, -1.2), 0.3, color=TERRA, lw=0))
    ax.text(0.5, -1.2, f"has the condition ({N_CASES})", va="center", fontsize=13, color=GREY)
    ax.add_patch(Circle((6.0, -1.2), 0.3, color=TEAL_LIGHT, lw=0))
    ax.text(6.5, -1.2, f"does not ({N_NON_CASES})", va="center", fontsize=13, color=GREY)
    save(fig, out, "metrics_dots.png")


def _confusion(out):
    tp, fp, fn, tn = confusion(0.5)
    fig, axes = plt.subplots(1, 3, figsize=(12.2, 4.3))
    cells = {(0, 0): ("TP", tp), (0, 1): ("FN", fn), (1, 0): ("FP", fp), (1, 1): ("TN", tn)}
    panels = [
        ("Recall", "of the true cases,\nhow many did we flag?",
         {(0, 0)}, {(0, 0), (0, 1)}, f"TP / (TP + FN) = {tp} / {tp + fn} = {tp / (tp + fn):.0%}"),
        ("Precision", "of the people flagged,\nhow many are real cases?",
         {(0, 0)}, {(0, 0), (1, 0)}, f"TP / (TP + FP) = {tp} / {tp + fp} = {tp / (tp + fp):.0%}"),
        ("Accuracy", "of everyone,\nhow many did we get right?",
         {(0, 0), (1, 1)}, set(cells), f"(TP + TN) / N = {tp + tn} / {N_TOTAL} = {(tp + tn) / N_TOTAL:.0%}"),
    ]
    for ax, (name, question, numerator, denominator, formula) in zip(axes, panels):
        for (r, c), (label, n) in cells.items():
            strong = (r, c) in numerator
            weak = (r, c) in denominator and not strong
            face = TERRA if strong else (TERRA_LIGHT if weak else SAND_LIGHT)
            ink = "white" if strong else NAVY
            ax.add_patch(Rectangle((c, 1 - r), 0.94, 0.94, color=face, lw=0))
            ax.text(c + 0.47, 1 - r + 0.62, str(n), ha="center", va="center", fontsize=26,
                    fontweight="bold", color=ink)
            ax.text(c + 0.47, 1 - r + 0.26, label, ha="center", va="center", fontsize=12, color=ink)
        ax.set_xlim(-0.55, 2.0)
        ax.set_ylim(-0.95, 2.55)
        ax.axis("off")
        ax.text(0.47, 2.07, "flagged", ha="center", fontsize=12, color=GREY)
        ax.text(1.47, 2.07, "not flagged", ha="center", fontsize=12, color=GREY)
        ax.text(-0.08, 1.47, "has the\ncondition", ha="right", va="center", fontsize=12, color=GREY)
        ax.text(-0.08, 0.47, "does\nnot", ha="right", va="center", fontsize=12, color=GREY)
        ax.text(0.97, 2.55, name, ha="center", fontsize=20, fontweight="bold", color=NAVY)
        ax.text(0.97, -0.28, question, ha="center", va="center", fontsize=13, color=GREY)
        ax.text(0.97, -0.78, formula, ha="center", va="center", fontsize=13, fontweight="bold",
                color=TEAL)
    fig.subplots_adjust(wspace=0.02)
    save(fig, out, "metrics_confusion.png")


def _threshold(out):
    fig, ax = plt.subplots(figsize=(8.4, 4.3))
    jitter = np.random.default_rng(3).uniform(-0.42, 0.42, 100)
    ax.scatter(SCORES[~IS_CASE], jitter[~IS_CASE], s=70, color=TEAL_LIGHT, lw=0, zorder=2)
    ax.scatter(SCORES[IS_CASE], jitter[IS_CASE], s=110, color=TERRA, lw=0, zorder=3)
    for t, tag in ((0.7, "strict"), (0.5, "middle"), (0.3, "lenient")):
        ax.plot([t, t], [-0.6, 0.58], color=NAVY, lw=1.6, ls=(0, (4, 3)), zorder=1)
        ax.text(t, 0.66, f"{tag}\n{t}", ha="center", va="bottom", fontsize=14,
                color=NAVY, fontweight="bold")
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.6, 1.3)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("risk score from the model (higher = more likely to have the condition)", fontsize=14)
    save(fig, out, "metrics_threshold.png")


def _roc_pr(out):
    """ROC and PR curves of one model, with the same operating point marked on both."""
    rng = np.random.default_rng(7)
    n_total, prevalence = 4000, 0.05
    y = (rng.random(n_total) < prevalence).astype(int)
    latent = np.where(y == 1, rng.normal(1.5, 1.0, n_total), rng.normal(0.0, 1.0, n_total))
    fpr, tpr, _ = roc_curve(y, latent)
    prec, rec, _ = precision_recall_curve(y, latent)
    auc, ap = roc_auc_score(y, latent), average_precision_score(y, latent)

    # One operating point: the lowest threshold that still catches half of the cases.
    cut = np.quantile(latent[y == 1], 0.5)
    flagged = latent >= cut
    tp, fp = int((flagged & (y == 1)).sum()), int((flagged & (y == 0)).sum())
    point = {"recall": tp / int(y.sum()), "fpr": fp / int((y == 0).sum()), "precision": tp / (tp + fp),
             "tp": tp, "fp": fp}

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.2, 4.6))
    a1.plot(fpr, tpr, color=TEAL, lw=3)
    a1.plot([0, 1], [0, 1], color=SAND, lw=1.8, ls="--")
    a1.set_title("ROC curve", loc="left", fontsize=17, fontweight="bold")
    a1.set_xlabel("false positive rate: share of non-cases flagged")
    a1.set_ylabel("recall: share of cases caught")
    a1.text(0.97, 0.08, f"AUC = {auc:.2f}", ha="right", fontsize=19, fontweight="bold", color=TEAL)
    a1.scatter([point["fpr"]], [point["recall"]], s=120, color=NAVY, zorder=4)
    a1.text(point["fpr"] + 0.05, point["recall"] - 0.02, f"only {point['fpr']:.0%} of\nnon-cases flagged",
            fontsize=14, color=NAVY, va="top")
    a2.plot(rec, prec, color=TERRA, lw=3)
    a2.axhline(prevalence, color=SAND, lw=1.8, ls="--")
    a2.text(0.98, prevalence + 0.03, "guessing = prevalence (5%)", ha="right", fontsize=13, color=GREY)
    a2.set_title("Precision–recall curve", loc="left", fontsize=17, fontweight="bold")
    a2.set_xlabel("recall: share of cases caught")
    a2.set_ylabel("precision: share of flags that are cases")
    a2.text(0.97, 0.88, f"AP = {ap:.2f}", ha="right", fontsize=19, fontweight="bold", color=TERRA)
    a2.scatter([point["recall"]], [point["precision"]], s=120, color=NAVY, zorder=4)
    a2.text(point["recall"] + 0.04, point["precision"] + 0.06,
            f"same point: {point['fp']} false alarms\nfor {point['tp']} cases", fontsize=14, color=NAVY)
    for a in (a1, a2):
        a.set_xlim(0, 1)
        a.set_ylim(0, 1.02)
    fig.subplots_adjust(wspace=0.3)
    save(fig, out, "metrics_roc_pr.png")
    return {"prevalence": prevalence, "auc": auc, "ap": ap, "point": point}


def _regression(out):
    rng = np.random.default_rng(21)
    n = 600
    truth = rng.lognormal(mean=0.8, sigma=0.55, size=n)
    pred = np.clip(truth.mean() + 0.55 * (truth - truth.mean()) + rng.normal(0, 0.28, n), 0.2, None)
    err = np.abs(truth - pred)
    top_share = 0.1
    top = truth >= np.quantile(truth, 1 - top_share)
    mae_all, mae_top = float(err.mean()), float(err[top].mean())

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.2, 4.5), gridspec_kw={"width_ratios": [1.6, 1]})
    a1.scatter(truth[~top], pred[~top], s=22, color=TEAL_LIGHT, lw=0)
    a1.scatter(truth[top], pred[top], s=34, color=TERRA, lw=0)
    lim = max(truth.max(), pred.max()) * 1.03
    a1.plot([0, lim], [0, lim], color=NAVY, lw=1.5, ls="--")
    a1.text(lim * 0.80, lim * 0.90, "perfect prediction", ha="right", fontsize=13, color=NAVY)
    a1.set_xlim(0, lim)
    a1.set_ylim(0, lim)
    a1.set_xlabel("observed value (e.g. HOMA-IR)")
    a1.set_ylabel("predicted value")
    a1.set_title("Predictions shrink toward the mean", loc="left", fontsize=17, fontweight="bold")
    bars = a2.bar(["all\nparticipants", f"top {top_share:.0%}\nof HOMA-IR"], [mae_all, mae_top],
                  color=[TEAL, TERRA], width=0.55)
    for b, val in zip(bars, (mae_all, mae_top)):
        a2.text(b.get_x() + b.get_width() / 2, val + 0.04, f"{val:.2f}", ha="center", fontsize=19,
                fontweight="bold", color=NAVY)
    a2.set_ylim(0, mae_top * 1.25)
    a2.set_yticks([])
    a2.spines["left"].set_visible(False)
    a2.set_title("Mean absolute error", loc="left", fontsize=17, fontweight="bold")
    fig.subplots_adjust(wspace=0.18)
    save(fig, out, "metrics_regression.png")
    return {"mae_all": mae_all, "mae_top": mae_top, "top_share": top_share}


def _simpson(out):
    """Simpson's paradox: two cohorts, the same exposure, opposite trends pooled and apart."""
    rng = np.random.default_rng(31)
    groups = [("cohort A", 2.0, 2.0, TEAL), ("cohort B", 6.0, 6.5, TERRA)]
    xs, ys = [], []
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.2, 4.4), sharey=True)
    slopes = {}
    for name, cx, cy, color in groups:
        x = rng.normal(cx, 1.0, 80)
        y = cy - 0.6 * (x - cx) + rng.normal(0, 0.45, 80)
        xs.append(x)
        ys.append(y)
        a1.scatter(x, y, s=24, color=SAND, lw=0)
        a2.scatter(x, y, s=24, color=color, lw=0, alpha=0.8)
        slope, intercept = np.polyfit(x, y, 1)
        slopes[name] = float(slope)
        grid = np.linspace(x.min(), x.max(), 2)
        a2.plot(grid, intercept + slope * grid, color=color, lw=3)
        a2.text(grid[1] + 0.2, intercept + slope * grid[1], name, fontsize=14, fontweight="bold", color=color,
                va="center")
    x, y = np.concatenate(xs), np.concatenate(ys)
    slope, intercept = np.polyfit(x, y, 1)
    slopes["pooled"] = float(slope)
    grid = np.linspace(x.min(), x.max(), 2)
    a1.plot(grid, intercept + slope * grid, color=NAVY, lw=3)
    a1.set_title("Pooled: exposure looks harmful", loc="left", fontsize=17, fontweight="bold")
    a2.set_title("Apart: it looks protective in both", loc="left", fontsize=17, fontweight="bold")
    for a in (a1, a2):
        a.set_xlabel("exposure")
        a.set_xticks([])
        a.set_yticks([])
    a1.set_ylabel("HOMA-IR")
    fig.subplots_adjust(wspace=0.08)
    save(fig, out, "metrics_simpson.png")
    return slopes

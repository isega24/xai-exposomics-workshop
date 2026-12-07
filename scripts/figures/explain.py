"""Block 03, explainability: why we explain, and how to place any method."""
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from . import toy
from .style import GREY, NAVY, SAND, SAND_LIGHT, TEAL, TERRA, arrow, card, save


# The models along the white-to-black spectrum, at their x position on the canvas (inches).
MODELS = [("rule list", 0.8), ("linear model", 2.2), ("small tree", 3.7), ("random forest", 6.4),
          ("boosting", 8.2), ("deep network", 10.2)]
SPECTRUM = (11.6, 2.5)                    # canvas size of explain_spectrum.png, in inches
NAME_Y = 1.75                             # baseline height of the model names on that canvas


def make(out):
    _bridge(out)
    _why(out)
    _spectrum(out)
    _model_examples(out)
    _families(out)
    _map(out)
    return {}


def _canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def person(ax, cx, cy, scale=1.0, color=NAVY):
    ax.add_patch(Circle((cx, cy + 0.42 * scale), 0.24 * scale, color=color, lw=0))
    ax.add_patch(FancyBboxPatch((cx - 0.38 * scale, cy - 0.42 * scale), 0.76 * scale, 0.62 * scale,
                                boxstyle=f"round,pad=0,rounding_size={0.3 * scale}", fc=color, lw=0))


def _bridge(out):
    """From block 02 to block 03: what a metric answers, and what it cannot."""
    fig, ax = _canvas(12.0, 4.4)
    cols = [("A metric tells you", TEAL, ["how often the model is right", "where it fails: rare cases, the tail",
                                          "which model scores higher"]),
            ("It cannot tell you", TERRA, ["what the model learned", "whether it leans on a proxy",
                                           "why it flagged this participant"])]
    for i, (head, color, lines) in enumerate(cols):
        x = 0.2 + i * 4.6
        card(ax, x, 0.3, 4.3, 3.8, face=SAND_LIGHT if i == 0 else "#F7EFEA", edge=SAND)
        ax.text(x + 0.3, 3.6, head, fontsize=19, fontweight="bold", color=color, va="center")
        for k, line in enumerate(lines):
            y = 2.75 - k * 0.85
            ax.add_patch(Circle((x + 0.42, y), 0.09, color=color, lw=0))
            ax.text(x + 0.7, y, line, fontsize=15, color=NAVY, va="center")
    arrow(ax, (9.15, 2.2), (9.85, 2.2), color=NAVY, lw=2.6, scale=24)
    card(ax, 9.95, 1.3, 1.95, 1.8, face=NAVY, edge=NAVY)
    ax.text(10.92, 2.45, "XAI", ha="center", va="center", fontsize=30, fontweight="bold", color="white")
    ax.text(10.92, 1.75, "opens the box", ha="center", va="center", fontsize=13, color="white")
    save(fig, out, "explain_bridge.png")


def _why(out):
    fig, ax = _canvas(12.4, 4.6)
    card(ax, 0.1, 0.55, 3.1, 3.5, face=SAND_LIGHT, edge=SAND)
    person(ax, 1.65, 3.25, scale=0.9, color=TERRA)
    ax.text(1.65, 2.3, "Participant X", ha="center", fontsize=17, fontweight="bold", color=NAVY)
    ax.text(1.65, 1.45, "32%", ha="center", fontsize=40, fontweight="bold", color=TERRA)
    ax.text(1.65, 0.85, "predicted risk (average 5%)", ha="center", fontsize=12, color=GREY)
    asks = [("Regulator", "Which exposures drove this prediction?", "SHAP, LIME", "local attribution"),
            ("Cohort scientist", "A real signal, or a proxy for age or batch?", "permutation, PDP",
             "global importance, effect"),
            ("Clinician", "What could this person change?", "counterfactuals", "the smallest change")]
    for i, (who, question, method, kind) in enumerate(asks):
        y = 3.35 - i * 1.35
        card(ax, 3.85, y - 0.5, 5.55, 1.0, face="white", edge=SAND, lw=1.4)
        person(ax, 4.35, y - 0.02, scale=0.55, color=TEAL)
        ax.text(4.85, y + 0.2, who, fontsize=13, fontweight="bold", color=TEAL, va="center")
        ax.text(4.85, y - 0.18, question, fontsize=15, color=NAVY, va="center")
        arrow(ax, (3.8, y), (3.25, 2.3 + (1 - i) * 0.55), color=SAND, lw=1.8, scale=16)
        arrow(ax, (9.45, y), (9.85, y), color=TERRA, lw=2.0, scale=16)
        card(ax, 9.9, y - 0.5, 2.4, 1.0, face="#F7EFEA", edge=TERRA, lw=1.4)
        ax.text(11.1, y + 0.17, method, ha="center", va="center", fontsize=15, fontweight="bold", color=TERRA)
        ax.text(11.1, y - 0.2, kind, ha="center", va="center", fontsize=12, color=GREY)
    save(fig, out, "explain_why.png")


def _spectrum(out):
    """The spectrum with the model names; the deck bolds one name per click on top of it."""
    w, h = SPECTRUM
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    grad = np.linspace(0, 1, 256)[None, :]
    ax.imshow(grad, extent=(0.3, 11.3, 1.0, 1.3), aspect="auto", zorder=1,
              cmap=matplotlib.colors.LinearSegmentedColormap.from_list("g", [TEAL, SAND, TERRA]))
    for name, x in MODELS:
        ax.plot([x, x], [1.3, 1.6], color=NAVY, lw=1.6)
        ax.text(x, NAME_Y, name, ha="center", va="baseline", fontsize=15, color=NAVY)
    ax.text(0.3, 0.45, "readable by design", fontsize=16, color=TEAL, fontweight="bold")
    ax.text(11.3, 0.45, "needs an explainer", fontsize=16, color=TERRA, fontweight="bold", ha="right")
    arrow(ax, (3.4, 0.53), (8.2, 0.53), color=SAND, lw=2.0, style="<|-|>")
    ax.text(5.8, 0.1, "more capacity, less readability", ha="center", fontsize=14, color=GREY)
    save(fig, out, "explain_spectrum.png", tight=False)


def _model_examples(out):
    """One small example per model of the spectrum, revealed one at a time on the slide."""
    def tree(ax, x0, y0, depth, spread, lw=1.6, color=NAVY):
        if depth == 0:
            ax.add_patch(Circle((x0, y0), 0.09, color=TERRA, lw=0))
            return
        for side in (-1, 1):
            x1, y1 = x0 + side * spread, y0 - 0.55
            ax.plot([x0, x1], [y0, y1], color=color, lw=lw)
            tree(ax, x1, y1, depth - 1, spread / 2, lw, color)
        ax.add_patch(Circle((x0, y0), 0.11, color=TEAL, lw=0, zorder=3))

    def rules(ax):
        for k, (txt, c) in enumerate([("IF  PFAS high  AND  fibre low", TERRA), ("THEN  risk 30%", NAVY),
                                      ("ELSE IF  green space low", TERRA), ("THEN  risk 10%   ELSE  3%", NAVY)]):
            ax.text(0.4, 2.2 - k * 0.4, txt, fontsize=15, fontweight="bold", color=c, va="center",
                    family="monospace")
        return "Read top to bottom: the first rule that fires is the answer."

    def linear(ax):
        ax.text(0.4, 1.35, "logit(risk) = −2.9 + 0.8·PFAS − 0.4·fibre", fontsize=17, color=NAVY,
                va="center", fontweight="bold")
        return "One coefficient per exposure: its sign and size are the explanation."

    def small(ax):
        tree(ax, 3.5, 1.9, 2, 1.2)
        ax.text(3.5, 2.15, "PFAS > 1.2 ?", ha="center", fontsize=13, color=NAVY)
        return "Two questions deep: any path can be read aloud."

    def forest(ax):
        for k in range(5):
            tree(ax, 0.95 + k * 1.42, 2.35, 3, 0.34, lw=1.0)
        return "Hundreds of deep trees vote: no single path to read."

    def boost(ax):
        for k in range(4):
            tree(ax, 0.9 + k * 1.65, 1.8, 2, 0.4, lw=1.2)
            if k < 3:
                arrow(ax, (1.55 + k * 1.65, 1.5), (1.95 + k * 1.65, 1.5), color=GREY, lw=1.4, scale=12)
        ax.text(6.95, 1.5, "…", fontsize=22, color=GREY, va="center")
        return "Small trees in a chain, each fixing the last one's errors."

    def network(ax):
        layers = [3, 5, 5, 2]
        pos = [[(1.0 + i * 1.7, 0.75 + (j + 0.5) * 1.5 / n) for j in range(n)] for i, n in enumerate(layers)]
        for a, b in zip(pos[:-1], pos[1:]):
            for p in a:
                for q in b:
                    ax.plot([p[0], q[0]], [p[1], q[1]], color=SAND, lw=0.8, zorder=1)
        for i, layer in enumerate(pos):
            for p in layer:
                ax.add_patch(Circle(p, 0.11, color=TEAL if i in (0, len(pos) - 1) else NAVY, lw=0, zorder=2))
        return "Thousands of weights across layers: no rule to read."

    for (name, _), draw in zip(MODELS, (rules, linear, small, forest, boost, network)):
        fig, ax = _canvas(7.6, 2.5)
        caption = draw(ax)
        ax.text(3.8, 0.2, caption, ha="center", fontsize=15, color=GREY)
        save(fig, out, f"explain_model_{name.replace(' ', '_')}.png")


def _families(out):
    phi, _, _ = toy.shapley()
    fig, ax = _canvas(12.0, 4.7)
    heads = [("By features", "what pushed the prediction?"),
             ("By rules", "which conditions apply?"),
             ("By prototypes", "who does X resemble?")]
    for i, (h, q) in enumerate(heads):
        x = 0.1 + i * 4.0
        card(ax, x, 0.15, 3.7, 4.0)
        ax.text(x + 1.85, 3.8, h, ha="center", fontsize=19, fontweight="bold", color=NAVY)
        ax.text(x + 1.85, 0.5, q, ha="center", fontsize=14, color=GREY)
    # features: the Shapley values of participant X
    for k, (name, val) in enumerate([("PFAS", phi["P"]), ("green space", phi["G"]), ("fibre", phi["F"])]):
        y = 2.85 - k * 0.78
        ax.text(0.55, y, name, fontsize=14, va="center", color=NAVY)
        w = abs(val) * 5.0
        ax.add_patch(Rectangle((2.45 if val > 0 else 2.45 - w, y - 0.22), w, 0.44,
                               fc=TERRA if val > 0 else TEAL, lw=0))
    ax.plot([2.45, 2.45], [1.95, 3.3], color=SAND, lw=1.4)
    # rules
    for k, (txt, c) in enumerate([("IF  PFAS  high", TERRA), ("AND  fibre  low", TERRA), ("THEN  higher risk", NAVY)]):
        y = 2.9 - k * 0.8
        ax.add_patch(FancyBboxPatch((4.35, y - 0.3), 3.2, 0.6, boxstyle="round,pad=0,rounding_size=0.08",
                                    fc="white", ec=c, lw=1.8))
        ax.text(5.95, y, txt, ha="center", va="center", fontsize=14, fontweight="bold", color=c)
    # prototypes: tiny participant profiles (PFAS bar, fibre bar, outcome dot)
    mid = 9.95

    def profile(cx, cy, pf, fb, outcome, is_x=False):
        ax.add_patch(FancyBboxPatch((cx - 0.46, cy - 0.42), 0.92, 0.84, boxstyle="round,pad=0,rounding_size=0.08",
                                    fc="white", ec=TERRA if is_x else SAND, lw=2.4 if is_x else 1.4, zorder=3))
        ax.add_patch(Rectangle((cx - 0.3, cy - 0.3), 0.19, 0.55 * pf, fc=TERRA, lw=0, zorder=4))
        ax.add_patch(Rectangle((cx + 0.0, cy - 0.3), 0.19, 0.55 * fb, fc=TEAL, lw=0, zorder=4))
        if outcome is not None:
            ax.scatter([cx + 0.28], [cy + 0.2], s=70, fc=TERRA if outcome else "white",
                       ec=TERRA if outcome else TEAL, lw=1.6, zorder=5)

    protos = [(mid - 1.05, 2.2, 0.95, 0.2, True), (mid, 2.05, 0.8, 0.35, True), (mid + 1.05, 2.2, 0.85, 0.3, False)]
    for cx, cy, *_ in protos:
        ax.plot([mid, cx], [2.85, cy + 0.42], color=SAND, lw=1.6, zorder=1)
    profile(mid, 3.15, 0.9, 0.25, None, is_x=True)
    ax.text(mid + 0.6, 3.15, "X", fontsize=15, fontweight="bold", color=TERRA, va="center")
    for cx, cy, pf, fb, hit in protos:
        profile(cx, cy, pf, fb, hit)
    ax.text(mid, 1.2, "2 of the 3 closest\nhave the condition", ha="center", va="center", fontsize=14, color=NAVY)
    save(fig, out, "explain_families.png")


def _map(out):
    fig, ax = _canvas(11.0, 4.7)
    for j, h in enumerate(("Global", "Local")):
        ax.text(4.85 + j * 3.9, 4.45, h, ha="center", fontsize=19, fontweight="bold", color=NAVY)
    ax.text(4.85, 4.15, "the whole cohort", ha="center", fontsize=13, color=GREY)
    ax.text(8.75, 4.15, "one participant", ha="center", fontsize=13, color=GREY)
    for i, (h, sub) in enumerate((("Intrinsic", "readable by design"), ("Post-hoc", "added on top"))):
        ax.text(1.5, 3.2 - i * 1.95, h, ha="center", va="center", fontsize=17, fontweight="bold", color=NAVY)
        ax.text(1.5, 2.8 - i * 1.95, sub, ha="center", va="center", fontsize=13, color=GREY)
    chips = {(0, 0): ["linear coefficients", "small trees", "rule lists"],
             (0, 1): ["tree path", "nearest cases"],
             (1, 0): ["permutation", "PDP / ALE", "global SHAP"],
             (1, 1): ["LIME", "local SHAP", "ICE", "counterfactuals"]}
    for (r, c), names in chips.items():
        x0, y0 = 3.05 + c * 3.9, 3.95 - r * 1.95 - 1.8
        card(ax, x0, y0, 3.6, 1.75, face=SAND_LIGHT if r == 0 else "#F7EFEA", edge=SAND)
        for k, nm in enumerate(names):
            ax.text(x0 + 0.3, y0 + 1.47 - k * 0.38, nm, fontsize=15, color=NAVY, va="center")
    save(fig, out, "explain_map.png")

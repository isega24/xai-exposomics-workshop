"""Shared look for every deck figure: the deck palette, the font and small drawing helpers."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

# Deck palette (slides/template.pptx).
NAVY, TEAL, TERRA, SAND, GREY = "#192F44", "#497B77", "#C4674C", "#D3C7B5", "#5B6C7C"
TEAL_LIGHT, TERRA_LIGHT, SAND_LIGHT = "#BCD0CD", "#EBC9BF", "#F1ECE3"

# The deck uses Aptos; Carlito is the metric-compatible fallback installed on Linux.
_available = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((f for f in ("Aptos", "Carlito", "DejaVu Sans") if f in _available), "DejaVu Sans")
plt.rcParams.update({
    "font.family": FONT, "font.size": 14, "text.color": NAVY, "axes.labelcolor": GREY,
    "xtick.color": GREY, "ytick.color": GREY, "axes.edgecolor": SAND,
    "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 100,
})


def save(fig, out, name, tight=True):
    """Write a figure at 200 dpi. tight=False keeps the canvas size, so the deck can place
    shapes on top of known data coordinates (drawn in inches on a _canvas)."""
    fig.savefig(out / name, dpi=200, facecolor="white", bbox_inches="tight" if tight else None,
                pad_inches=0.05)
    plt.close(fig)


def card(ax, x, y, w, h, face=SAND_LIGHT, edge=SAND, lw=1.2, r=0.08, zorder=1):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=face, ec=edge, lw=lw, zorder=zorder))


def arrow(ax, start, end, color=NAVY, lw=2.2, style="-|>", ls="-", scale=20, zorder=2, **kw):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle=style, mutation_scale=scale, lw=lw,
                                 color=color, ls=ls, zorder=zorder, **kw))


def panel_title(ax, s, x=0.0, y=1.04):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=17, fontweight="bold", color=NAVY, va="bottom")


def bare(ax):
    """Hide ticks and spines: for diagrams drawn in data coordinates."""
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)

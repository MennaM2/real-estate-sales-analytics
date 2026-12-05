"""Shared plotting helpers (style, currency formatting, saving)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")                                   # headless / reproducible
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from matplotlib.ticker import FuncFormatter

PRIMARY = "#1f4e79"
ACCENT = "#e07b39"
MUTED = "#9aa5b1"
PALETTE = ["#1f4e79", "#2e86ab", "#e07b39", "#6a994e", "#9b5de5", "#c1121f", "#8d99ae", "#f2a900"]


def set_style() -> None:
    sns.set_theme(style="whitegrid", context="notebook", palette=PALETTE)
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 150, "axes.titlesize": 13, "axes.titleweight": "bold",
        "axes.labelsize": 10.5, "axes.spines.top": False, "axes.spines.right": False,
        "font.family": "DejaVu Sans", "figure.autolayout": False,
    })


def money(x, _=None) -> str:
    """12_345_678 -> $12.3M ; 850_000 -> $850K"""
    ax = abs(x)
    if ax >= 1e9:
        return f"${x/1e9:.1f}B"
    if ax >= 1e6:
        return f"${x/1e6:.1f}M"
    if ax >= 1e3:
        return f"${x/1e3:.0f}K"
    return f"${x:.0f}"


money_fmt = FuncFormatter(money)
int_fmt = FuncFormatter(lambda x, _: f"{x:,.0f}")


def wilson_ci(successes, n, z: float = 1.96):
    """Wilson score interval for a proportion (vectorised)."""
    successes, n = np.asarray(successes, float), np.asarray(n, float)
    p = successes / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return centre - half, centre + half


def save(fig, path: Path, note: str | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if note:
        # place the note just below the tight bounding box so it never overlaps tick labels
        fig.canvas.draw()
        bb = fig.get_tightbbox(fig.canvas.get_renderer())
        fig.text(bb.x0 / fig.get_figwidth(), (bb.y0 - 0.12) / fig.get_figheight(), note,
                 fontsize=8.5, color="#555555", ha="left", va="top", style="italic")
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path

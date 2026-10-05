"""Графіки ітерації 5: політична релевантність і наративи."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from prizma.annotate.core import NARR_UK, NARRATIVES
from prizma.collect.registry import GROUP_UK
from prizma.viz import GREY, _grid, _save
from prizma.viz_sources import GROUP_COLOR, _legend


def wilson(k, n, z=1.645):
    """90 % довірчий інтервал Вілсона для частки k/n (коректний і для малих n та частки 0 чи 1)."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    p = np.where(n > 0, k / np.maximum(n, 1), np.nan)
    d = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / d
    return p, c - h, c + h


def share_by_group(df: pd.DataFrame, col: str, ylabel: str, path=None):
    """Частка постів з ознакою col у кожній групі каналів з 90 % ДІ Вілсона."""
    g = df.groupby("grp")[col].agg(["sum", "size"]).reindex(list(GROUP_COLOR))
    p, lo, hi = wilson(g["sum"], g["size"])
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    x = np.arange(len(g))
    ax.bar(x, 100 * p, color=[GROUP_COLOR[i] for i in g.index], width=0.6)
    ax.errorbar(x, 100 * p, yerr=[100 * (p - lo), 100 * (hi - p)], fmt="none", ecolor="black", capsize=5, lw=1)
    for i, (v, n) in enumerate(zip(p, g["size"])):
        ax.text(i, 100 * hi[i] + 2, f"{100 * v:.0f} %\n(n = {n})", ha="center", fontsize=10)
    ax.set_xticks(x, [GROUP_UK[i] for i in g.index]); ax.set_ylabel(ylabel); ax.set_ylim(0, 118); _grid(ax, "y")
    return _save(fig, path)


def narrative_heatmap(df: pd.DataFrame, path=None):
    """Частка політичних постів з кожним наративом, % (рядки — групи каналів)."""
    pol = df[df["relevant"] == 1]
    t = pol.groupby("grp")[NARRATIVES].mean().reindex(list(GROUP_COLOR)) * 100
    n = pol.groupby("grp").size().reindex(list(GROUP_COLOR))
    fig, ax = plt.subplots(figsize=(10, 3.2))
    im = ax.imshow(t.values, cmap="Oranges", vmin=0, vmax=max(30, t.values.max()), aspect="auto")
    for i in range(t.shape[0]):
        for j in range(t.shape[1]):
            v = t.values[i, j]
            ax.text(j, i, f"{v:.0f}" if v > 0 else "·", ha="center", va="center", fontsize=10,
                    color="white" if v > 20 else "black")
    ax.set_xticks(range(len(NARRATIVES)), [f"{c}\n{NARR_UK[c]}" for c in NARRATIVES], fontsize=8.5, rotation=40, ha="right")
    ax.set_yticks(range(len(t)), [f"{GROUP_UK[g]} (n = {n[g]})" for g in t.index])
    fig.colorbar(im, ax=ax, label="% політичних постів", fraction=0.025)
    return _save(fig, path)


def channel_share(c: pd.DataFrame, path=None):
    """c: title, grp, n_pol, n_narr — частка політичних постів з наративом по каналах з 90 % ДІ."""
    p, lo, hi = wilson(c["n_narr"], c["n_pol"])
    c = c.assign(p=100 * p, lo=100 * lo, hi=100 * hi).sort_values(["p", "grp"])
    fig, ax = plt.subplots(figsize=(8, 0.3 * len(c) + 1))
    y = np.arange(len(c))
    ax.barh(y, c["p"], color=[GROUP_COLOR[g] for g in c["grp"]], height=0.7)
    ax.errorbar(c["p"], y, xerr=[c["p"] - c["lo"], c["hi"] - c["p"]], fmt="none", ecolor="black", lw=0.8, capsize=2)
    ax.set_yticks(y, c["title"]); ax.set_xlim(0, 100)
    ax.set_xlabel("Частка політичних постів, що просувають наратив, % (90 % ДІ Вілсона)"); _grid(ax); _legend(ax)
    return _save(fig, path)


def k1_by_narrative(df: pd.DataFrame, path=None):
    """Розподіл k1 (моделі технік) для постів з наративом і без — окремо для мов."""
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    groups, labels = [], []
    for lang in ["uk", "ru"]:
        for has, name in [(False, "без наративу"), (True, "з наративом")]:
            v = df[(df["lang"] == lang) & (df["has_narr"] == has) & (df["relevant"] == 1)]["k1"]
            groups.append(v.values); labels.append(f"{lang}: {name}\n(n = {len(v)})")
    bp = ax.boxplot(groups, tick_labels=labels, patch_artist=True, widths=0.55, showfliers=False)
    for patch, col in zip(bp["boxes"], [GREY, GROUP_COLOR["official_list"]] * 2):
        patch.set_facecolor(col); patch.set_alpha(0.6)
    for i, v in enumerate(groups):
        ax.scatter(np.random.default_rng(i).normal(i + 1, 0.06, len(v)), v, s=8, color="black", alpha=0.5, zorder=3)
    ax.set_ylabel("$k_1$ — сигнал моделі технік"); _grid(ax, "y")
    return _save(fig, path)


def technique_lift(t: pd.DataFrame, path=None):
    """t: індекс — техніки, стовпці «без наративу», «з наративом» — середні ймовірності."""
    t = t.sort_values("з наративом")
    fig, ax = plt.subplots(figsize=(7.5, 0.4 * len(t) + 1))
    y = np.arange(len(t))
    ax.hlines(y, t["без наративу"], t["з наративом"], color=GREY, lw=2)
    ax.scatter(t["без наративу"], y, color=GREY, s=40, label="без наративу", zorder=3)
    ax.scatter(t["з наративом"], y, color=GROUP_COLOR["official_list"], s=40, label="з наративом", zorder=3)
    ax.set_yticks(y, t.index); ax.set_xlabel("Середня ймовірність техніки (модель M1)")
    ax.legend(frameon=False, loc="lower right"); _grid(ax)
    return _save(fig, path)

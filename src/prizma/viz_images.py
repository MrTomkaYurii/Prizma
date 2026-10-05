"""Графіки ітерації 4 (зображення)."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from prizma.collect.registry import GROUP_UK
from prizma.viz import BLUE, GREY, GRID, ORANGE, _grid, _save
from prizma.viz_sources import GROUP_COLOR

ORDER = ["imi_white", "unlabeled", "official_list"]


def share_by_group(df: pd.DataFrame, col: str, ylabel: str, path=None, pct=True):
    """Частка (або середнє) показника за групами каналів."""
    s = df.groupby("grp")[col].mean().reindex(ORDER) * (100 if pct else 1)
    n = df.groupby("grp")[col].size().reindex(ORDER)
    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.bar([GROUP_UK[g] for g in ORDER], s.values, color=[GROUP_COLOR[g] for g in ORDER], width=0.6)
    for i, (v, k) in enumerate(zip(s.values, n.values)):
        ax.text(i, v * 1.02, f"{v:.1f}{' %' if pct else ''}\n(n = {k})", ha="center", va="bottom", fontsize=11)
    ax.set_ylabel(ylabel); ax.set_ylim(0, s.max() * 1.3); _grid(ax, "y")
    return _save(fig, path)


def borrowing_matrix(nd: pd.DataFrame, grp: dict, path=None):
    """Хто в кого запозичує зображення: рядок — група каналу, що опублікував першим; стовпець — група, що повторила."""
    d = nd[nd["ch_first"] != nd["ch_second"]].assign(g1=lambda x: x["ch_first"].map(grp), g2=lambda x: x["ch_second"].map(grp))
    M = pd.crosstab(d["g1"], d["g2"]).reindex(index=ORDER, columns=ORDER, fill_value=0)
    fig, ax = plt.subplots(figsize=(6.8, 5.2))
    im = ax.imshow(M.values, cmap="Blues")
    for i in range(3):
        for j in range(3):
            v = M.values[i, j]
            ax.text(j, i, str(v), ha="center", va="center", fontsize=14, color="white" if v > M.values.max() * 0.6 else "black")
    ax.set_xticks(range(3)); ax.set_xticklabels([GROUP_UK[g] for g in ORDER], rotation=15)
    ax.set_yticks(range(3)); ax.set_yticklabels([GROUP_UK[g] for g in ORDER])
    ax.set_xlabel("Група каналу, що повторив зображення"); ax.set_ylabel("Група каналу, що опублікував першим")
    ax.spines[:].set_visible(False); fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02, label="Кількість пар")
    return _save(fig, path)


def lag_hist(nd: pd.DataFrame, path=None):
    d = nd[nd["ch_first"] != nd["ch_second"]]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    bins = [0, 0.25, 0.5, 1, 2, 4, 8, 16, 24, 48, 96, 1000]
    cnt, _ = np.histogram(d["lag_hours"], bins=bins)
    labels = ["<15 хв", "15–30 хв", "0,5–1 год", "1–2", "2–4", "4–8", "8–16", "16–24", "1–2 доби", "2–4 доби", ">4 діб"]
    ax.bar(range(len(cnt)), cnt, color=BLUE, width=0.75)
    for i, c in enumerate(cnt):
        ax.text(i, c + 0.2, str(c), ha="center", fontsize=10.5)
    ax.set_xticks(range(len(cnt))); ax.set_xticklabels(labels, rotation=35, ha="right")
    ax.set_ylabel("Кількість пар"); ax.set_xlabel("Затримка між першою і повторною публікацією (год)"); _grid(ax, "y")
    return _save(fig, path)


def k1_ocr_shift(df: pd.DataFrame, path=None):
    """Зміна k1, якщо до тексту поста додати текст, розпізнаний на зображенні (лише зображення з текстом)."""
    d = df[df["has_ocr_text"]]
    fig, ax = plt.subplots(figsize=(6, 5.4))
    for g in ORDER:
        x = d[d.grp == g]
        ax.scatter(x["k1"], x["k1_ocr"], s=26, color=GROUP_COLOR[g], alpha=0.7, edgecolors="black", lw=0.3, label=GROUP_UK[g])
    ax.plot([0, 1], [0, 1], color=GREY, ls="--", lw=1)
    ax.set_xlabel("$k_1$ лише за текстом поста"); ax.set_ylabel("$k_1$ за текстом поста + текстом на зображенні")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.legend(frameon=False, loc="upper left"); ax.grid(True, color=GRID); ax.set_axisbelow(True)
    return _save(fig, path)


def clip_by_group(df: pd.DataFrame, path=None):
    d = df.dropna(subset=["clip_sim"])
    data = [d.loc[d.grp == g, "clip_sim"].values for g in ORDER]
    fig, ax = plt.subplots(figsize=(7, 4.4))
    bp = ax.boxplot(data, widths=0.5, patch_artist=True, showfliers=False, medianprops=dict(color="black", lw=2))
    for patch, g in zip(bp["boxes"], ORDER):
        patch.set_facecolor(GROUP_COLOR[g]); patch.set_alpha(0.55)
    rng = np.random.default_rng(1)
    for i, x in enumerate(data, 1):
        ax.scatter(i + rng.uniform(-0.18, 0.18, len(x)), x, s=8, color="black", alpha=0.4)
        ax.text(i, ax.get_ylim()[1] if False else np.nanmax(np.concatenate(data)) * 1.04, f"медіана {np.median(x):.3f}\nn = {len(x)}",
                ha="center", fontsize=10.5)
    ax.set_xticks([1, 2, 3]); ax.set_xticklabels([GROUP_UK[g] for g in ORDER])
    ax.set_ylabel("Подібність «зображення — підпис» (SigLIP 2)"); _grid(ax, "y")
    return _save(fig, path)

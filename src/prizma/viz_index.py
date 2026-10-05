"""Графіки ітерації 3: індекс SQI, інтервали, згладжування, чутливість до параметрів."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from prizma.collect.registry import GROUP_UK
from prizma.viz import BLUE, GREY, GRID, ORANGE, _grid, _save
from prizma.viz_sources import GROUP_COLOR


def sqi_forest(sq: pd.DataFrame, path=None):
    """SQI кожного каналу з 90 % інтервалом; порожній маркер — недостатньо свіжих даних."""
    s = sq.sort_values("SQI").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8.5, 0.32 * len(s) + 1.4))
    for i, r in s.iterrows():
        c = GROUP_COLOR.get(r["grp"], GREY)
        ax.plot([r["SQI_ci_lo"], r["SQI_ci_hi"]], [i, i], color=c, lw=3, alpha=0.8)
        ax.plot(r["SQI"], i, "o", ms=8, color=c if r["enough_data"] else "white", mec=c, mew=2)
        ax.text(r["SQI_ci_hi"] + 1, i, f"{r['SQI']:.0f}", va="center", fontsize=10)
    ax.set_yticks(range(len(s))); ax.set_yticklabels(s["title"])
    ax.set_xlabel("SQI (0 — найгірша якість, 100 — найкраща) з 90 % інтервалом"); ax.set_xlim(0, 100); _grid(ax)
    ax.legend(handles=[Patch(color=c, label=GROUP_UK[g]) for g, c in GROUP_COLOR.items()] +
              [plt.Line2D([], [], marker="o", color="w", mec="black", label="недостатньо свіжих даних")],
              frameon=False, loc="lower right")
    return _save(fig, path)


def ci_methods(sq: pd.DataFrame, path=None):
    """Ширина інтервалів: «бінарний» бета-інтервал і узгоджений бета-інтервал проти бутстрепу."""
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    wbs = sq["SQI_hi"] - sq["SQI_lo"]
    ax.scatter(wbs, sq["SQI_hi_beta"] - sq["SQI_lo_beta"], marker="^", s=60, color=ORANGE, edgecolors="black",
               label="бета для бінарного сигналу")
    ax.scatter(wbs, sq["SQI_ci_hi"] - sq["SQI_ci_lo"], marker="o", s=60, color=BLUE, edgecolors="black",
               label="узгоджений бета (основний)")
    m = max((sq["SQI_hi_beta"] - sq["SQI_lo_beta"]).max(), (sq["SQI_ci_hi"] - sq["SQI_ci_lo"]).max()) * 1.05
    ax.plot([0, m], [0, m], color=GREY, ls="--", lw=1, label="однакова ширина")
    for _, r in sq[~sq["enough_data"]].iterrows():
        ax.annotate(f"{r['title']} (W = {r['W']:.2f})", (r["SQI_hi"] - r["SQI_lo"], r["SQI_ci_hi"] - r["SQI_ci_lo"]),
                    xytext=(10, -4), textcoords="offset points", fontsize=10)
    ax.set_xlabel("Ширина бутстреп-інтервалу, пунктів SQI"); ax.set_ylabel("Ширина аналітичного інтервалу")
    ax.set_xlim(0, max(wbs.max() * 1.3, 5)); ax.set_ylim(0, m); ax.legend(frameon=False, fontsize=10.5, loc="upper right")
    ax.grid(True, color=GRID); ax.set_axisbelow(True)
    return _save(fig, path)


def shrinkage_real(res: pd.DataFrame, path=None):
    """res: n, rmse_naive і будь-які стовпці rmse_<назва> для варіантів згладжування."""
    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    styles = [("o-", ORANGE), ("^--", GREY), ("s-", BLUE)]  # наївне, бінарна формула, основний метод
    cols = ["rmse_naive"] + [c for c in res.columns if c.startswith("rmse_") and c != "rmse_naive"]
    names = {"rmse_naive": "наївне середнє"}
    for (mk, c), col in zip(styles, cols):
        ax.plot(res["n"], res[col], mk, color=c, lw=2.2, ms=7, label=names.get(col, col.replace("rmse_", "")))
        for _, r in res.iterrows():
            ax.annotate(f"{r[col]:.3f}", (r["n"], r[col]), xytext=(6, 4), textcoords="offset points", fontsize=9, color=c)
    ax.set_xscale("log"); ax.set_xticks(res["n"]); ax.set_xticklabels(res["n"].astype(int))
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlabel("Кількість постів, за якими оцінюється канал"); ax.set_ylabel("Середньоквадратична похибка $\\hat r$")
    ax.legend(frameon=False, loc="upper right", fontsize=11); _grid(ax, "y")
    return _save(fig, path)


def sensitivity_heatmap(tab: pd.DataFrame, title: str, path=None, fmt="{:.3f}", cmap="Blues"):
    fig, ax = plt.subplots(figsize=(7, 3.8))
    im = ax.imshow(tab.values, cmap=cmap, aspect="auto", vmin=np.nanmin(tab.values) - 0.05, vmax=np.nanmax(tab.values))
    for i in range(tab.shape[0]):
        for j in range(tab.shape[1]):
            v = tab.values[i, j]
            ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=11,
                    color="white" if v > np.nanmax(tab.values) - 0.35 * (np.nanmax(tab.values) - np.nanmin(tab.values)) else "black")
    ax.set_xticks(range(tab.shape[1])); ax.set_xticklabels(tab.columns)
    ax.set_yticks(range(tab.shape[0])); ax.set_yticklabels(tab.index)
    ax.set_xlabel(tab.columns.name or ""); ax.set_ylabel(tab.index.name or ""); ax.set_title(title, fontsize=12)
    fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02); ax.spines[:].set_visible(False)
    return _save(fig, path)


def decomposition(dec: pd.DataFrame, titles: dict, tech_names: dict, path=None):
    """Стовпчики: внесок кожної техніки в зниження індексу (рівні ваги технік)."""
    order = dec.sum(1).sort_values().index
    D = dec.loc[order]
    cmap = plt.get_cmap("tab10")
    fig, ax = plt.subplots(figsize=(9.5, 0.32 * len(D) + 1.6))
    left = np.zeros(len(D))
    for j, col in enumerate(D.columns):
        ax.barh(range(len(D)), D[col], left=left, color=cmap(j), label=tech_names[col], height=0.72, edgecolor="white", lw=0.5)
        left += D[col].to_numpy()
    ax.set_yticks(range(len(D))); ax.set_yticklabels([titles.get(c, c) for c in D.index])
    ax.set_xlabel("Внесок технік у «втрату» індексу, пунктів (рівні ваги технік)"); _grid(ax)
    ax.legend(frameon=False, ncol=5, fontsize=9.5, loc="upper center", bbox_to_anchor=(0.45, -0.07))
    return _save(fig, path)

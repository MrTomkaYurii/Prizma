"""Графіки рівня джерел (модуль 2 і далі): реєстр каналів, мовний склад, мережа пересилань, профілі технік."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from prizma.collect.registry import GROUP_UK
from prizma.data.unlp import TECHNIQUES, TECH_UK
from prizma.viz import BLUE, GREEN, GREY, GRID, ORANGE, _grid, _save

GROUP_COLOR = {"imi_white": BLUE, "official_list": ORANGE, "unlabeled": GREY}


def _legend(ax, loc="lower right"):
    ax.legend(handles=[Patch(color=c, label=GROUP_UK[g]) for g, c in GROUP_COLOR.items()], frameon=False, loc=loc)


def subscribers(ch: pd.DataFrame, path=None):
    """ch: handle, title, grp, subscribers."""
    c = ch.sort_values("subscribers")
    fig, ax = plt.subplots(figsize=(8, 0.3 * len(c) + 1))
    ax.barh(c["title"], c["subscribers"], color=[GROUP_COLOR[g] for g in c["grp"]], height=0.7)
    ax.set_xscale("log"); ax.set_xlabel("Кількість підписників (логарифмічна шкала)")
    for i, v in enumerate(c["subscribers"]):
        ax.text(v * 1.08, i, f"{v / 1e3:,.0f} тис.".replace(",", " ") if v >= 1e3 else str(v), va="center", fontsize=9.5)
    ax.set_xlim(right=c["subscribers"].max() * 6); _grid(ax); _legend(ax)
    return _save(fig, path)


def language_share(df: pd.DataFrame, path=None):
    """Частка російськомовних постів у кожному каналі (за пробною вибіркою)."""
    s = df.groupby(["title", "grp"])["lang"].apply(lambda x: (x == "ru").mean() * 100).reset_index(name="ru")
    s = s.sort_values(["grp", "ru"])
    fig, ax = plt.subplots(figsize=(8, 0.3 * len(s) + 1))
    ax.barh(s["title"], s["ru"], color=[GROUP_COLOR[g] for g in s["grp"]], height=0.7)
    for i, v in enumerate(s["ru"]):
        ax.text(v + 1, i, f"{v:.0f} %", va="center", fontsize=9.5)
    ax.set_xlim(0, 112); ax.set_xlabel("Частка російськомовних постів, %"); _grid(ax); _legend(ax, "lower right")
    return _save(fig, path)


def forward_graph(df: pd.DataFrame, titles: dict, path=None, top_sources: int = 25):
    """Дводольна схема пересилань: зліва — джерела, справа — канали реєстру; товщина лінії — кількість пересилань.

    Колір лівого вузла показує групу, якщо джерело саме є каналом реєстру; білий — зовнішнє джерело.
    """
    e = df.dropna(subset=["fwd_from"]).groupby(["fwd_from", "channel"]).size().reset_index(name="w")
    grp = df.drop_duplicates("channel").set_index("channel")["grp"].to_dict()
    if e.empty:
        fig, ax = plt.subplots(figsize=(6, 2)); ax.text(0.5, 0.5, "Пересилань у вибірці немає", ha="center"); ax.axis("off")
        return _save(fig, path)
    src_w = e.groupby("fwd_from")["w"].sum().sort_values(ascending=False).head(top_sources)
    e = e[e["fwd_from"].isin(src_w.index)]
    dst_w = e.groupby("channel")["w"].sum().sort_values(ascending=False)
    srcs, dsts = list(src_w.index), list(dst_w.index)
    h = max(len(srcs), len(dsts))
    ys = {n: 1 - i / max(1, len(srcs) - 1) for i, n in enumerate(srcs)}
    yd = {n: 1 - i / max(1, len(dsts) - 1) for i, n in enumerate(dsts)}
    fig, ax = plt.subplots(figsize=(10, 0.36 * h + 1.5))
    wmax = e["w"].max()
    for _, r in e.iterrows():
        y0, y1 = ys[r["fwd_from"]], yd[r["channel"]]
        xs = np.linspace(0, 1, 50); yy = y0 + (y1 - y0) * (3 * xs ** 2 - 2 * xs ** 3)
        ax.plot(xs, yy, color=GROUP_COLOR.get(grp.get(r["channel"]), GREY), lw=1 + 5 * r["w"] / wmax, alpha=0.65)
    for n, y in ys.items():
        ax.scatter(0, y, s=120, color=GROUP_COLOR.get(grp.get(n), "white"), edgecolors="black", zorder=3)
        ax.text(-0.03, y, f"{titles.get(n, n)} ({src_w[n]})", ha="right", va="center", fontsize=10.5)
    for n, y in yd.items():
        ax.scatter(1, y, s=120, color=GROUP_COLOR.get(grp.get(n), "white"), edgecolors="black", zorder=3)
        ax.text(1.03, y, f"{titles.get(n, n)} ({dst_w[n]})", ha="left", va="center", fontsize=10.5)
    ax.text(0, 1.06, "Звідки переслано", ha="center", fontsize=12, fontweight="bold")
    ax.text(1, 1.06, "Хто переслав", ha="center", fontsize=12, fontweight="bold")
    ax.set_xlim(-0.75, 1.75); ax.set_ylim(-0.05, 1.1); ax.axis("off")
    ax.legend(handles=[Patch(color=c, label=GROUP_UK[g]) for g, c in GROUP_COLOR.items()] +
              [Patch(facecolor="white", edgecolor="black", label="зовнішнє джерело")], frameon=False,
              loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=4)
    return _save(fig, path)


def score_by_group(df: pd.DataFrame, col: str = "k1", path=None):
    groups = ["imi_white", "unlabeled", "official_list"]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    data = [df.loc[df.grp == g, col].values for g in groups]
    bp = ax.boxplot(data, widths=0.5, patch_artist=True, showfliers=False, medianprops=dict(color="black", lw=2))
    for patch, g in zip(bp["boxes"], groups):
        patch.set_facecolor(GROUP_COLOR[g]); patch.set_alpha(0.55)
    rng = np.random.default_rng(1)
    for i, d in enumerate(data, 1):
        ax.scatter(i + rng.uniform(-0.18, 0.18, len(d)), d, s=6, color="black", alpha=0.35)
        ax.text(i, 1.03, f"середнє {d.mean():.2f}\nn = {len(d)}", ha="center", fontsize=10.5)
    ax.set_xticks([1, 2, 3]); ax.set_xticklabels([GROUP_UK[g] for g in groups])
    ax.set_ylabel("$k_1$: макс. калібрована ймовірність техніки"); ax.set_ylim(0, 1.15); _grid(ax, "y")
    return _save(fig, path)


def channel_ranking(c: pd.DataFrame, path=None):
    """c: title, grp, k1 (середнє), ru (частка ру-постів)."""
    c = c.sort_values("k1")
    fig, ax = plt.subplots(figsize=(8.5, 0.3 * len(c) + 1.2))
    ax.barh(c["title"], c["k1"], color=[GROUP_COLOR[g] for g in c["grp"]], height=0.7)
    for i, (v, ru) in enumerate(zip(c["k1"], c["ru"])):
        ax.text(v + 0.006, i, f"{v:.2f}   (рос. {ru * 100:.0f} %)", va="center", fontsize=9.5)
    ax.set_xlim(0, c["k1"].max() + 0.22); ax.set_xlabel("Середнє $k_1$ постів каналу"); _grid(ax); _legend(ax)
    return _save(fig, path)


def language_confound(tab: pd.DataFrame, path=None):
    """tab: рядки — мова (uk/ru), стовпці — групи; значення — середнє k1."""
    groups = [g for g in ["imi_white", "unlabeled", "official_list"] if g in tab.columns]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    x = np.arange(len(tab.index)); w = 0.8 / len(groups)
    for i, g in enumerate(groups):
        vals = tab[g].values
        ax.bar(x + (i - (len(groups) - 1) / 2) * w, vals, w, color=GROUP_COLOR[g], label=GROUP_UK[g])
        for xi, v in zip(x, vals):
            if not np.isnan(v):
                ax.text(xi + (i - (len(groups) - 1) / 2) * w, v + 0.01, f"{v:.2f}", ha="center", fontsize=10)
    ax.set_xticks(x); ax.set_xticklabels({"uk": "українськомовні пости", "ru": "російськомовні пости"}.get(l, l) for l in tab.index)
    ax.set_ylabel("Середнє $k_1$"); ax.set_ylim(0, 0.85); ax.legend(frameon=False, ncol=3, loc="upper left"); _grid(ax, "y")
    return _save(fig, path)


def technique_profile(prof: pd.DataFrame, grp: pd.Series, path=None):
    """prof: рядки — канали (назви), стовпці — техніки; значення — частка постів з технікою."""
    order = grp.sort_values(key=lambda s: s.map({"imi_white": 0, "unlabeled": 1, "official_list": 2})).index
    P = prof.loc[order]
    fig, ax = plt.subplots(figsize=(10, 0.32 * len(P) + 2))
    im = ax.imshow(P.values, cmap="Oranges", vmin=0, vmax=max(0.6, np.nanmax(P.values)), aspect="auto")
    for i in range(P.shape[0]):
        for j in range(P.shape[1]):
            v = P.values[i, j]
            ax.text(j, i, f"{v:.2f}" if v >= 0.005 else "", ha="center", va="center", fontsize=8.5,
                    color="white" if v > 0.45 else "black")
    ax.set_xticks(range(P.shape[1])); ax.set_xticklabels([TECH_UK[t] for t in P.columns], rotation=40, ha="right")
    ax.set_yticks(range(P.shape[0])); ax.set_yticklabels(P.index)
    for lab, g in zip(ax.get_yticklabels(), grp.loc[order]):
        lab.set_color({"imi_white": BLUE, "official_list": ORANGE}.get(g, "black"))
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02, label="Частка постів з технікою")
    ax.spines[:].set_visible(False)
    return _save(fig, path)

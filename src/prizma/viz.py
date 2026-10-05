"""Графіки для ноутбуків і тексту диплома.

Єдиний стиль: шрифт Times New Roman, чорний текст, великий кегль, стримана палітра.
Кожна функція повертає фігуру й (за потреби) зберігає PNG у reports/.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from prizma.data.unlp import TECHNIQUES, TECH_UK

BLUE, ORANGE, GREEN, YELLOW, GREY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#9c9b96"
GRID = "#d9d8d3"


def setup_style():
    plt.rcParams.update({
        "font.family": "Times New Roman", "font.size": 12.5, "text.color": "black",
        "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
        "axes.edgecolor": "black", "axes.spines.top": False, "axes.spines.right": False,
        "figure.dpi": 110, "savefig.dpi": 220, "savefig.bbox": "tight", "savefig.facecolor": "white",
        "mathtext.fontset": "stix",
    })


def _save(fig, path: Path | None):
    if path is not None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path)
    return fig


def _grid(ax, axis="x"):
    getattr(ax, f"{axis}axis").grid(True, color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)


# ---------------- Розвідувальний аналіз ----------------
def techniques_by_lang(train: pd.DataFrame, Y: np.ndarray, path=None):
    """Частка постів з кожною технікою окремо для української й російської мови."""
    df = pd.DataFrame(Y, columns=TECHNIQUES)
    df["lang"] = train["lang"].values
    share = df.groupby("lang")[TECHNIQUES].mean().T * 100
    share = share.loc[share.mean(1).sort_values().index]
    fig, ax = plt.subplots(figsize=(8, 5))
    y = np.arange(len(share)); h = 0.38
    ax.barh(y + h / 2, share["uk"], h, color=BLUE, label="українська")
    ax.barh(y - h / 2, share["ru"], h, color=ORANGE, label="російська")
    for i, (u, r) in enumerate(zip(share["uk"], share["ru"])):
        ax.text(u + 0.5, i + h / 2, f"{u:.1f}", va="center", fontsize=10.5)
        ax.text(r + 0.5, i - h / 2, f"{r:.1f}", va="center", fontsize=10.5)
    ax.set_yticks(y); ax.set_yticklabels([TECH_UK[t] for t in share.index])
    ax.set_xlabel("Частка постів з технікою, %"); ax.legend(frameon=False, loc="lower right"); _grid(ax)
    return _save(fig, path)


def n_techniques_hist(Y: np.ndarray, path=None):
    k = Y.sum(1)
    vals, cnts = np.unique(k, return_counts=True)
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.bar(vals, cnts, color=[GREY if v == 0 else BLUE for v in vals], width=0.7)
    for v, c in zip(vals, cnts):
        ax.text(v, c + 15, f"{c}\n({100 * c / len(k):.1f} %)", ha="center", va="bottom", fontsize=10.5)
    ax.set_xlabel("Кількість технік у пості"); ax.set_ylabel("Кількість постів")
    ax.set_xticks(vals); ax.set_ylim(0, cnts.max() * 1.25); _grid(ax, "y")
    return _save(fig, path)


def cooccurrence(Y: np.ndarray, path=None):
    """Умовна ймовірність P(техніка в стовпці | техніка в рядку): як часто техніки трапляються разом."""
    Y = Y.astype(np.int64)
    C = Y.T @ Y
    P = C / np.maximum(np.diag(C)[:, None], 1)
    order = np.argsort(-np.diag(C))
    P = P[np.ix_(order, order)]
    labels = [TECH_UK[TECHNIQUES[i]] for i in order]
    fig, ax = plt.subplots(figsize=(8.5, 7))
    im = ax.imshow(P, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(P)):
        for j in range(len(P)):
            ax.text(j, i, f"{P[i, j]:.2f}", ha="center", va="center", fontsize=9.5,
                    color="white" if P[i, j] > 0.6 else "black")
    ax.set_xticks(range(len(P))); ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_yticks(range(len(P))); ax.set_yticklabels(labels)
    ax.set_xlabel("…то в пості є й ця техніка"); ax.set_ylabel("Якщо в пості є ця техніка…")
    fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02, label="Умовна ймовірність")
    ax.spines[:].set_visible(False)
    return _save(fig, path)


def length_hist(train: pd.DataFrame, path=None):
    L = train["content"].str.len()
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    bins = np.logspace(np.log10(100), np.log10(L.max() + 1), 35)
    ax.hist(L[train["manipulative"]], bins=bins, color=ORANGE, alpha=0.75, label="маніпулятивні")
    ax.hist(L[~train["manipulative"]], bins=bins, color=BLUE, alpha=0.65, label="без маніпуляцій")
    ax.set_xscale("log"); ax.set_xlabel("Довжина поста, символів (логарифмічна шкала)")
    ax.set_ylabel("Кількість постів"); ax.legend(frameon=False); _grid(ax, "y")
    return _save(fig, path)


# ---------------- Пороги та калібрування ----------------
def threshold_curves(curves: np.ndarray, grid: np.ndarray, th: np.ndarray, path=None):
    fig, axs = plt.subplots(2, 5, figsize=(13, 5.4), sharex=True, sharey=True)
    for j, ax in enumerate(axs.ravel()):
        ax.plot(grid, curves[j], color=BLUE, lw=2)
        ax.axvline(0.5, color=GREY, lw=1, ls="--")
        ax.axvline(th[j], color=ORANGE, lw=1.6)
        ax.set_title(TECH_UK[TECHNIQUES[j]], fontsize=11.5)
        ax.text(th[j] + 0.02, 0.05, f"{th[j]:.2f}", color=ORANGE, fontsize=10.5)
        ax.yaxis.grid(True, color=GRID); ax.set_ylim(0, 1)
    for ax in axs[1]: ax.set_xlabel("Поріг")
    for ax in axs[:, 0]: ax.set_ylabel("F1")
    fig.tight_layout()
    return _save(fig, path)


def reliability(curves: list[tuple[str, pd.DataFrame, float]], path=None):
    """Діаграма надійності для кількох варіантів калібрування: [(назва, крива, ECE), ...]."""
    fig, ax = plt.subplots(figsize=(6, 5.6))
    ax.plot([0, 1], [0, 1], color=GREY, ls="--", lw=1, label="ідеальне калібрування")
    styles = [("o-", ORANGE), ("^-", YELLOW), ("s-", BLUE)]
    for (name, c, e), (m, col) in zip(curves, styles):
        ax.plot(c["mean_pred"], c["frac_pos"], m, color=col, lw=2, ms=6, label=f"{name} (ECE = {e:.3f})")
    ax.set_xlabel("Передбачена ймовірність"); ax.set_ylabel("Реальна частка позитивних")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.legend(frameon=False, fontsize=10.5, loc="upper left")
    ax.grid(True, color=GRID); ax.set_axisbelow(True)
    return _save(fig, path)


# ---------------- Результати ----------------
def per_class_f1(reports: dict[str, pd.DataFrame], path=None):
    """Порівняння F1 за техніками для кількох моделей (reports: назва → таблиця per_class_report)."""
    first = next(iter(reports.values()))
    order = first.sort_values("прикладів")["code"].tolist()
    colors = [BLUE, ORANGE, GREEN, YELLOW]
    fig, ax = plt.subplots(figsize=(8.5, 5.4))
    y = np.arange(len(order)); h = 0.8 / len(reports)
    for i, (name, rep) in enumerate(reports.items()):
        r = rep.set_index("code").loc[order]
        pos = y + (i - (len(reports) - 1) / 2) * h
        ax.barh(pos, r["F1"], h, color=colors[i], label=name)
        for p, v in zip(pos, r["F1"]):
            ax.text(v + 0.008, p, f"{v:.2f}", va="center", fontsize=10)
    ax.set_yticks(y); ax.set_yticklabels([f"{TECH_UK[c]} (n={int(first.set_index('code').loc[c, 'прикладів'])})" for c in order])
    ax.set_xlabel("F1 на тестовій вибірці"); ax.set_xlim(0, 1); ax.legend(frameon=False, loc="lower right"); _grid(ax)
    return _save(fig, path)


LEADERBOARD = [("GA", .49439), ("MolodiAmbitni", .46952), ("CVisBetter_SEU", .45519), ("OpenBabylon", .45265),
               ("KCRL", .43518), ("olehmell", .43460), ("CUET_DuoVation", .43388), ("Moneypulator", .41611),
               ("Affix", .41065), ("mediguards", .40224)]


def leaderboard(ours: dict[str, float], path=None):
    """Наші результати (Private macro-F1) серед 10 найкращих команд UNLP 2025."""
    rows = [(n, v, False) for n, v in LEADERBOARD] + [(n, v, True) for n, v in ours.items()]
    rows.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(8, 0.42 * len(rows) + 1))
    for i, (n, v, mine) in enumerate(rows):
        ax.barh(i, v, color=ORANGE if mine else GREY, height=0.68)
        ax.text(v + 0.003, i, f"{v:.3f}", va="center", fontsize=10.5, fontweight="bold" if mine else "normal")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([n for n, _, m in rows])
    for lab, (_, _, m) in zip(ax.get_yticklabels(), rows):
        if m: lab.set_fontweight("bold")
    lo = min(v for _, v, _ in rows) - 0.03
    ax.set_xlim(lo, max(v for _, v, _ in rows) + 0.03); ax.set_xlabel("macro-F1 (Private)"); _grid(ax)
    return _save(fig, path)


def lang_compare(summaries: dict[str, dict], path=None):
    names = list(summaries)
    fig, ax = plt.subplots(figsize=(4.2 + 1.6 * len(names), 4))
    x = np.arange(len(names)); w = 0.32
    uk = [summaries[n]["test_uk_macro_f1"] for n in names]; ru = [summaries[n]["test_ru_macro_f1"] for n in names]
    ax.bar(x - w / 2, uk, w, color=BLUE, label="українська"); ax.bar(x + w / 2, ru, w, color=ORANGE, label="російська")
    for xi, a, b in zip(x, uk, ru):
        ax.text(xi - w / 2, a + 0.01, f"{a:.3f}", ha="center", fontsize=10.5)
        ax.text(xi + w / 2, b + 0.01, f"{b:.3f}", ha="center", fontsize=10.5)
    ax.set_xticks(x); ax.set_xticklabels(names); ax.set_ylabel("macro-F1 (тест)"); ax.set_ylim(0, max(uk + ru) * 1.35)
    ax.legend(frameon=False, ncol=2, loc="upper center"); _grid(ax, "y")
    return _save(fig, path)


def ci_forest(items: list[tuple[str, float, float, float]], path=None):
    """Точкова оцінка та 90 % бутстреп-інтервал macro-F1 для кількох моделей."""
    fig, ax = plt.subplots(figsize=(7, 0.6 * len(items) + 1.2))
    for i, (n, v, lo, hi) in enumerate(items):
        ax.plot([lo, hi], [i, i], color=BLUE, lw=3); ax.plot(v, i, "o", color=ORANGE, ms=9)
        ax.text(hi + 0.004, i, f"{v:.3f} [{lo:.3f}; {hi:.3f}]", va="center", fontsize=10.5)
    ax.set_yticks(range(len(items))); ax.set_yticklabels([n for n, *_ in items])
    ax.set_xlabel("macro-F1 (Private) з 90 % інтервалом"); _grid(ax)
    xs = [lo for *_, lo, _ in items] + [hi for *_, hi in items]
    ax.set_xlim(min(xs) - 0.02, max(xs) + 0.07); ax.set_ylim(-0.6, len(items) - 0.4)
    return _save(fig, path)


def training_curves(histories: dict, path=None):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    colors = [BLUE, ORANGE, GREEN, YELLOW, GREY]
    for i, (k, h) in enumerate(histories.items()):
        c = colors[i % len(colors)]
        loss = pd.Series(h["loss"]).rolling(20, min_periods=1).mean()
        axs[0].plot(h["step"], loss, color=c, lw=1.6, label=k)
        axs[1].plot(h["epoch"], h["val_macro_f1"], "o-", color=c, lw=2, label=k)
    axs[0].set_xlabel("Крок оптимізації"); axs[0].set_ylabel("Функція втрат (згладжена)")
    axs[1].set_xlabel("Епоха"); axs[1].set_ylabel("macro-F1 на валідації")
    for ax in axs: ax.legend(frameon=False, fontsize=10); ax.grid(True, color=GRID); ax.set_axisbelow(True)
    fig.tight_layout()
    return _save(fig, path)

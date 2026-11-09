"""Рисунок до розділу 3: перевірка моделі збігів «спростоване твердження ↔ пост» (крок 11).
Запуск: python make_figs_factcheck.py

Числа читаються зі звітів (нічого не вводиться вручну):
  • reports/m11_factcheck/match_rule_v2/rule.json — правило й точність за розміткою Claude (500 пар);
  • reports/m11_factcheck/author_agreement_v1/agreement.json — сліпа перевірка автора (50 пар): α, матриця, точність правила.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np

OUT = os.path.dirname(os.path.abspath(__file__))
REP = os.path.join(OUT, "..", "..", "..", "reports", "m11_factcheck")
plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 14, "text.color": "black",
    "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
    "axes.edgecolor": "black", "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 250, "savefig.bbox": "tight", "savefig.facecolor": "white",
})
BASE, NEW = "#9a9893", "#2a78d6"
LAB = ["spread", "debunk", "topic"]
NAMES = {"spread": "повторює", "debunk": "спростовує", "topic": "та сама тема"}


def load(*p):
    with open(os.path.join(REP, *p), encoding="utf-8") as h:
        return json.load(h)


def c(v, nd=2):
    return f"{v:.{nd}f}".replace(".", ",")


def main():
    rule = load("match_rule_v2", "rule.json")
    ag = load("author_agreement_v1", "agreement.json")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [1, 1.15]})

    # (а) точність правила: розмітка Claude (500 пар) і сліпа перевірка автора (пари форми, що проходять правило)
    r = rule["rule"]
    vals = [r["precision"], ag["rule_precision_author"]]
    cis = [r["precision_ci95"], ag["rule_precision_author_ci95"]]
    labels = [f"Розмітка Claude\n({r['n']} збігів правила)", f"Сліпа перевірка автора\n({ag['rule_pairs_in_form']} пар форми)"]
    x = np.arange(2)
    ax1.bar(x, vals, color=[BASE, NEW], width=0.55)
    for i, (v, (lo, hi)) in enumerate(zip(vals, cis)):
        ax1.errorbar(i, v, yerr=[[v - lo], [hi - v]], color="black", capsize=8, lw=1.2)
        ax1.text(i + 0.06, v + 0.02, c(v), ha="left", va="bottom", fontsize=15)
    ax1.set_xticks(x, labels)
    ax1.set_ylim(0, 1.12)
    ax1.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: c(v, 1)))
    ax1.set_ylabel("Точність правила (частка «те саме твердження»)")
    ax1.set_title(f"а) Правило: lex ≥ {c(r['lex'])} і e5 ≥ {c(r['e5'])}", fontsize=15)

    # (б) матриця «Claude × автор» на 50 парах форми
    conf = ag["confusion_claude_rows_author_cols"]
    m = np.array([[conf[a][b] for b in LAB] for a in LAB])
    ax2.imshow(m, cmap="Blues", vmin=0, vmax=m.max() * 1.6)
    for i in range(3):
        for j in range(3):
            ax2.text(j, i, str(m[i, j]), ha="center", va="center", fontsize=17, color="black")
    ax2.set_xticks(range(3), [NAMES[l] for l in LAB])
    ax2.set_yticks(range(3), [NAMES[l] for l in LAB])
    ax2.set_xlabel("Мітка автора")
    ax2.set_ylabel("Мітка Claude")
    for s in ("top", "right"):
        ax2.spines[s].set_visible(True)
    ax2.set_title(f"б) 50 пар: збіг {c(ag['agree_4'])}, α Кріппендорфа {c(ag['alpha_4'])}", fontsize=15)

    fig.tight_layout()
    path = os.path.join(OUT, "fig3_13_factcheck_check.png")
    fig.savefig(path)
    print("Збережено:", path)


if __name__ == "__main__":
    main()

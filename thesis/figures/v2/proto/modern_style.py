"""Прототип сучасного стилю графіків записки v2 (на погодження автора).
Принципи (dataviz): мінімум «чорнила», без рамки, приглушена сітка, прямі підписи замість легенди де можливо,
одна акцентна категорія, тонкі смуги з округленими кінцями, шрифт без засічок (Segoe UI), кегль 11–13 пт у друці
(МВ: написи ≈ кегль тексту), палітра перевірена на дальтонізм (validate_palette.js: PASS).
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
REP = ROOT / "reports"
OUT = Path(__file__).resolve().parent
INK, INK2, MUTE, GRID, SURF = "#1b1b1a", "#52514e", "#a9a8a2", "#e7e6e1", "#ffffff"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 12, "axes.labelsize": 12, "xtick.labelsize": 11.5, "ytick.labelsize": 12,
    "axes.edgecolor": MUTE, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.06, "figure.facecolor": SURF,
})
comma = lambda v, nd=3: f"{v:.{nd}f}".replace(".", ",")

s = pd.read_csv(REP / "m1_text/summary.csv", encoding="utf-8-sig", index_col=0)
aug = json.load(open(REP / "m1_translation/h4_full_eval.json", encoding="utf-8-sig"))["aug"]
ours = [(c, s.loc["test_private_macro_f1", c], s.loc["test_private_ci_lo", c], s.loc["test_private_ci_hi", c])
        for c in ["TF-IDF + LR", "XLM-R-large", "Gemma 2-2B + LoRA"]]
ours.append(("Gemma 2-2B + LoRA + переклади", aug["test_private_macro_f1"], aug["test_private_ci_lo"], aug["test_private_ci_hi"]))
lead = [("1-ше місце UNLP (GA, Gemma 2-27B)", 0.49439), ("2-ге місце UNLP", 0.46952), ("3-тє місце UNLP", 0.45519)]
rows = [(n, v, None, None, False) for n, v in lead] + [(n, v, lo, hi, True) for n, v, lo, hi in ours]
rows.sort(key=lambda r: r[1])

fig, ax = plt.subplots(figsize=(6.5, 3.5))
x0 = 0.36
for y, (n, v, lo, hi, mine) in enumerate(rows):
    col = BLUE if mine else "#c9c8c2"
    ax.add_patch(FancyBboxPatch((x0, y - 0.28), v - x0, 0.56, boxstyle="round,pad=0,rounding_size=0.004",
                                mutation_aspect=12, linewidth=0, facecolor=col))
    if lo is not None:
        ax.plot([lo, hi], [y, y], color=INK, lw=1.2, solid_capstyle="round")
        for e in (lo, hi):
            ax.plot([e, e], [y - 0.12, y + 0.12], color=INK, lw=1.2)
    ax.text((hi or v) + 0.003, y, comma(v), va="center", fontsize=12, color=INK,
            fontweight="semibold" if mine else "normal")
ax.set_yticks(range(len(rows)), [r[0] for r in rows])
for lab, r in zip(ax.get_yticklabels(), rows):
    lab.set_color(INK if r[4] else INK2)
ax.tick_params(axis="y", length=0, pad=6)
ax.set_xlim(x0, 0.52); ax.set_ylim(-0.6, len(rows) - 0.4)
ax.set_xticks([0.36, 0.40, 0.44, 0.48, 0.52])
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v, 2)))
ax.grid(axis="x", color=GRID, lw=0.8); ax.set_axisbelow(True)
ax.set_xlabel("macro-F1 на закритому тесті Private  ·  лінії – 90 % довірчий інтервал власних моделей", labelpad=8)
fig.savefig(OUT / "proto_leaderboard.png")
print("ok")

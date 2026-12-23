"""Рисунок розділу 4 — власні детектори технік на закритому тесті UNLP 2025 (Private) серед лідерів змагання."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403
import pandas as pd  # noqa: E402

s = pd.read_csv(REP / "m1_text/summary.csv", encoding="utf-8-sig", index_col=0)   # src: reports/m1_text/summary.csv
aug = J("m1_translation/h4_full_eval.json")["aug"]                                 # src: reports/m1_translation/h4_full_eval.json
ours = [(c, s.loc["test_private_macro_f1", c], s.loc["test_private_ci_lo", c], s.loc["test_private_ci_hi", c])
        for c in ["TF-IDF + LR", "XLM-R-large", "Gemma 2-2B + LoRA"]]
ours.append(("Gemma + переклади", aug["test_private_macro_f1"], aug["test_private_ci_lo"], aug["test_private_ci_hi"]))
# src: kyslyi2025, Table 4
lead = [("1. GA (UNLP)", 0.49439), ("2. MolodiAmbitni (UNLP)", 0.46952), ("3. CVisBetter_SEU (UNLP)", 0.45519)]
rows = [(n, v, None, None, MUTED) for n, v in lead] + [(n, v, lo, hi, ACCENT) for n, v, lo, hi in ours]
rows.sort(key=lambda r: r[1])
fig, ax = plt.subplots(figsize=(6.5, 3.6))
for y, (n, v, lo, hi, c) in enumerate(rows):
    ax.barh(y, v, color=c, edgecolor=INK)
    if lo is not None:
        ax.errorbar(v, y, xerr=[[v - lo], [hi - v]], color=INK, capsize=3, lw=1)
    ax.text((hi or v) + 0.003, y, comma(v, 3), va="center", fontsize=12)
ax.set_yticks(range(len(rows)), [r[0] for r in rows])
ax.set_xlim(0.36, 0.52)
ax.set_xlabel("macro-F1, Private (90 % ДІ для власних моделей)")
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v, 2)))
ax.grid(axis="x", color=GRID, lw=0.6)
ax.set_axisbelow(True)
save(fig, "4_leaderboard_ours")

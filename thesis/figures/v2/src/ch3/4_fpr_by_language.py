"""Рисунок розділу 4 — частка хибних спрацювань на нейтральних текстах тесту UNLP за мовою, до і після донавчання."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403
import numpy as np  # noqa: E402

h = J("m1_translation/h4_full_eval.json")   # src: reports/m1_translation/h4_full_eval.json
x = np.arange(2)
w = 0.35
fig, ax = plt.subplots(figsize=(5.6, 3.2))
for j, (k, lab, c) in enumerate([("base", "Gemma 2-2B + LoRA", MUTED), ("aug", "+ донавчання на перекладах", ACCENT)]):
    v = [100 * h[k]["test_fpr_neutral"][l] for l in ("uk", "ru")]
    ax.bar(x + (j - 0.5) * w, v, w, color=c, edgecolor=INK, label=lab)
    for xi, vi in zip(x + (j - 0.5) * w, v):
        ax.text(xi, vi + 0.8, comma(vi, 1), ha="center", fontsize=12)
ax.set_xticks(x, ["українська", "російська"])
ax.set_ylabel("FPR нейтральних текстів, %")
ax.legend(fontsize=12)
save(fig, "4_fpr_by_language")

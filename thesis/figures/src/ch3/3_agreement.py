"""Рисунок розділу 3 — згода розмітників (α Кріппендорфа) за полями політичного шару."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403
import numpy as np  # noqa: E402

m = J("m7_political/agreement_v3/metrics.json")["pairs"]   # src: reports/m7_political/agreement_v3/metrics.json
fields = [("relevant", "Політичність"), ("any_narrative", "Є наратив"), ("target_tone_all_actors", "Мішень і тон")]
pairs = [("author~claude", "автор ~ Claude", ACCENT, ""), ("author~qwen3", "автор ~ Qwen3", MUTED, "//"),
         ("claude~qwen3", "Claude ~ Qwen3", "#FFFFFF", "xx")]
x = np.arange(len(fields)); w = 0.26
fig, ax = plt.subplots(figsize=(7.2, 3.6))
for j, (key, lab, col, h) in enumerate(pairs):
    vals = [m[key][f]["alpha"] for f, _ in fields]
    ax.bar(x + (j - 1) * w, vals, w, color=col, edgecolor=INK, hatch=h, label=lab)
    for xi, v in zip(x + (j - 1) * w, vals):
        ax.text(xi, v + (0.02 if v >= 0 else -0.08), comma(v, 2), ha="center", fontsize=9)
ax.axhline(0, color=INK, lw=0.8)
ax.axhline(0.667, color="#FF3B30", lw=1, ls="--")
ax.text(2.45, 0.68, "0,667", color="#FF3B30", fontsize=9)
ax.set_xticks(x, [lab for _, lab in fields])
ax.set_ylabel("α Кріппендорфа")
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v, 1)))
ax.legend(fontsize=9, loc="lower left")
save(fig, "3_agreement")

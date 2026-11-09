"""Рисунок розділу 3 — детектор технік на CPU: швидкість і збіг рішень з еталоном (GPU), bf16 проти int8."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403

q = J("m8_app/quant/quant_eval_v1/metrics.json")["techniques"]   # src: reports/m8_app/quant/quant_eval_v1/metrics.json
rows = [("CPU int8", q["sec_per_text_cpu"], q["agreement_detected"] * 100, q["rss_gb"]),
        ("CPU bf16", q["bf16_cpu_fallback"]["sec_per_text_cpu"], q["bf16_cpu_fallback"]["agreement_detected"] * 100,
         q["bf16_cpu_fallback"]["rss_gb"])]
fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.0))
names = [r[0] for r in rows]
axes[0].barh(names, [r[1] for r in rows], color=[MUTED, ACCENT], edgecolor=INK)
axes[0].set_xlabel("Секунд на текст")
axes[1].barh(names, [r[2] for r in rows], color=[MUTED, ACCENT], edgecolor=INK)
axes[1].set_xlabel("Збіг рішень з еталоном, %")
axes[1].set_xlim(0, 105)
for ax, k in ((axes[0], 1), (axes[1], 2)):
    for y, r in enumerate(rows):
        ax.text(r[k], y, " " + comma(r[k], 2 if k == 1 else 1), va="center", fontsize=10)
    ax.grid(axis="x", color=GRID, lw=0.6)
save(fig, "3_latency")

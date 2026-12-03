"""Рисунок розділу 4 — ефекти групи й мови (регресія (2.28), 90 % кластерний бутстреп) у чотирьох конфігураціях індексу."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403

base = J("m3_sqi_e/sqi_e_v2_lang_balanced/metrics.json")   # src: reports/m3_sqi_e/sqi_e_v2_lang_balanced/metrics.json
aug = J("m3_sqi_e/sqi_e_v3_aug/metrics.json")              # src: reports/m3_sqi_e/sqi_e_v3_aug/metrics.json
conf = [("SQI, базовий детектор", base, "raw"), ("SQI-E, базовий детектор", base, "adjusted"),
        ("SQI, детектор з перекладами", aug, "raw"), ("SQI-E, детектор з перекладами", aug, "adjusted")]
fig, axes = plt.subplots(1, 2, figsize=(6.5, 3.2), sharey=True)
for ax, eff, title in [(axes[0], "group", "Ефект групи (переліки − ІМІ)"), (axes[1], "language", "Ефект мови (ru − uk)")]:
    for y, (lab, d, k) in enumerate(conf):
        e = d[f"H5_{eff}_effect_{k}"]
        ax.errorbar(e["coef"], y, xerr=[[e["coef"] - e["lo"]], [e["hi"] - e["coef"]]], fmt="o", ms=7,
                    color=ACCENT if y == 3 else INK, mec=INK, ecolor=INK, capsize=3)
        ax.text(e["hi"] + 0.01, y, comma(e["coef"], 3), va="center", fontsize=13)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_title(title, fontsize=13)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v, 2)))
    ax.grid(axis="x", color=GRID, lw=0.6)
axes[0].set_yticks(range(len(conf)), [c[0] for c in conf])
axes[0].invert_yaxis()
save(fig, "4_index_effects")

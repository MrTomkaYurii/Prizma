"""Рисунок розділу 4 — SQI-E каналів з 90 % інтервалами (основний запуск sqi_e_v3_aug)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403
import pandas as pd  # noqa: E402

# src: reports/m3_sqi_e/sqi_e_v3_aug/sources.csv
d = pd.read_csv(REP / "m3_sqi_e/sqi_e_v3_aug/sources.csv", encoding="utf-8-sig").sort_values("SQI_E")
fig, ax = plt.subplots(figsize=(6.5, 6.4))
for y, r in enumerate(d.itertuples()):
    ax.errorbar(r.SQI_E, y, xerr=[[r.SQI_E - r.SQI_ci_lo_E], [r.SQI_ci_hi_E - r.SQI_E]], fmt="o", ms=6,
                color=GROUP[r.grp], mec=INK, ecolor=INK, capsize=2, lw=0.8)
ax.set_yticks(range(len(d)), d["channel"], fontsize=11)
ax.set_xlabel("SQI-E (0–100), 90 % інтервал")
for g in ["imi_white", "official_list", "unlabeled"]:
    ax.scatter([], [], color=GROUP[g], edgecolor=INK, label=GROUP_UK[g])
ax.legend(loc="lower right", fontsize=11)
ax.grid(axis="x", color=GRID, lw=0.6)
save(fig, "4_channels_sqi_e")

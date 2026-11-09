"""Рисунок розділу 3 — канали корпусу індексу: кількість постів і частка російської мови за групами."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403
import pandas as pd  # noqa: E402

d = pd.read_csv(REP / "m3_sqi_e/sqi_e_v3_aug/sources.csv", encoding="utf-8-sig")  # src: reports/m3_sqi_e/sqi_e_v3_aug/sources.csv
d = d.sort_values(["grp", "posts"], ascending=[True, False])
fig, ax = plt.subplots(figsize=(8.4, 4.4))
for g, sub in d.groupby("grp"):
    ax.scatter(sub["share_ru"] * 100, sub["posts"], s=60, color=GROUP[g], edgecolor=INK, label=GROUP_UK[g], zorder=3)
ax.set_xlabel("Частка постів російською, %")
ax.set_ylabel("Постів у розрахунку індексу")
ax.grid(color=GRID, lw=0.6)
ax.legend()
save(fig, "3_corpus_channels")

"""Рисунок розділу 4 — зміна рангу каналів від сирого SQI до SQI-E (основний запуск sqi_e_v3_aug)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403
import pandas as pd  # noqa: E402

d = pd.read_csv(REP / "m3_sqi_e/sqi_e_v3_aug/sources.csv", encoding="utf-8-sig")  # src: reports/m3_sqi_e/sqi_e_v3_aug/sources.csv
d["r0"] = d["SQI"].rank(ascending=False)
d["r1"] = d["SQI_E"].rank(ascending=False)
fig, ax = plt.subplots(figsize=(6.0, 6.6))
for r in d.itertuples():
    ax.plot([0, 1], [r.r0, r.r1], color=GROUP[r.grp], lw=1.6 if r.r0 != r.r1 else 0.8, marker="o", mec=INK)
    ax.text(1.04, r.r1, r.channel, va="center", fontsize=8)
ax.set_xticks([0, 1], ["Сирий SQI", "SQI-E"])
ax.set_xlim(-0.1, 1.6)
ax.invert_yaxis()
ax.set_ylabel("Ранг (1 — найвища якість)")
save(fig, "4_rank_slopegraph")

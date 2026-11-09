"""Рисунок розділу 2 — ширина 90 % узгодженого бета-інтервалу залежно від обсягу W і сили згладжування n0.

Аналітичні криві за формулою (2.11): дисперсія σ²_w / (n0 + W), бета-розподіл із середнім r̂ (функція matched_beta_ci,
src/prizma/index/sqi.py). Параметри r̂ і σ²_w — ілюстративні, не з корпусу.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "src"))
from prizma.index.sqi import matched_beta_ci  # noqa: E402

r, var_w = 0.40, 0.06            # ілюстративні значення
W = np.linspace(1, 300, 300)
fig, ax = plt.subplots(figsize=(6.8, 3.8))
for n0, c, ls in [(5, INK, "-"), (20, "#3A9BFF", "--"), (80, "#FF3B30", ":")]:
    width = [100 * np.diff(matched_beta_ci(r, w, n0, var_w, 0.05))[0] for w in W]
    ax.plot(W, width, color=c, ls=ls, lw=1.8, label=f"n₀ = {n0}")
ax.axvline(20, color=MUTED, lw=1, ls="-.")
ax.text(22, ax.get_ylim()[1] * 0.9, "W = 20:\nмежа достатності", fontsize=10, color=INK)
ax.set_xlabel("Ефективний обсяг W (сума ваг постів)")
ax.set_ylabel("Ширина 90 % інтервалу, бали SQI")
ax.legend()
ax.grid(color=GRID, lw=0.6)
save(fig, "2_interval_width")

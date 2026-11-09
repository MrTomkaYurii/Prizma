"""Рисунок розділу 4 — граф поширення: lift першої появи й медіанна затримка за групами каналів (diffusion_graph_v2)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403

g = J("m9_graph/diffusion_graph_v2/summary.json")["modes"]["telegram"]["groups"]  # src: reports/m9_graph/diffusion_graph_v2/summary.json
keys = ["imi_white", "unlabeled", "official_list"]
fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.2))
for y, k in enumerate(keys):
    v = g[k]
    lo, hi = v["lift_ci"]
    axes[0].errorbar(v["lift"], y, xerr=[[v["lift"] - lo], [hi - v["lift"]]], fmt="o", ms=8, color=GROUP[k], mec=INK,
                     ecolor=INK, capsize=3)
    axes[0].text(hi + 0.03, y, comma(v["lift"], 2), va="center", fontsize=10)
    lo2, hi2 = v["median_lag_min_ci"]
    axes[1].errorbar(v["median_lag_min"], y, xerr=[[v["median_lag_min"] - lo2], [hi2 - v["median_lag_min"]]], fmt="o",
                     ms=8, color=GROUP[k], mec=INK, ecolor=INK, capsize=3)
axes[0].axvline(1, color=INK, lw=0.8, ls="--")
axes[0].set_yticks(range(3), [GROUP_UK[k] for k in keys])
axes[1].set_yticks(range(3), [""] * 3)
axes[0].set_xlabel("Lift «першим у каскаді»")
axes[1].set_xlabel("Медіанна затримка, хв")
for ax in axes:
    ax.grid(axis="x", color=GRID, lw=0.6)
save(fig, "4_diffusion_lift")

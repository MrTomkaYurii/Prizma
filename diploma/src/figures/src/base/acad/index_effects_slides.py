"""Рисунок «ефекти групи й мови» для слайда 19 презентації: ті самі числа, що й у 4_index_effects (charts.py),
але рядки підписано простими словами (вимога автора 12.11.2026: «SQI, з перекладами» на слайді незрозуміло).
Числа — зі звітів reports/m3_sqi_e/sqi_e_v2_lang_balanced і sqi_e_v3_aug.
Запуск: PRIZMA_FIG_THEME=slides python index_effects_slides.py → diploma/src/figures/slides/4_index_effects_plain.png"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _acad import *  # noqa: E402,F403

base = J("m3_sqi_e/sqi_e_v2_lang_balanced/metrics.json")
aug = J("m3_sqi_e/sqi_e_v3_aug/metrics.json")
conf = [("1. без поправок (SQI)", base, "raw"), ("2. лише поправка на подію", base, "adjusted"),
        ("3. лише корекція мови", aug, "raw"), ("4. обидві поправки (SQI-E)", aug, "adjusted")]
fig, axes = plt.subplots(1, 2, figsize=(16.5 * CM, 5.6 * CM), sharey=True)
for ax, eff, title in [(axes[0], "group", "а) ефект групи"),
                       (axes[1], "language", "б) ефект мови")]:
    for y, (lab, d, k) in enumerate(conf):
        e = d[f"H5_{eff}_effect_{k}"]
        ax.errorbar(e["coef"], y, xerr=[[e["coef"] - e["lo"]], [e["hi"] - e["coef"]]], fmt="o", ms=4.5,
                    mfc=ACC if y == 3 else "white", mec=INK, ecolor=INK, elinewidth=0.7, capsize=2.5, capthick=0.7)
        ax.text(e["hi"] + 0.008, y, comma(e["coef"]), va="center", fontsize=10)
    ax.axvline(0, color=INK, lw=0.6)
    ax.text(0.5, -0.27, title, transform=ax.transAxes, ha="center", fontsize=10.5, style="italic")
    fmt_comma(ax, "x")
    axes_style(ax)
axes[0].set_yticks(range(len(conf)), [c[0] for c in conf])
axes[0].tick_params(axis="y", length=0)
axes[0].invert_yaxis()
axes[0].set_xlim(-0.02, 0.62)
axes[1].set_xlim(-0.02, 0.24)
save(fig, "4_index_effects_plain", chapter="acad")

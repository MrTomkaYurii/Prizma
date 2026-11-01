"""Рисунки розділу 5, підрозділ H3 (діагностика мовного ярлика). Числа — лише зі звітів reports/m1_translation/."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403

import numpy as np  # noqa: E402

# ---- тест перекладу: Δk1 за напрямом і корпусом, два перекладачі
runs = {"NLLB-200": J("m1_translation/translation_v1/metrics.json"),          # src: reports/m1_translation/translation_v1
        "M2M-100": J("m1_translation/translation_m2m_base/metrics.json")}     # src: reports/m1_translation/translation_m2m_base
cells = [("telegram_uk_to_ru", "Telegram\nuk → ru"), ("telegram_ru_to_uk", "Telegram\nru → uk"),
         ("unlp_uk_to_ru", "UNLP\nuk → ru"), ("unlp_ru_to_uk", "UNLP\nru → uk")]
fig, ax = plt.subplots(figsize=(7.2, 3.8))
x = np.arange(len(cells)); w = 0.36
for j, (name, rep) in enumerate(runs.items()):
    m = [rep[c]["mean_delta_k1"] for c, _ in cells]
    lo = [rep[c]["mean_delta_k1"] - rep[c]["ci90"][0] for c, _ in cells]
    hi = [rep[c]["ci90"][1] - rep[c]["mean_delta_k1"] for c, _ in cells]
    ax.bar(x + (j - 0.5) * w, m, w, yerr=[lo, hi], capsize=3, label=name,
           color=[LANG["ru"] if "to_ru" in c else LANG["uk"] for c, _ in cells],
           edgecolor=INK, linewidth=0.8, hatch="" if j == 0 else "//", error_kw=dict(ecolor=INK, lw=0.9))
ax.axhline(0, color=INK, lw=0.9)
ax.set_xticks(x, [lab for _, lab in cells])
ax.set_ylabel("Δk₁ = k₁(переклад) − k₁(оригінал)")
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v)))
from matplotlib.patches import Patch  # noqa: E402
ax.legend(handles=[Patch(facecolor="white", edgecolor=INK, label="NLLB-200"),
                   Patch(facecolor="white", edgecolor=INK, hatch="//", label="M2M-100")], loc="lower left")
save(fig, "05_h3_translation_test")

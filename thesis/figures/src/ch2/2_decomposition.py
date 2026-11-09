"""Рисунок розділу 2 — розклад сирої оцінки двох гіпотетичних джерел (СИНТЕТИЧНА ІЛЮСТРАЦІЯ моделі (2.2), не дані корпусу).

Джерела A і B мають однакову поведінку θ, але B висвітлює «важчі» події (η > 0) і пише російською (λ > 0).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403

# Ілюстративні значення (не з корпусу): θ однакове, складові складу різні
parts = {"Поведінка джерела θ": (0.30, 0.30), "Склад подій η̄": (0.00, 0.06), "Склад мов λ̄": (0.00, 0.09)}
colors = [ACCENT, "#3A9BFF", "#FF3B30"]
hatches = ["", "//", "xx"]
fig, ax = plt.subplots(figsize=(6.4, 3.6))
bottom = [0.0, 0.0]
for (name, vals), c, h in zip(parts.items(), colors, hatches):
    ax.bar(["Джерело A", "Джерело B"], vals, bottom=bottom, color=c, edgecolor=INK, hatch=h, width=0.5, label=name)
    bottom = [b + v for b, v in zip(bottom, vals)]
for x, b in enumerate(bottom):
    ax.text(x, b + 0.01, comma(b, 2), ha="center", fontsize=12)
ax.set_ylabel("Очікувана сира оцінка джерела")
ax.set_ylim(0, 0.52)
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v, 1)))
ax.legend(loc="upper left", fontsize=10)
ax.set_title("Синтетична ілюстрація", fontsize=11)
save(fig, "2_decomposition")

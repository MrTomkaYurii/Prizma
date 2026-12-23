"""Рисунок 1.2 записки v2 (з v1 рис. 1.5; ширина 16,5 см, кегль 13–14 пт) — таблиця лідерів UNLP 2025 (класифікація технік, Private, macro-F1).

Числа — з опублікованої таблиці 4 огляду змагання: Kyslyi et al., 2025 (`kyslyi2025`), с. 109.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403

# src: kyslyi2025, Table 4 (Private leaderboard, Subtask 1: Technique Classification)
teams = [("GA", 0.49439), ("MolodiAmbitni", 0.46952), ("CVisBetter_SEU", 0.45519), ("OpenBabylon", 0.45265),
         ("KCRL", 0.43518), ("olehmell", 0.43460), ("CUET_DuoVation", 0.43388), ("Moneypulator", 0.41611),
         ("Affix", 0.41065), ("mediguards", 0.40224)]
names = [t for t, _ in teams][::-1]
vals = [v for _, v in teams][::-1]
fig, ax = plt.subplots(figsize=(6.5, 4.0))
ax.barh(names, vals, color=[ACCENT if i >= len(vals) - 3 else MUTED for i in range(len(vals))],
        edgecolor=INK, linewidth=0.8)
for y, v in enumerate(vals):
    ax.text(v + 0.002, y, comma(v, 3), va="center", fontsize=13)
ax.set_xlim(0.38, 0.51)
ax.set_xlabel("macro-F1 на закритому тесті (Private)")
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v, 2)))
ax.grid(axis="x", color=GRID, lw=0.6)
ax.set_axisbelow(True)
save(fig, "1_unlp_leaderboard")

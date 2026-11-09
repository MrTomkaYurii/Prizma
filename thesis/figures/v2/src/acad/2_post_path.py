"""Рисунок 2.5 (академічний стиль) — шлях публікації через моделі конвеєра M1–M5 до оцінки джерела.
Точна сітка в сантиметрах (реальний розмір друку 16,5 см), Times New Roman 10–11 пт.
Після побудови скрипт вимірює кожен напис і зупиняється, якщо він виходить за межі свого блока."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _acad import *  # noqa: E402,F403

DARK = "#3a3a3a"
Wc = 16.5
M = 0.3                                   # зовнішнє поле
FW = (Wc - 2 * M - 0.3) / 2               # ширина рамки панелі (зазор 0,3)
FX = [M, M + FW + 0.3]                    # ліві краї рамок
PAD = 0.45                                # відступ блока від рамки
BW = FW - 2 * PAD                         # ширина блока
BH, GAP, TAG = 1.45, 0.55, 1.45           # висота блока, проміжок, комірка мітки
TOPBOX_H, ARROW_H, CAP_H = 0.7, 0.5, 0.55
FH = PAD + 4 * BH + 3 * GAP + PAD
H = M + TOPBOX_H + ARROW_H + FH + CAP_H + M
fig, ax = canvas(Wc, H)

y_top = H - M - TOPBOX_H / 2
yF_top = H - M - TOPBOX_H - ARROW_H
yF_bot = yF_top - FH
ROWS = [yF_top - PAD - BH / 2 - k * (BH + GAP) for k in range(4)]
CX = [fx + FW / 2 for fx in FX]
checks = []                               # (текст-артист, правий край блока)


def model(col, row, tag, name, typ, out, fill="white", edge=INK, lw=LW):
    xc, yc = CX[col], ROWS[row]
    x0, x1 = xc - BW / 2, xc + BW / 2
    box(ax, xc, yc, BW, BH, fill=fill, edge=edge, lw=lw, r=0.05)
    ax.plot([x0 + TAG] * 2, [yc - BH / 2, yc + BH / 2], color=edge, lw=lw * 0.8, zorder=3)
    tc = INK
    if SLIDES and tag in MCOL:  # на слайдах комірка мітки — колір моделі
        from matplotlib.patches import Rectangle
        ax.add_patch(Rectangle((x0, yc - BH / 2), TAG, BH, fc=MCOL[tag], ec="none", zorder=2.5))
        tc = "white"
    ax.text(x0 + TAG / 2, yc, tag, ha="center", va="center", fontsize=11, fontweight="bold", zorder=4, color=tc)
    tx = x0 + TAG + 0.2
    for dy, s, kw in ((0.42, name, dict(fontsize=11)), (0.0, typ, dict(fontsize=10, style="italic", color=DARK)),
                      (-0.42, out, dict(fontsize=10))):
        checks.append((ax.text(tx, yc + dy, s, va="center", zorder=4, **kw), x1 - 0.12))


box(ax, Wc / 2, y_top, Wc - 2 * M, TOPBOX_H, "Публікація: текст (uk або ru), фото, джерело, час публікації",
    fill=LIGHT, r=0.05, size=11)
for fx, xc, cap in zip(FX, CX, ("а) входить в оцінку джерела SQI-E", "б) пояснення для користувача")):
    box(ax, xc, (yF_top + yF_bot) / 2, FW, FH, fill="none", edge=GRAY, lw=0.6, dash=(0, (3, 2)), r=0.0)
    ax.text(xc, yF_bot - CAP_H / 2, cap, ha="center", va="center", fontsize=10.5, style="italic")
    arrow(ax, (xc, y_top - TOPBOX_H / 2), (xc, yF_top))

model(0, 0, "M1", "Gemma 2-2B + LoRA", "класифікатор, 2,6 млрд парам.", r"→ ймовірності 10 технік, $k_1$")
model(0, 1, "M3", "multilingual-e5-base", "бі-енкодер і кластеризація", r"→ подія $e(i)$ та її джерела")
model(0, 2, "Δ", "Поправка на подію", "мовно-збалансована база (2.13)", r"→ сигнал $x^{\mathrm{adj}}$ (2.11)", fill=LIGHT)
model(0, 3, "SQI-E", "Агрегація (2.20)", "емпірико-баєсова модель", "→ оцінка 0–100, інтервал (2.8)",
      fill=ACC_L, edge=ACC, lw=1.0)
model(1, 0, "M2", "XLM-R-large, 550 млн", "токенний класифікатор", "→ фрагменти з технікою")
model(1, 1, "M4", "XLM-R-large", "багатозадачний класифікатор", "→ мішень і тон, наратив")
model(1, 2, "M5", "e5 і XLM-R-large", "бі-енкодер і крос-енкодер", "→ збіг зі спростуванням")
model(1, 3, "Фото", "PDQ і EasyOCR", "без навчання", "→ повтор фото, текст на фото")

# стрілки лівої колонки: вертикальні по центру, обхід M1 → Δ ліворуч; підписи в одному проміжку на одній висоті
xc, x0 = CX[0], CX[0] - BW / 2
for r in (1, 2):
    arrow(ax, (xc, ROWS[r] - BH / 2), (xc, ROWS[r + 1] + BH / 2))
ylab = (ROWS[1] + ROWS[2]) / 2
ax.text(xc + 0.12, ylab, r"$\mu^{\mathrm{bal}}$", fontsize=10.5, va="center")
xe = x0 - PAD / 2
ax.plot([x0, xe, xe], [ROWS[0], ROWS[0], ROWS[2]], color=INK, lw=LW, solid_joinstyle="miter", zorder=1)
arrow(ax, (xe, ROWS[2]), (x0, ROWS[2]))
ax.text(xe + 0.1, ylab - 0.02, r"$f^{+}$", fontsize=10.5, va="center")

# перевірка: жоден напис не виходить за правий край блока
fig.canvas.draw()
inv = ax.transData.inverted()
bad = [(t.get_text(), round(inv.transform(t.get_window_extent())[1][0] - lim, 2)) for t, lim in checks
       if inv.transform(t.get_window_extent())[1][0] > lim]
if bad:
    sys.exit(f"виходять за межі блока (см): {bad}")
save(fig, "2_post_path", chapter="acad")

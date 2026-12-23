"""Рис. 1 тез ПІКТ-2026: конвеєр від поста до оцінки джерела (ширина тексту 16,4 см).

Запуск з кореня репозиторію:  C:\\prizma\\.venv\\Scripts\\python.exe publications/pikt2026/src/make_fig_pipeline.py
Номери в дужках — формули тез (1)–(3).
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402

CM = 1 / 2.54
W, H = 16.4, 2.56
FS = 8.5
LEAD = 0.315                                            # міжрядковий крок, см

INK = "#111111"
DATA, MODEL, METHOD = "#E8F3FF", "#F2F2F0", "#FFF7CC"   # заливки зі спільної палітри монографії

plt.rcParams.update({"font.family": "Times New Roman", "font.size": FS, "text.color": INK,
                     "mathtext.fontset": "custom", "mathtext.rm": "Times New Roman",
                     "mathtext.it": "Times New Roman:italic", "mathtext.bf": "Times New Roman:bold"})

fig = plt.figure(figsize=(W * CM, H * CM))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")


def box(x, y, w, h, lines, fc, strong=False):
    """lines[0] — заголовок (жирний), решта — по одному рядку, блок центровано по висоті."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.08", fc=fc, ec=INK,
                                lw=1.3 if strong else 0.7, zorder=2))
    top = y + h / 2 + LEAD * (len(lines) - 1) / 2
    for i, t in enumerate(lines):
        ax.text(x + w / 2, top - i * LEAD, t, ha="center", va="center", zorder=3, fontweight="bold" if i == 0 else "normal")


def arrow(p0, p1):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=7, lw=0.85, color=INK, zorder=4, shrinkA=0, shrinkB=0))


BH, GAP = 0.72, 0.12
Y_C, Y_B, Y_A = 0.08, 0.08 + BH + GAP, 0.08 + 2 * (BH + GAP)
M = BH / 2
X_IN, W_IN = 0.06, 1.8
X2, W2 = 2.24, 3.9
X3, W3 = 6.52, 2.9
X4, W4 = 9.8, 3.0
X5, W5 = 13.18, 3.16

box(X_IN, Y_C, W_IN, H - 0.16, ["Вхід", "пост Telegram", "(uk, ru)"], DATA)

box(X2, Y_A, W2, BH, ["Фрагменти", "XLM-R-large"], MODEL, strong=True)
box(X5, Y_A, W5, BH, ["Докази в тексті", "підсвічені фрагменти"], DATA)

box(X2, Y_B, W2, BH, ["Детектор 10 технік", "Gemma 2-2B + LoRA"], MODEL, strong=True)
box(X3, Y_B, W3, BH, ["Калібрування", "Платт, пороги (1)"], MODEL)
box(X5, Y_B, W5, BH, ["Техніки поста", "імовірності й рішення"], DATA)

box(X2, Y_C, W2, BH, ["Події", "ембедінги e5, кластеризація"], MODEL)
box(X3, Y_C, W3, BH, ["Поправка на подію", "надлишок $r_i$ (2)"], METHOD, strong=True)
box(X4, Y_C, W4, BH, ["Оцінка джерела", "бета-модель (3)"], METHOD, strong=True)
box(X5, Y_C, W5, BH, ["Надійність джерела", "SQI-E, інтервал 90 %"], DATA)

for y in (Y_A, Y_B, Y_C):
    arrow((X_IN + W_IN, y + M), (X2, y + M))
arrow((X2 + W2, Y_A + M), (X5, Y_A + M))
arrow((X2 + W2, Y_B + M), (X3, Y_B + M))
arrow((X3 + W3, Y_B + M), (X5, Y_B + M))
arrow((X3 + W3 / 2, Y_B), (X3 + W3 / 2, Y_C + BH))
arrow((X2 + W2, Y_C + M), (X3, Y_C + M))
arrow((X3 + W3, Y_C + M), (X4, Y_C + M))
arrow((X4 + W4, Y_C + M), (X5, Y_C + M))

out = Path(__file__).resolve().parent
fig.savefig(out / "fig1_pipeline.png", dpi=1200, facecolor="white")
Image.open(out / "fig1_pipeline.png").convert("RGB").save(out / "fig1_pipeline.png", dpi=(1200, 1200), optimize=True)   # без прозорості
fig.savefig(out / "fig1_pipeline.svg")
print("ok")

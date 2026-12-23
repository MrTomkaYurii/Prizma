"""Академічний стиль рисунків записки v2 (рівень рецензованих журналів).

Принципи:
- рисунок малюється в РЕАЛЬНОМУ розмірі друку (ширина 16,5 см), тому кегль і товщина ліній точні;
- шрифт – Times New Roman (як текст записки), 11 пт у підписах, 10 пт у дрібних позначках;
- лінії 0,6–0,8 пт, чорні; заливки – білі або світло-сірі, один стриманий акцентний колір;
- без тіней, градієнтів, емодзі й декоративних елементів; вирівнювання по сітці;
- вихід: PNG 600 dpi (рішення автора 09.11.2026: лише PNG).
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

CM = 1 / 2.54
W = 16.5 * CM  # ширина текстового поля
# Тема рисунків (PRIZMA_FIG_THEME):
#   color  — академічна кольорова версія для репозиторію / кольорового друку (diploma/src/figures/acad_color)
#   gray   — ідеальна чорно-біла (сіра) версія для ч/б друку (diploma/src/figures/acad_gray)
#   slides — кольорові рисунки слайдів презентації, шрифт Calibri (diploma/src/figures/slides)
import os  # noqa: E402

THEME = os.environ.get("PRIZMA_FIG_THEME", "color").lower()
SLIDES = THEME == "slides"
GRAY_MODE = THEME == "gray"

if GRAY_MODE:
    INK = "#000000"
    DARK = "#333333"
    GRAY = "#6e6e6e"
    LIGHT = "#f1f1f1"
    MID = "#d2d2d2"
    ACC = "#2b2b2b"        # темно-графітовий акцент (запропонований метод)
    ACC_BAR = "#4d4d4d"    # середньо-темний для стовпців з довірчими інтервалами
    ACC_L = "#e2e2e2"      # світло-сіра заливка ключових блоків схем
    RED = "#1f1f1f"        # пороги та зміщення (відрізняються штрихом, не лише тоном)
    RED_L = "#eaeaea"
    GRID = "#dedede"
    ZEBRA = "#f5f5f5"
    FOLD_BG = "#9e9e9e"
    FOLD_MAIN = "#000000"
else:
    INK = "#111111"
    DARK = "#3a424a"
    GRAY = "#6e7a85"
    LIGHT = "#f2f5f8"
    MID = "#cfd8e3"
    ACC = "#2a78d6" if SLIDES else "#1b4f72"        # стриманий академічний синій
    ACC_BAR = "#2a78d6" if SLIDES else "#286694"    # дещо світліший синій під чорні відрізки ІВ
    ACC_L = "#dbe8f8" if SLIDES else "#e7f0f8"      # повітряна світло-синя заливка блоків
    RED = "#c8364a" if SLIDES else "#a93226"        # стриманий бордовий (СБУ/РНБО, пороги, зміщення)
    RED_L = "#fbeceb"
    GRID = "#e5e9ed"
    ZEBRA = "#f7f9fb"
    FOLD_BG = "#a8b3bd"
    FOLD_MAIN = "#1b4f72"

LW = 0.72
LW_ACC = 1.15 if GRAY_MODE else 1.05
# кольори моделей M1–M5 — однакові на всіх рисунках і слайдах
MCOL = {"M1": "#2a78d6", "M2": "#6250d6", "M3": "#1a9e6e", "M4": "#e0662e", "M5": "#c8364a"}
FONT = "Calibri" if SLIDES else "Times New Roman"

plt.rcParams.update({
    "font.family": FONT, "mathtext.fontset": "dejavusans" if SLIDES else "stix", "font.size": 11,
    "axes.titlesize": 11, "axes.labelsize": 11, "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 10,
    "axes.linewidth": 0.65, "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 3,
    "ytick.major.size": 3, "xtick.direction": "in", "ytick.direction": "in", "axes.edgecolor": INK,
    "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "savefig.dpi": 600, "savefig.bbox": "tight", "savefig.pad_inches": 0.03, "figure.dpi": 100,
    "pdf.fonttype": 42, "svg.fonttype": "none", "hatch.linewidth": 0.55,
})


def comma(v, nd=3):
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−")


def canvas(w_cm=16.5, h_cm=8.0):
    """Полотно схеми в сантиметрах: координати осі = см від лівого нижнього кута."""
    fig = plt.figure(figsize=(w_cm * CM, h_cm * CM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w_cm)
    ax.set_ylim(0, h_cm)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text="", *, fill="white", edge=INK, lw=LW, size=11, weight="normal", r=0.08,
        align="center", dash=None, color=INK):
    """Прямокутник з центром (x, y), розмір w×h см; r – радіус кута (0 – гострі)."""
    p = FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                       fc=fill, ec=edge, lw=lw, linestyle=dash or "solid", zorder=2)
    ax.add_patch(p)
    if text:
        ha = {"center": "center", "left": "left"}[align]
        tx = x if align == "center" else x - w / 2 + 0.2
        ax.text(tx, y, text, ha=ha, va="center", fontsize=size, fontweight=weight, color=color,
                linespacing=1.15, zorder=3)
    return (x, y, w, h)


def arrow(ax, p0, p1, *, lw=LW, color=INK, style="-|>", dash=None, conn="arc3,rad=0", label=None, lpos=0.5,
          loff=(0.12, 0), size=10):
    a = FancyArrowPatch(p0, p1, arrowstyle=f"{style},head_length=0.32,head_width=0.16" if style != "-" else "-",
                        mutation_scale=10, lw=lw, color=color, linestyle=dash or "solid",
                        connectionstyle=conn, shrinkA=0, shrinkB=0, zorder=1)
    ax.add_patch(a)
    if label:
        lx = p0[0] + (p1[0] - p0[0]) * lpos + loff[0]
        ly = p0[1] + (p1[1] - p0[1]) * lpos + loff[1]
        ax.text(lx, ly, label, fontsize=size, ha="left", va="center", color=color, zorder=3)


def edge_pt(b, side):
    x, y, w, h = b
    return {"t": (x, y + h / 2), "b": (x, y - h / 2), "l": (x - w / 2, y), "r": (x + w / 2, y)}[side]


def save(fig, name, chapter=None):
    ch = os.environ.get("PRIZMA_FIG_OUT") or chapter or Path(sys.argv[0]).resolve().parent.name
    if SLIDES:
        ch = "slides"
    out = Path(__file__).resolve().parents[2] / ch
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.png")
    plt.close(fig)
    print("ok", out / name)


# ---- дані й семантичні кольори для графіків
import json  # noqa: E402

ROOT = Path(__file__).resolve().parents[5]
REP = ROOT / "reports"
if GRAY_MODE:
    # Чітке розділення за яскравістю + штрихування / форма маркера для ч/б друку
    GROUP = {"imi_white": "#efefef", "official_list": "#2e2e2e", "unlabeled": "#a6a6a6"}
    GROUP_MK = {"imi_white": "#ffffff", "official_list": "#222222", "unlabeled": "#9e9e9e"}
    GROUP_HATCH = {"imi_white": "", "official_list": "", "unlabeled": "////"}
    BAR_HATCH_BASE = "////"
else:
    GROUP = {"imi_white": "#24638e", "official_list": "#b03a2e", "unlabeled": "#95a5a6"}
    GROUP_MK = {"imi_white": "#24638e", "official_list": "#b03a2e", "unlabeled": "#95a5a6"}
    GROUP_HATCH = {"imi_white": "", "official_list": "", "unlabeled": ""}
    BAR_HATCH_BASE = ""
GROUP_UK = {"imi_white": "білий список ІМІ", "official_list": "переліки СБУ/РНБО", "unlabeled": "без еталонної мітки"}


def J(rel):
    return json.load(open(REP / rel, encoding="utf-8-sig"))


def axes_style(ax, grid="x"):
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.45)
        ax.set_axisbelow(True)


def fmt_comma(ax, axis="x", nd=2):
    f = plt.FuncFormatter(lambda v, _: comma(v, nd))
    (ax.xaxis if axis == "x" else ax.yaxis).set_major_formatter(f)

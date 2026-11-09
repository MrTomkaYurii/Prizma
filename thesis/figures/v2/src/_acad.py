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
INK = "#000000"
GRAY = "#6f6f6f"
LIGHT = "#efefef"
MID = "#d6d6d6"
ACC = "#1f4e79"        # стриманий синій (акцент: запропонований метод)
ACC_L = "#dfe8f2"      # світла заливка акценту
LW = 0.7
# Тема слайдів (PRIZMA_FIG_THEME=slides): ті самі рисунки, кольорові (вимога автора 09.11.2026: презентація
# біло-чорна, рисунки кольорові), шрифт Arial як у тексті слайдів; вихід у thesis/figures/v2/slides
import os  # noqa: E402

SLIDES = os.environ.get("PRIZMA_FIG_THEME") == "slides"
# кольори моделей M1–M5 — однакові на всіх рисунках і слайдах
MCOL = {"M1": "#2a78d6", "M2": "#6250d6", "M3": "#1a9e6e", "M4": "#e0662e", "M5": "#c8364a"}
if SLIDES:
    ACC, ACC_L = "#2a78d6", "#dbe8f8"
FONT = "Calibri" if SLIDES else "Times New Roman"

plt.rcParams.update({
    "font.family": FONT, "mathtext.fontset": "dejavusans" if SLIDES else "stix", "font.size": 11,
    "axes.titlesize": 11, "axes.labelsize": 11, "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 10,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 3,
    "ytick.major.size": 3, "xtick.direction": "in", "ytick.direction": "in", "axes.edgecolor": INK,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "savefig.dpi": 600, "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "figure.dpi": 100,
    "pdf.fonttype": 42, "svg.fonttype": "none",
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
    ch = chapter or Path(sys.argv[0]).resolve().parent.name
    if SLIDES:
        ch = "slides"
    out = Path(__file__).resolve().parents[1] / ch
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.png")
    plt.close(fig)
    print("ok", out / name)


# ---- дані й семантичні кольори для графіків
import json  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
REP = ROOT / "reports"
RED = "#c8364a" if SLIDES else "#9e2a2b"   # переліки СБУ/РНБО
GROUP = {"imi_white": ACC, "official_list": RED, "unlabeled": GRAY}
GROUP_UK = {"imi_white": "білий список ІМІ", "official_list": "переліки СБУ/РНБО", "unlabeled": "без еталонної мітки"}
GRID = "#e3e3e3"


def J(rel):
    return json.load(open(REP / rel, encoding="utf-8-sig"))


def axes_style(ax, grid="x"):
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.5)
        ax.set_axisbelow(True)


def fmt_comma(ax, axis="x", nd=2):
    f = plt.FuncFormatter(lambda v, _: comma(v, nd))
    (ax.xaxis if axis == "x" else ax.yaxis).set_major_formatter(f)

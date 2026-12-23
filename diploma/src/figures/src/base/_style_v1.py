"""Спільний стиль рисунків записки й монографії «ПРИЗМА» (matplotlib).

Імпорт у скрипті рисунка:  from _style import *   (скрипт лежить у figures/src/chN/, запускається з тієї ж теки)
Правила: текст чорний, кегль великий (≥ 11 пт на друкованому рисунку), Times New Roman; кольори — лише з палітри нижче;
кожне число — зі звіту reports/... (функція J), поруч коментар «# src: …». Вихід — PNG 300 dpi + SVG у figures/chN/.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SRC = Path(__file__).resolve().parent
THESIS = SRC.parents[2]
ROOT = THESIS.parents[1]
REP = ROOT / "reports"

# ---- палітра (узгоджена із застосунком: чорний + #FFD400, 10 технік = 10 кольорів спектра, Ui/Spectrum.cs)
INK = "#111111"          # текст, осі, контури
ACCENT = "#FFD400"       # акцент «ПРИЗМИ»: запропонований метод, «після»
MUTED = "#8A8A85"        # «до», базова лінія, другорядне
GRID = "#D9D9D6"
GROUP = {"imi_white": "#3A9BFF", "official_list": "#FF3B30", "unlabeled": "#8A8A85", "sanctioned": "#FF3B30"}
GROUP_UK = {"imi_white": "Білий список ІМІ", "official_list": "Переліки СБУ/РНБО", "unlabeled": "Без еталонної мітки",
            "sanctioned": "Санкційні сайти"}
LANG = {"uk": "#2EC4B6", "ru": "#A76BFF"}   # нейтральні кольори мов (не прапори)
TECH = {"appeal_to_fear": "#FF3B30", "fud": "#FF6A2B", "loaded_language": "#FF9F1C", "euphoria": "#FFD400",
        "glittering_generalities": "#C6E33A", "bandwagon": "#3DDC84", "cliche": "#2EC4B6",
        "cherry_picking": "#3A9BFF", "whataboutism": "#6B73FF", "straw_man": "#A76BFF"}
TECH_UK = {"appeal_to_fear": "Апеляція до страху", "fud": "Страх, невизначеність, сумнів", "loaded_language":
           "Навантажена лексика", "euphoria": "Ейфорія", "glittering_generalities": "Блискучі узагальнення",
           "bandwagon": "«Усі так роблять»", "cliche": "Кліше", "cherry_picking": "Вибірковість фактів",
           "whataboutism": "«А у вас…»", "straw_man": "Солом'яне опудало"}

LANG_FIG = "en" if "--lang" in sys.argv and sys.argv[sys.argv.index("--lang") + 1] == "en" else "uk"

plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 12, "axes.titlesize": 12, "axes.labelsize": 12,
    "xtick.labelsize": 11, "ytick.labelsize": 11, "legend.fontsize": 11, "text.color": INK, "axes.labelcolor": INK,
    "axes.edgecolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "savefig.dpi": 300, "savefig.bbox": "tight", "svg.fonttype": "none", "legend.frameon": False,
})


def J(rel):
    """Звіт reports/<rel> (JSON)."""
    return json.load(open(REP / rel, encoding="utf-8"))


def comma(v, nd=2):
    """Десяткова кома (українська типографіка)."""
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−")


def save(fig, name):
    """diploma/src/figures/chNN/<name>.png|svg; chNN — назва теки скрипту."""
    out = THESIS / "figures" / Path(sys.argv[0]).resolve().parent.name
    out.mkdir(parents=True, exist_ok=True)
    suffix = "" if LANG_FIG == "uk" else ".en"
    fig.savefig(out / f"{name}{suffix}.png")
    fig.savefig(out / f"{name}{suffix}.svg")
    plt.close(fig)
    print("ok", out / name)

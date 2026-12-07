"""Рисунки для спрощеної презентації (v2): по одному великому графіку на слайд.

Розмір фігури задається в пікселях слайда (1 дюйм = 100 px), тож кегль 20 pt ≈ 28 px на слайді 1920×1080.
Числа — лише зі звітів: reports/m3_sqi_e/review_checks_v1, sqil_channels_v2; детектор, H3/H4 і статті — числа
презентації SQI-L від 04.12.2026 (звірені зі звітами 12.11.2026). Запуск: python figs_v2.py → img/*.png
"""
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = Path("C:/Prizma-main")
OUT = HERE / "img"
REP = ROOT / "reports" / "m3_sqi_e"

INK, MUTE, LINE = "#111111", "#6b6b6b", "#d0d0d0"
GRP = {"imi_white": ("#2a78d6", "білий список ІМІ"), "unlabeled": ("#9a9a9a", "без мітки"),
       "official_list": ("#c8364a", "переліки СБУ/РНБО")}
UK, RU = "#2a78d6", "#c8364a"
BEFORE, AFTER = "#9a9a9a", "#1a7f4b"

plt.rcParams.update({"font.family": "Arial", "font.size": 22, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": INK, "axes.linewidth": 1.2,
                     "axes.spines.top": False, "axes.spines.right": False})


def fig(w, h):
    return plt.figure(figsize=(w / 100, h / 100))


def save(f, name):
    OUT.mkdir(parents=True, exist_ok=True)
    f.savefig(OUT / name, dpi=200, facecolor="white")
    plt.close(f)
    print(name)


def comma(x, nd=3):
    return f"{x:.{nd}f}".replace(".", ",")


def channels():
    with open(REP / "sqil_channels_v2" / "channels.csv", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def legend_row(f, y):
    for k, (c, lab) in enumerate(GRP.values()):
        f.text(0.06 + k * 0.22, y, "■ " + lab, color=c, fontsize=20, fontweight="bold", va="bottom")


# ---------------------------------------------------------------- 1. Мова збігається з групою
def corpus_confound():
    rows = channels()
    f = fig(1100, 520)
    ax = f.add_axes([0.1, 0.16, 0.86, 0.72])
    for g, (c, lab) in GRP.items():
        sel = [r for r in rows if r["grp"] == g]
        ax.scatter([float(r["share_ru"]) * 100 for r in sel], [float(r["raw"]) for r in sel],
                   s=[40 + int(r["posts"]) / 22 for r in sel], color=c, alpha=0.85, edgecolor="white", linewidth=1.2,
                   zorder=3)
    ax.set_xlabel("частка російськомовних постів каналу, %")
    ax.set_ylabel("SQI без поправок")
    ax.set_xlim(-5, 105)
    ax.set_ylim(10, 100)
    ax.grid(axis="y", color=LINE, lw=0.8)
    ax.annotate("переліки СБУ/РНБО —\nмайже всі російською", xy=(97, 28), xytext=(52, 18), fontsize=20,
                arrowprops=dict(arrowstyle="->", color=INK, lw=1.2))
    legend_row(f, 0.92)
    save(f, "corpus_confound.png")


# ---------------------------------------------------------------- 2. H3: тінь у даних і мовний ярлик
def h3_shortcut():
    f = fig(1696, 500)
    a = f.add_axes([0.03, 0.12, 0.15, 0.62])
    b = f.add_axes([0.26, 0.12, 0.15, 0.62])
    c = f.add_axes([0.66, 0.12, 0.32, 0.62])
    for ax, vals, title in ((a, (61.9, 75.5), "у навчальних даних\nманіпулятивні, %"),
                            (b, (20.6, 45.0), "нейтральні тексти, хибно\nпозначені маніпулятивними, %")):
        ax.bar([0, 1], vals, color=[UK, RU], width=0.62)
        for k, v in enumerate(vals):
            ax.text(k, v + 3, comma(v, 1), ha="center", va="bottom", fontsize=27, fontweight="bold")
        ax.set_xticks([0, 1], ["укр.", "рос."])
        ax.set_ylim(0, 100)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.set_title(title, fontsize=20, pad=12, loc="left")
    f.text(0.215, 0.42, "→", fontsize=54, ha="center", va="center")
    lab = ["переклад укр. → рос. (NLLB)", "переклад рос. → укр. (NLLB)", "переклад укр. → рос. (M2M-100)",
           "переклад рос. → укр. (M2M-100)", "та сама новина, різні канали"]
    val = [0.096, -0.070, 0.090, -0.046, 0.083]
    y = list(range(len(val)))[::-1]
    c.barh(y, val, color=[RU if v > 0 else UK for v in val], height=0.6)
    for yy, v in zip(y, val):
        c.text(v + (0.006 if v > 0 else -0.006), yy, ("+" if v > 0 else "−") + comma(abs(v)),
               va="center", ha="left" if v > 0 else "right", fontsize=21, fontweight="bold")
    c.set_yticks(y, lab, fontsize=19)
    c.axvline(0, color=INK, lw=1.2)
    c.set_xlim(-0.15, 0.15)
    c.set_xticks([])
    c.spines["bottom"].set_visible(False)
    c.spines["left"].set_visible(False)
    c.tick_params(axis="y", length=0)
    f.text(0.52, 0.8, "зміна оцінки від самої мови", fontsize=20, va="bottom")
    save(f, "h3_shortcut.png")


# ---------------------------------------------------------------- 3. До / після (H4, статті)
def before_after(name, items, w=1696, h=470, after="після"):
    """items: (підпис, до, після, формат, «добре, коли менше», прийнято?)"""
    f = fig(w, h)
    n = len(items)
    for k, (lab, b, a, fmt, lower, ok) in enumerate(items):
        ax = f.add_axes([0.03 + k / n, 0.1, 1 / n - 0.08, 0.6])
        ax.bar([0, 1], [b, a], color=[BEFORE, AFTER if ok else "#b3261e"], width=0.6)
        top = max(b, a)
        for x, v in ((0, b), (1, a)):
            ax.text(x, v + top * 0.04, fmt(v), ha="center", va="bottom", fontsize=29, fontweight="bold")
        ax.set_ylim(0, top * 1.35)
        ax.set_xticks([0, 1], ["до", after], fontsize=21)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        f.text(0.03 + k / n, 0.97, lab, fontsize=21, va="top", ha="left")
    save(f, name)


def h4():
    before_after("h4_before_after.png", [
        ("розрив хибних тривог\nрос. − укр., в. п.", 24.4, 7.4, lambda v: comma(v, 1), True, True),
        ("та сама новина двома\nмовами: рос. − укр.", 0.083, 0.030, comma, True, True),
        ("зсув під невідомим\nперекладачем (M2M-100)", 0.068, 0.034, comma, True, True),
        ("якість детектора, macro-F1\n(різниця не значуща)", 0.468, 0.464, comma, False, True)])


def articles():
    before_after("articles_before_after.png", [
        ("статті: нейтральні абзаци,\nпозначені маніпулятивними", 26.6, 3.3, lambda v: comma(v, 1) + " %", True, True),
        ("статті: якість\nmicro-F1", 0.164, 0.368, comma, False, True),
        ("еталон UNLP 2025:\nmacro-F1", 0.464, 0.484, comma, False, True),
        ("пости Telegram: micro-F1\n(падіння > допуску 0,05)", 0.420, 0.358, comma, False, False)], after="M1′")


# ---------------------------------------------------------------- 4. Трансформація індексу: 4 варіанти × 3 метрики
def index_track():
    m = json.loads((REP / "review_checks_v1" / "metrics.json").read_text(encoding="utf-8"))
    keys = ["1_raw", "2_event", "3_lang", "4_both"]
    names = ["SQI\nбез поправок", "+ подія", "SQI-L\n+ мова", "+ мова\n+ подія"]
    auc = [m["A1_auc"][k] for k in keys]
    lang = [m["A3_effects"][k]["language"] for k in keys]
    grp = [m["A3_effects"][k]["group"] for k in keys]
    f = fig(1696, 470)
    panels = [(auc, "AUC — розрізнення груп (більше — краще)", (0.89, 0.97)),
              (lang, "ефект мови (має прямувати до 0)", (0.0, 0.16)),
              (grp, "ефект групи (має лишатися великим)", (0.15, 0.29))]
    for k, (vals, title, lim) in enumerate(panels):
        ax = f.add_axes([0.02 + k * 0.335, 0.22, 0.29, 0.62])
        x = list(range(4))
        ax.plot(x, vals, color=LINE, lw=2, zorder=1)
        ax.scatter(x, vals, s=[150, 150, 420, 150], color=[BEFORE, BEFORE, AFTER, BEFORE], zorder=3,
                   edgecolor="white", linewidth=1.5)
        for xx, v in zip(x, vals):
            ax.text(xx, v + (lim[1] - lim[0]) * 0.08, comma(v), ha="center", fontsize=21,
                    fontweight="bold" if xx == 2 else "normal", color=AFTER if xx == 2 else INK)
        ax.set_ylim(*lim)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.set_xlim(-0.5, 3.5)
        ax.set_xticks(x, names, fontsize=18)
        ax.get_xticklabels()[2].set_color(AFTER)
        ax.get_xticklabels()[2].set_fontweight("bold")
        ax.set_title(title, fontsize=20, loc="left", pad=10)
    save(f, "index_track.png")


# ---------------------------------------------------------------- 5. SQI → SQI-L для кожного каналу
def slope():
    rows = channels()
    f = fig(1100, 540)
    ax = f.add_axes([0.08, 0.1, 0.5, 0.86])
    mark = {"radiosvoboda": "Радіо Свобода (ІМІ, рос.)", "nabludatels": "nabludatels (переліки)",
            "textyorgua": "Тексти (ІМІ, 67 постів)", "uniannet": "УНІАН (рос.)", "legitimniy": "Легітимний (переліки)",
            "vanek_nikolaev": "Ванёк Николаев (рос.)"}
    for r in rows:
        c, _ = GRP[r["grp"]]
        a, b = float(r["raw"]), float(r["3_lang"])
        hot = r["channel"] in mark
        ax.plot([0, 1], [a, b], color=c, lw=3.4 if hot else 1.5, alpha=1 if hot else 0.45)
        ax.scatter([0, 1], [a, b], color=c, s=55 if hot else 20, zorder=3)
        if hot:
            ax.text(1.05, b, f"{mark[r['channel']]}: {comma(a, 1)} → {comma(b, 1)}", va="center", fontsize=17,
                    color=c, fontweight="bold")
    ax.set_xlim(-0.08, 1.0)
    ax.set_ylim(15, 97)
    ax.set_xticks([0, 1], ["SQI\nбез поправок", "SQI-L"], fontsize=21)
    ax.set_ylabel("індекс (0–100)")
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color=LINE, lw=0.6)
    save(f, "slope_sqi_sqil.png")


# ---------------------------------------------------------------- 6. Рейтинг каналів SQI-L з інтервалами
def ranking():
    rows = sorted(channels(), key=lambda r: float(r["3_lang"]))
    f = fig(1696, 520)
    ax = f.add_axes([0.04, 0.34, 0.95, 0.56])
    for k, r in enumerate(rows):
        c, _ = GRP[r["grp"]]
        v, lo, hi = float(r["3_lang"]), float(r["ci_lo"]), float(r["ci_hi"])
        ax.bar(k, v, color=c, width=0.75)
        ax.plot([k, k], [lo, hi], color=INK, lw=1.4)
    ax.set_xticks(range(len(rows)), [r["channel"] for r in rows], rotation=55, ha="right", fontsize=15)
    ax.set_xlim(-0.7, len(rows) - 0.3)
    ax.set_ylim(0, 100)
    ax.set_ylabel("SQI-L")
    ax.grid(axis="y", color=LINE, lw=0.6)
    ax.set_axisbelow(True)
    legend_row(f, 0.93)
    save(f, "ranking_sqil.png")


if __name__ == "__main__":
    corpus_confound()
    h3_shortcut()
    h4()
    articles()
    index_track()
    slope()
    ranking()

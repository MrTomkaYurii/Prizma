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
    xs = (0.06, 0.37, 0.60)
    for k, (c, lab) in enumerate(GRP.values()):
        f.text(xs[k], y, "■ " + lab, color=c, fontsize=19, fontweight="bold", va="bottom")


# ---------------------------------------------------------------- 1. Мова збігається з групою
def corpus_confound():
    rows = channels()
    f = fig(1100, 560)
    ax = f.add_axes([0.10, 0.16, 0.87, 0.72])
    # Shaded language zones so the confound is unmistakable at a glance
    ax.axvspan(-5, 16, color="#EBF3FA", alpha=0.55, zorder=0)
    ax.axvspan(78, 105, color="#FDECEC", alpha=0.55, zorder=0)
    ax.text(5.5, 62, "українськомовні\n(білий список ІМІ)", ha="center", va="top",
            fontsize=15, fontweight="bold", color="#1F5F99", zorder=2)
    ax.text(91.5, 97, "російськомовні\n(СБУ / РНБО)", ha="center", va="top",
            fontsize=15, fontweight="bold", color="#B3261E", zorder=2)
    ax.text(47, 54, "порожня середина:\nмова і група\nмайже збігаються", ha="center", va="center",
            fontsize=17, style="italic", color="#666666", zorder=2)

    for g, (c, lab) in GRP.items():
        sel = [r for r in rows if r["grp"] == g]
        ax.scatter([float(r["share_ru"]) * 100 for r in sel], [float(r["raw"]) for r in sel],
                   s=[55 + int(r["posts"]) / 20 for r in sel], color=c, alpha=0.82, edgecolor="white", linewidth=1.3,
                   zorder=3)
    ax.set_xlabel("частка російськомовних постів каналу, %", fontsize=19)
    ax.set_ylabel("SQI без поправок", fontsize=19)
    ax.set_xlim(-5, 105)
    ax.set_ylim(12, 102)
    ax.grid(axis="y", color=LINE, lw=0.8)

    # Helpful callouts for the two notable outliers
    ax.annotate("«Тексти» (цитує\nпропаганду)", xy=(1.2, 24.5), xytext=(19, 20), fontsize=14.5, color="#333333",
                arrowprops=dict(arrowstyle="->", color="#555555", lw=1.2))
    ax.annotate("Радіо Свобода (рос.)", xy=(99, 70), xytext=(51, 78), fontsize=14.5, color="#1F5F99", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="#1F5F99", lw=1.3))
    ax.text(47, 14, "розмір круга = кількість постів", ha="center", va="bottom", fontsize=13.5, color="#666666")
    legend_row(f, 0.92)
    save(f, "corpus_confound.png")


# ---------------------------------------------------------------- 2. H3: тінь у даних і мовний ярлик
def h3_shortcut():
    f = fig(1696, 520)
    a = f.add_axes([0.02, 0.13, 0.155, 0.62])
    b = f.add_axes([0.235, 0.13, 0.155, 0.62])
    c = f.add_axes([0.678, 0.14, 0.302, 0.61])

    for ax, vals, title in (
        (a, (61.9, 75.5), "1. Причина (UNLP 2025)\nманіпулятивні пости, %"),
        (b, (20.6, 45.0), "2. Наслідок (UNLP 2025)\nхибні тривоги, %"),
    ):
        ax.bar([0, 1], vals, color=[UK, RU], width=0.58)
        for k, v in enumerate(vals):
            ax.text(k, v + 3, comma(v, 1) + " %", ha="center", va="bottom", fontsize=22, fontweight="bold")
        ax.set_xticks([0, 1], ["укр.", "рос."])
        ax.tick_params(axis="x", labelsize=20)
        ax.set_ylim(0, 100)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.set_title(title, fontsize=17.5, fontweight="bold", pad=12, loc="left")

    b.text(0.5, 76, "×2,2 частіше\nдля рос.", ha="center", va="center", fontsize=15.5, fontweight="bold",
           color=RU, bbox=dict(boxstyle="round,pad=0.3", facecolor="#FDECEC", edgecolor=RU, lw=1.2))
    f.text(0.205, 0.44, "→", fontsize=44, ha="center", va="center", color="#555555")
    f.lines.append(plt.Line2D([0.455, 0.455], [0.08, 0.92], color="#D0D0D0", lw=1.8, transform=f.transFigure))

    lab = [
        "укр. → рос. (NLLB, UNLP)",
        "укр. → рос. (M2M-100, UNLP)",
        "природні пари (корпус TG)",
        "рос. → укр. (NLLB, UNLP)",
        "рос. → укр. (M2M-100, UNLP)",
    ]
    val = [0.096, 0.090, 0.083, -0.070, -0.046]
    y = list(range(len(val)))[::-1]
    c.barh(y, val, color=[RU if v > 0 else UK for v in val], height=0.58)
    for yy, v in zip(y, val):
        c.text(v + (0.007 if v > 0 else -0.007), yy, ("+" if v > 0 else "−") + comma(abs(v)),
               va="center", ha="left" if v > 0 else "right", fontsize=18.5, fontweight="bold",
               color=RU if v > 0 else UK)
    c.set_yticks(y, lab, fontsize=17.5)
    c.axvline(0, color=INK, lw=1.4)
    c.set_xlim(-0.145, 0.165)
    c.set_xticks([])
    c.spines["bottom"].set_visible(False)
    c.spines["left"].set_visible(False)
    c.tick_params(axis="y", length=0, pad=10)
    f.text(0.475, 0.815, "3. Доказ: тест перекладу\nзміна оцінки від самої мови", fontsize=17.5, fontweight="bold", va="bottom")
    c.text(-0.075, -0.82, "← нижче (укр.)", ha="center", va="top", fontsize=14, fontweight="bold", color=UK)
    c.text(0.085, -0.82, "вище (рос.) →", ha="center", va="top", fontsize=14, fontweight="bold", color=RU)
    save(f, "h3_shortcut.png")


# ---------------------------------------------------------------- 3. До / після (H4, статті)
def before_after(name, items, w=1696, h=490, before="до", after="після", deltas=None):
    """items: (підпис, до, після, формат, «добре, коли менше», прийнято?)"""
    f = fig(w, h)
    n = len(items)
    for k, (lab, b, a, fmt, lower, ok) in enumerate(items):
        ax = f.add_axes([0.03 + k / n, 0.14, 1 / n - 0.08, 0.56])
        ax.bar([0, 1], [b, a], color=[BEFORE, AFTER if ok else "#b3261e"], width=0.58)
        top = max(b, a)
        for x, v in ((0, b), (1, a)):
            ax.text(x, v + top * 0.04, fmt(v), ha="center", va="bottom", fontsize=27, fontweight="bold",
                    color=INK if x == 0 else (AFTER if ok else "#b3261e"))
        if deltas and deltas[k]:
            ax.text(0.5, top * 1.50, deltas[k], ha="center", va="center", fontsize=16, fontweight="bold",
                    color=AFTER if ok else "#b3261e",
                    bbox=dict(boxstyle="round,pad=0.28", facecolor="#E7F4EC" if ok else "#FDECEC",
                              edgecolor=AFTER if ok else "#b3261e", lw=1.2))
        ax.set_ylim(0, top * (1.70 if deltas else 1.35))
        ax.set_xticks([0, 1], [before, after], fontsize=19)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        f.text(0.03 + k / n, 0.97, lab, fontsize=20, fontweight="bold", va="top", ha="left")
    save(f, name)


def h4():
    f = fig(1696, 540)
    # Clear color legend at the very top
    f.text(0.03, 0.945, "■ Базова модель M1 (без перекладів)", color=BEFORE, fontsize=19, fontweight="bold", va="center")
    f.text(0.39, 0.945, "■ Донавчена M1 (з перекладами uk ↔ ru)", color=AFTER, fontsize=19, fontweight="bold", va="center")
    # Group headers + vertical divider separating Bias (3 panels) from Quality (1 panel)
    f.text(0.03, 0.855, "Зменшення мовного зміщення (менше — краще)", color="#333333", fontsize=17, style="italic", va="center")
    f.text(0.77, 0.855, "Контроль якості (не впала)", color="#333333", fontsize=17, style="italic", va="center")
    f.lines.append(plt.Line2D([0.745, 0.745], [0.06, 0.88], color="#CCCCCC", lw=1.8, ls="--", transform=f.transFigure))

    items = [
        ("UNLP 2025 · хибні тривоги\nрозрив рос. − укр., в. п.", 24.4, 7.4, lambda v: comma(v, 1), 30.0, 0.03),
        ("Корпус Telegram · живі пари\nзсув рос. − укр. (без перекл.)", 0.083, 0.030, comma, 0.10, 0.27),
        ("UNLP 2025 · переклад M2M-100\nзсув рос. − укр. (інш. перекл.)", 0.068, 0.034, comma, 0.10, 0.51),
        ("UNLP 2025 · якість детектора\nmacro-F1 (допуск ≤ 0,01)", 0.468, 0.464, comma, 0.58, 0.77),
    ]
    for lab, b, a, fmt, ymax, x0 in items:
        ax = f.add_axes([x0, 0.12, 0.19, 0.52])
        ax.bar([0, 1], [b, a], color=[BEFORE, AFTER], width=0.56)
        ax.text(0, b + ymax * 0.03, fmt(b), ha="center", va="bottom", fontsize=26, fontweight="bold", color=INK)
        ax.text(1, a + ymax * 0.03, fmt(a), ha="center", va="bottom", fontsize=26, fontweight="bold", color=AFTER)
        ax.set_ylim(0, ymax)
        ax.set_xticks([0, 1], ["базова\nM1", "донавчена\nM1"], fontsize=18.5)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        f.text(x0, 0.79, lab, fontsize=17.5, fontweight="bold", va="top", ha="left")
    save(f, "h4_before_after.png")


def articles():
    # Custom 4-panel chart with legend, vertical divider, clear M1 vs M1' labels
    items = [
        ("Статті: хибні тривоги\nна нейтральних (нижче — краще)", 26.6, 3.3, lambda v: comma(v, 1) + " %", 34.0, AFTER),
        ("Статті: якість\nmicro-F1 (вище — краще)", 0.164, 0.368, comma, 0.50, AFTER),
        ("Еталон UNLP 2025:\nmacro-F1 (вище — краще)", 0.464, 0.484, comma, 0.62, AFTER),
        ("Пости Telegram: micro-F1\n(падіння > допуску 0,05)", 0.420, 0.358, comma, 0.55, "#b3261e"),
    ]
    f = fig(1696, 420)
    # Top legend
    f.text(0.02, 0.94, "■ M1 (базова, для Telegram)", color=BEFORE, fontsize=17.5, fontweight="bold", va="center")
    f.text(0.30, 0.94, "■ M1′ (донавчена на статтях — покращення)", color=AFTER, fontsize=17.5, fontweight="bold", va="center")
    f.text(0.71, 0.94, "■ M1′ (погіршення > 0,05)", color="#b3261e", fontsize=17.5, fontweight="bold", va="center")

    # Section labels + dashed vertical divider between articles (0,1) and control (2,3)
    f.text(0.245, 0.855, "РЕЗУЛЬТАТ НА СТАТТЯХ ОНЛАЙН-ВИДАНЬ", ha="center", va="center",
           fontsize=14.5, fontweight="bold", color=AFTER)
    f.text(0.755, 0.855, "КОНТРОЛЬ НА ІНШИХ ДАНИХ", ha="center", va="center",
           fontsize=14.5, fontweight="bold", color=MUTE)
    f.add_artist(plt.Line2D([0.50, 0.50], [0.05, 0.87], color=LINE, lw=2.0, ls="--", transform=f.transFigure))

    xs = [0.025, 0.270, 0.530, 0.775]
    w = 0.200
    for (lab, b, a, fmt, ymax, col_after), x0 in zip(items, xs):
        ax = f.add_axes([x0, 0.17, w, 0.46])
        ax.bar([0, 1], [b, a], color=[BEFORE, col_after], width=0.54)
        ax.text(0, b + ymax * 0.035, fmt(b), ha="center", va="bottom", fontsize=25, fontweight="bold", color=INK)
        ax.text(1, a + ymax * 0.035, fmt(a), ha="center", va="bottom", fontsize=25, fontweight="bold", color=col_after)
        ax.set_ylim(0, ymax)
        ax.set_xticks([0, 1], ["M1\n(до)", "M1′\n(після)"], fontsize=18)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        f.text(x0, 0.79, lab, fontsize=16.5, fontweight="bold", va="top", ha="left", color=INK)
    save(f, "articles_before_after.png")


# ---------------------------------------------------------------- 4. Трансформація індексу: 4 варіанти × 3 метрики
def index_track():
    m = json.loads((REP / "review_checks_v1" / "metrics.json").read_text(encoding="utf-8"))
    keys = ["1_raw", "2_event", "3_lang", "4_both"]
    names = ["SQI\n(база)", "SQI-E\n(подія)", "SQI-L\n(мова)", "SQI-EL\n(обидві)"]
    auc = [m["A1_auc"][k] for k in keys]
    lang = [m["A3_effects"][k]["language"] for k in keys]
    grp = [m["A3_effects"][k]["group"] for k in keys]
    f = fig(1696, 470)
    panels = [(auc, "AUC — розрізнення груп (вище — краще)", (0.89, 0.97)),
              (lang, "ефект мови (має прямувати до 0)", (0.0, 0.16)),
              (grp, "ефект групи (має лишатися великим)", (0.15, 0.29))]
    for k, (vals, title, lim) in enumerate(panels):
        ax = f.add_axes([0.02 + k * 0.34, 0.22, 0.28, 0.62])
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
        ax.set_title(title, fontsize=17.5, loc="left", pad=10)
    save(f, "index_track.png")


# ---------------------------------------------------------------- 5. SQI → SQI-L для ключових каналів (горизонтальний графік зсуву)
def slope():
    rows_by_id = {r["channel"]: r for r in channels()}
    items = [
        ("ukrinform_news", "Укрінформ (ІМІ, укр.)"),
        ("radiosvoboda",   "Радіо Свобода (ІМІ, рос.)"),
        ("nabludatels",    "nabludatels (переліки, рос.)"),
        ("uniannet",       "УНІАН (поза сп., рос.)"),
        ("vanek_nikolaev", "Ванёк Николаев (рос.)"),
        ("zerada1",        "ЗеРада (переліки, рос.)"),
        ("rezident_ua",    "Резидент (переліки, рос.)"),
        ("legitimniy",     "Легітимний (переліки, рос.)"),
    ]
    f = fig(1160, 590)
    # Two-part top legend with zero clipping
    f.text(0.02, 0.955, "■ Білий список ІМІ", color=GRP["imi_white"][0], fontsize=15, fontweight="bold", va="center")
    f.text(0.24, 0.955, "■ Поза списками", color=GRP["unlabeled"][0], fontsize=15, fontweight="bold", va="center")
    f.text(0.43, 0.955, "■ Переліки дезінформації", color=GRP["official_list"][0], fontsize=15, fontweight="bold", va="center")
    f.text(0.70, 0.955, "○ SQI (до)   ● SQI-L (після)", color=INK, fontsize=15, fontweight="bold", va="center")

    ax = f.add_axes([0.30, 0.13, 0.44, 0.76])
    n = len(items)
    ys = list(range(n - 1, -1, -1))

    # Highlight strip for Radio Svoboda
    ax.axhspan(ys[1] - 0.42, ys[1] + 0.42, color="#e7f4ec", zorder=0)

    for y, (cid, label) in zip(ys, items):
        r = rows_by_id[cid]
        c, _ = GRP[r["grp"]]
        a, b = float(r["raw"]), float(r["3_lang"])
        d = b - a
        is_rs = (cid == "radiosvoboda")

        # Connecting line (and crisp arrow only when gap >= 6)
        if abs(d) >= 6.0:
            ax.annotate(
                "", xy=(b, y), xytext=(a, y),
                arrowprops=dict(arrowstyle="-|>,head_width=0.30,head_length=0.45",
                                color=c, lw=4.2 if is_rs else 3.0, shrinkA=5, shrinkB=7),
                zorder=2,
            )
        else:
            ax.plot([a, b], [y, y], color=c, lw=3.2, zorder=2)

        # Open dot = SQI (before), filled dot = SQI-L (after)
        ax.scatter([a], [y], s=140 if is_rs else 105, facecolor="white", edgecolor=c, lw=2.5, zorder=3)
        ax.scatter([b], [y], s=185 if is_rs else 135, facecolor=c, edgecolor="white", lw=1.2, zorder=4)

        # Right-side delta + values column
        sign = "+" if d > 0 else "−"
        d_str = f"{sign}{comma(abs(d), 1)}"
        val_str = f"({comma(a, 1)} → {comma(b, 1)})"
        ax.text(104, y, d_str, va="center", ha="left",
                fontsize=18 if is_rs else 16.5, fontweight="bold",
                color=AFTER if is_rs else (INK if abs(d) >= 3 else MUTE), clip_on=False)
        ax.text(121, y, val_str, va="center", ha="left",
                fontsize=14.5, fontweight="bold" if is_rs else "normal",
                color=INK if is_rs else MUTE, clip_on=False)

    ax.set_yticks(ys)
    ax.set_yticklabels([lab for _, lab in items], fontsize=16)
    for tick, (cid, _) in zip(ax.get_yticklabels(), items):
        c, _ = GRP[rows_by_id[cid]["grp"]]
        tick.set_color(c)
        tick.set_fontweight("bold")

    ax.set_xlim(0, 100)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.tick_params(axis="x", labelsize=15.5)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.set_xlabel("Індекс надійності (0–100, вище — надійніше)", fontsize=16, fontweight="bold", labelpad=8)
    ax.grid(axis="x", color=LINE, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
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

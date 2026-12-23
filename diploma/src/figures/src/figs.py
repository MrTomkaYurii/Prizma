"""Нові рисунки записки v3 (14.11.2026) в академічному стилі v2 (_acad.py): схеми й графіки.
Усі числа — зі звітів reports/ (шляхи в коментарях src:). Спільний стиль і базові схеми — у base/.
Запуск: python diploma/src/figures/src/figs.py [назва ...] → diploma/src/figures/acad/*.png"""
import sys
from pathlib import Path

V2SRC = Path(__file__).resolve().parent / "base"
sys.path.insert(0, str(V2SRC))
sys.path.insert(0, str(V2SRC / "acad"))
from _acad import *  # noqa: E402,F403
import schemes as S2  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Polygon  # noqa: E402

OUTDIR = Path(__file__).resolve().parents[1] / os.environ.get("PRIZMA_FIG_OUT", "acad_gray" if GRAY_MODE else "acad")
OUTDIR.mkdir(parents=True, exist_ok=True)


def fsave(fig, name):
    fig.savefig(OUTDIR / f"{name}.png")
    plt.close(fig)
    print("ok", name)


class D(S2.D):
    """Полотно схеми v2 з виходом у теку v3 і ромбом умови (класична блок-схема)."""

    def save(self, name):
        self.fig.canvas.draw()
        inv = self.ax.transData.inverted()
        bad = []
        for a, lo, hi, t in self.checks:
            (x0, _), (x1, _) = inv.transform(a.get_window_extent())
            if x0 < lo - 1e-3 or x1 > hi + 1e-3:
                bad.append((t, round(max(lo - x0, x1 - hi), 2)))
        if bad:
            sys.exit(f"{name}: виходять за межі блока (см): {bad}")
        fsave(self.fig, name)

    def diamond(self, x, y, w, h, lines, size=10.5):
        self.ax.add_patch(Polygon([(x - w / 2, y), (x, y + h / 2), (x + w / 2, y), (x, y - h / 2)], closed=True,
                                  fc="white", ec=INK, lw=LW, zorder=2))
        lines = lines.split("\n")
        for k, t in enumerate(lines):
            self.ax.text(x, y + (len(lines) - 1) / 2 * 0.4 - k * 0.4, t, ha="center", va="center", fontsize=size, zorder=4)
        return (x, y, w, h)

    def oval(self, x, y, w, h, text, fill=LIGHT):
        box(self.ax, x, y, w, h, fill=fill, r=h / 2 - 0.01)
        self.ax.text(x, y, text, ha="center", va="center", fontsize=11, zorder=4)
        return (x, y, w, h)


# ================================================================ СХЕМИ
def rating_factors():
    """1.3 Що потрапляє в рейтинг без поправок: техніки джерела, шум обсягу, зміщення мови й події."""
    d = D(16.5, 6.4)
    XL, XM, XR = 3.3, 9.6, 14.15
    R = [5.5, 4.1, 2.7, 1.3]
    items = [("Техніки самого джерела", "цільова величина", ACC_L, ACC),
             ("Обсяг даних", "шум: зменшується з даними", "white", INK),
             ("Мова публікацій", "зміщення: помилка детектора", "white", INK),
             ("Подія", "зміщення: типове для новини", "white", INK)]
    for y, (a, b, f, e) in zip(R, items):
        d.node(XL, y, 5.8, 1.05, [(a, "n"), (b, "i")], fill=f, edge=e, lw=1.0 if e == ACC else LW)
    mid = (R[0] + R[3]) / 2
    d.node(XM, mid, 4.0, 1.4, "Оцінки публікацій\nдетектором")
    d.node(XR, mid, 4.1, 1.4, [("Рейтинг без поправок", "b"), ("середнє за джерелом", "i")], fill=LIGHT)
    xbus = XL + 2.9 + 0.55
    for y in R:
        d.ax.plot([XL + 2.9, xbus], [y, y], color=INK, lw=LW)
    d.ax.plot([xbus, xbus], [R[3], R[0]], color=INK, lw=LW)
    d.path([(xbus, mid), (XM - 2.0, mid)])
    d.path([(XM + 2.0, mid), (XR - 2.05, mid)])
    d.save("1_rating_factors")


def ideas_hypotheses():
    """1.6 Дві ідеї → ланцюжки з трьох гіпотез."""
    d = D(16.5, 9.6)
    XQ, XA, XB = 2.0, 7.0, 13.3
    WQ, WH = 3.6, 5.6
    R = [6.75, 4.95, 3.15]
    H = 1.5
    d.node(XA, 8.75, WH, 1.1, [("Ідея А", "b"), ("подія спотворює рейтинг", "n")], fill=LIGHT)
    d.node(XB, 8.75, WH, 1.1, [("Ідея Б", "b"), ("мова спотворює рейтинг", "n")], fill=LIGHT)
    qs = ["1. Чи є\nспотворення?", "2. Чи можна його\nвиправити?", "3. Чи точніший\nрейтинг?"]
    A = [[("H1", "b"), ("тематика знижує рейтинг", "n")],
         [("H2", "b"), ("порівняння на одній події", "n"), ("робить рейтинг точнішим", "n")],
         [("H6", "b"), ("замовчування подій –", "n"), ("ознака ненадійності", "n")]]
    B = [[("H3", "b"), ("мова змінює оцінку детектора", "n")],
         [("H4", "b"), ("донавчання на перекладах", "n"), ("прибирає зміщення", "n")],
         [("H5", "b"), ("рейтинг відрізняє групи,", "n"), ("а не мови", "n")]]
    for y, q, a, b in zip(R, qs, A, B):
        d.node(XQ, y, WQ, H, [(t, "i") for t in q.split("\n")], edge=GRAY, dash=(0, (3, 2)))
        d.node(XA, y, WH, H, a)
        d.node(XB, y, WH, H, b)
    for x in (XA, XB):
        d.path([(x, 8.75 - 0.55), (x, R[0] + H / 2)])
        for a, b in zip(R[:-1], R[1:]):
            d.path([(x, a - H / 2), (x, b + H / 2)])
        d.path([(x, R[2] - H / 2), (x, 1.65)])
    d.node((XA + XB) / 2, 1.15, XB - XA + WH, 1.0,
           "Ідею підтверджено, лише якщо підтверджено весь її ланцюжок", fill=ACC_L, edge=ACC, lw=1.0)
    d.save("1_ideas_hypotheses")


def pipeline_candidate():
    """2.5 Конвеєр-кандидат: доданок формули → блок → гіпотеза."""
    d = D(16.5, 7.7)
    X = [2.75, 8.25, 13.75]
    Y1, Y2, W, H = 5.95, 1.75, 5.0, 2.5
    B = [[("1  Детектор технік", "b"), (r"базова оцінка поста $x_i$", "n"), ("чи є мовне зміщення?", "i"), ("перевіряється H3", "n")],
         [("2  Корекція мови", "b"), (r"оцінка з перекладами $f^{+}(i)$", "n"), ("чи прибирає зміщення?", "i"), ("перевіряється H4", "n")],
         [("3  Групування подій", "b"), (r"подія $e(i)$ різних джерел", "n"), ("чи зміщує тематика?", "i"), ("перевіряється H1", "n")],
         [("4  Поправка на подію", "b"), (r"фон $\mu(e)$ і замовчування", "n"), ("чи покращує рейтинг?", "i"), ("перевіряються H2, H6", "n")],
         [("5  Агрегація індексу", "b"), ("згладжування, 90 % інтервал", "n"), ("що лишити у фіналі?", "i"), ("перевіряється H5", "n")],
         [("6  Пояснення оцінки", "b"), ("фрагменти, тон, фактчек", "n"), ("поза формулою індексу", "i"), ("гіпотез немає", "n")]]
    styles = [
        ("#FFFFFF", INK),          # 1 Детектор
        ("#EBF3FA", "#1F5F99"),    # 2 Мова (ідея Б)
        ("#FFF8E6", "#A66A00"),    # 3 Події (ідея А)
        ("#FFF8E6", "#A66A00"),    # 4 Поправка на подію (ідея А)
        ("#E7F4EC", "#1A7F4B"),    # 5 Індекс
        ("#F2F4F7", "#666666"),    # 6 Пояснення
    ]
    for k, t in enumerate(B):
        x, y = X[k % 3], (Y1 if k < 3 else Y2)
        bg, bd = styles[k]
        d.node(x, y, W, H, t, fill=bg, edge=bd, lw=1.2)
    for y in (Y1, Y2):
        d.path([(X[0] + W / 2, y), (X[1] - W / 2, y)])
    d.path([(X[1] + W / 2, Y1), (X[2] - W / 2, Y1)])
    d.path([(X[1] + W / 2, Y2), (X[2] - W / 2, Y2)], dash=(0, (4, 2)))
    ym = (Y1 - H / 2 + Y2 + H / 2) / 2
    d.path([(X[2], Y1 - H / 2), (X[2], ym), (X[0], ym), (X[0], Y2 + H / 2)])
    d.save("2_pipeline_candidate")


def corpora():
    """2.6 Корпуси дослідження, їх призначення й еталони."""
    d = D(16.5, 7.4)
    XL, XM, XR = 3.0, 9.0, 14.25
    R = [6.4, 4.75, 3.1, 1.45]
    H = 1.2
    L = [[("Telegram: 28 каналів", "n"), ("≈ 95 тис. постів, 51 897 фото", "i")],
         [("Онлайн-видання: 22 сайти", "n"), ("84 456 статей", "i")],
         [("Архів фактчекерів", "n"), ("13 251 матеріал", "i")],
         [("UNLP 2025", "n"), ("9 557 постів з мітками технік", "i")]]
    Mm = [[("Індекс і гіпотези", "n"), ("27 каналів, 76 008 постів", "i")],
          [("Перенесення методу", "n"), ("абзаци статей, модель M1′", "i")],
          [("База спростувань", "n"), ("пошук збігів, модель M5", "i")],
          [("Навчання й закритий тест", "n"), ("моделі M1, M2", "i")]]
    for y, a, b in zip(R, L, Mm):
        d.node(XL, y, 5.4, H, a, fill=LIGHT)
        d.node(XM, y, 5.0, H, b)
        d.path([(XL + 2.7, y), (XM - 2.5, y)])
    yr = (R[0] + R[1]) / 2
    d.node(XR, yr, 3.9, R[0] - R[1] + H, [("Зовнішні еталони", "b"), ("білий список ІМІ,", "n"), ("переліки СБУ/РНБО", "n"),
                                           ("лише для перевірки", "i")], fill=ACC_L, edge=ACC, lw=1.0)
    for y in R[:2]:
        d.path([(XR - 1.95, y), (XM + 2.5, y)], dash=(0, (4, 2)))
    d.node(XR, (R[2] + R[3]) / 2, 3.9, R[2] - R[3] + H, [("Дані для розмітки", "b"), ("мовною моделлю:", "n"),
                                                         ("M4, M5, M1′", "n")], edge=GRAY, dash=(0, (3, 2)))
    d.save("2_corpora")


def annotation_protocol():
    """2.6 Протокол розмітки мовною моделлю зі сліпою перевіркою автора."""
    d = D(16.5, 7.0)
    Y, H, W = 4.3, 1.3, 3.9
    X = [2.1, 6.3, 10.5]
    T = [[("Кодова книга", "n"), ("означення й приклади", "i")],
         [("Розмітка Claude", "n"), ("версія, дата, промпт", "i")],
         [("Сліпа перевірка", "n"), ("вибірка автора", "i")]]
    for x, t in zip(X, T):
        d.node(x, Y, W, H, t, fill=LIGHT if x == X[0] else "white")
    for a, b in zip(X[:-1], X[1:]):
        d.path([(a + W / 2, Y), (b - W / 2, Y)])
    XD = 14.35
    d.diamond(XD, Y, 3.4, 1.9, "згода\nα ≥ 0,667?")
    d.path([(X[2] + W / 2, Y), (XD - 1.7, Y)])
    d.path([(XD, Y - 0.95), (XD, 2.2)], "так", (XD + 0.15, 2.85))
    d.node(XD, 1.55, 3.4, 1.3, [("Мітки придатні", "n"), ("навчання моделі", "i")], fill=ACC_L, edge=ACC, lw=1.0)
    d.path([(XD, Y + 0.95), (XD, 6.35), (X[0], 6.35), (X[0], Y + H / 2)], "ні: уточнити правило й повторити", (7.9, 6.62),
           ha="center")
    d.save("2_annotation_protocol")


def events_scheme():
    """2.3 Від поста до бази порівняння: три кроки й приклад."""
    d = D(16.5, 7.1)
    X = [2.75, 8.25, 13.75]
    W = 5.1
    T = [[("1. Пост → вектор змісту", "b"), ("multilingual-e5-base", "i")],
         [("2. Схожі вектори → подія", "b"), ("схожість ≥ 0,92, 48 год", "i")],
         [("3. Подія → база порівняння", "b"), ("середнє інших джерел", "i")]]
    E = [[("Пост каналу з переліків", "n"), ("оцінка 0,848", "n")],
         [("30 постів 16 каналів", "n"), ("ru 0,261; uk 0,085", "i")],
         [("База 0,173", "n"), ("надлишок поста +0,673", "b")]]
    for x, t, e in zip(X, T, E):
        d.node(x, 6.3, W, 1.4, t, fill=LIGHT)
        d.node(x, 2.45, W, 1.3, e)
        d.path([(x, 5.6), (x, 3.1)], dash=(0, (4, 2)))
    for y in (6.3, 2.45):
        for a, b in zip(X[:-1], X[1:]):
            d.path([(a + W / 2, y), (b - W / 2, y)])
    d.frame(0.1, 1.45, 16.4, 3.45, "приклад: новина про удари по нафтопереробних заводах, 23.09.2026", where="bottom")
    d.save("2_events_scheme")


def attribution():
    """3.7 Класична блок-схема: як фрагмент отримує назву техніки."""
    d = D(16.5, 10.2)
    X, W = 5.2, 7.6
    ys = [9.6, 8.25, 6.75, 5.25, 3.45, 1.0]
    d.oval(X, ys[0], 3.0, 0.8, "Пост")
    d.node(X, ys[1], W, 1.0, [("M1 (детектор): які з 10 технік є в пості", "n")])
    d.node(X, ys[2], W, 1.0, [("M2 (фрагменти): які слова маніпулятивні", "n")])
    d.node(X, ys[3], W, 1.0, [("M1 оцінює речення, що містить фрагмент", "n")])
    d.diamond(X, ys[4], 8.2, 2.0, "найімовірніша з технік поста\nмає ймовірність ≥ 0,3?")
    d.oval(X, ys[5], 6.2, 0.9, "Фрагмент з назвою техніки", fill=ACC_L)
    d.path([(X, ys[0] - 0.4), (X, ys[1] + 0.5)])
    d.path([(X, ys[1] - 0.5), (X, ys[2] + 0.5)])
    d.path([(X, ys[2] - 0.5), (X, ys[3] + 0.5)])
    d.path([(X, ys[3] - 0.5), (X, ys[4] + 1.0)])
    d.path([(X, ys[4] - 1.0), (X, ys[5] + 0.45)], "так", (X + 0.15, 1.95))
    XR = 13.1
    d.oval(XR, ys[4], 5.2, 0.9, "Фрагмент без назви техніки")
    d.path([(X + 4.1, ys[4]), (XR - 2.6, ys[4])], "ні", (X + 4.2, ys[4] + 0.25))
    d.node(XR, 7.5, 6.0, 2.5, [("Приклад", "b"), ("«…Зе опять переобулся…»", "i"),
                               ("у пості: навантажена лексика,", "n"), ("страх і сумнів, солом’яне опудало", "n"),
                               ("фрагмент → навантажена лексика", "n")], edge=GRAY, dash=(0, (3, 2)))
    d.save("3_attribution")


def claim_matching():
    """3.7 Двоетапний пошук збігів зі спростуваннями (M5)."""
    d = D(16.5, 6.9)
    d.oval(1.75, 4.45, 3.0, 0.9, "Пост")
    d.node(1.75, 2.45, 3.4, 1.3, [("Архів", "n"), ("8 887 спростувань", "i")], fill=LIGHT)
    s1 = d.node(5.6, 3.45, 3.7, 1.9, [("1. Бі-енкодер e5", "b"), ("10 найсхожіших", "n"), ("спростувань", "n")])
    d.node(9.75, 3.45, 3.7, 1.9, [("2. Крос-енкодер", "b"), ("XLM-R-large читає", "n"), ("пару текстів разом", "n")])
    XD = 13.9
    d.diamond(XD, 3.45, 3.8, 1.9, "те саме\nтвердження?")
    d.path([(3.25, 4.45), (3.6, 4.45), (3.6, 3.75), (3.75, 3.75)])
    d.path([(3.45, 2.45), (3.6, 2.45), (3.6, 3.15), (3.75, 3.15)])
    d.path([(7.45, 3.45), (7.9, 3.45)])
    d.path([(11.6, 3.45), (12.0, 3.45)])
    d.oval(XD, 6.2, 5.1, 0.9, "Посилання на спростування", fill=ACC_L)
    d.oval(XD, 0.7, 4.6, 0.9, "Збігів немає")
    d.path([(XD, 4.4), (XD, 5.75)], "так", (XD + 0.15, 5.05))
    d.path([(XD, 2.5), (XD, 1.15)], "ні", (XD + 0.15, 1.85))
    d.save("3_claim_matching")


def m4_arch():
    """3.7 Багатозадачна модель M4: спільний енкодер і три виходи."""
    d = D(16.5, 6.2)
    d.oval(1.5, 3.1, 2.4, 0.9, "Пост")
    d.node(5.6, 3.1, 4.2, 1.6, [("XLM-R-large", "b"), ("спільний енкодер", "i")], fill=LIGHT)
    R = [5.1, 3.1, 1.1]
    T = [[("Політичність", "b"), ("пост політичний: так або ні", "n")],
         [("Мішень і тон", "b"), ("10 мішеней, для кожної – 3 тони", "n")],
         [("Наратив", "b"), ("10 наративів кодової книги", "n")]]
    for y, t in zip(R, T):
        d.node(12.75, y, 6.6, 1.3, t)
    d.path([(2.7, 3.1), (3.5, 3.1)])
    d.ax.plot([7.7, 8.55], [3.1, 3.1], color=INK, lw=LW)
    d.ax.plot([8.55, 8.55], [R[2], R[0]], color=INK, lw=LW)
    for y in R:
        d.path([(8.55, y), (9.45, y)])
    d.save("3_m4_arch")


# ================================================================ ГРАФІКИ
def corpus_channels():
    """2.6 Канали корпусу індексу: обсяг і частка російської мови (src: reports/m3_sqi_e/sqi_e_v3_aug/sources.csv)."""
    df = pd.read_csv(REP / "m3_sqi_e/sqi_e_v3_aug/sources.csv", encoding="utf-8-sig")
    order = {"imi_white": 0, "unlabeled": 1, "official_list": 2}
    df = df.assign(o=df.grp.map(order)).sort_values(["o", "posts"], ascending=[False, True]).reset_index(drop=True)
    fig, axes = plt.subplots(1, 2, figsize=(16.5 * CM, 9.8 * CM), sharey=True, gridspec_kw={"wspace": 0.08})
    y = np.arange(len(df))
    for i, r in df.iterrows():
        c, h = GROUP[r.grp], GROUP_HATCH[r.grp]
        axes[0].barh(i, r.posts / 1000, color=c, edgecolor=INK, lw=0.45, height=0.68, hatch=h, zorder=2)
        axes[1].barh(i, r.share_ru * 100, color=c, edgecolor=INK, lw=0.45, height=0.68, hatch=h, zorder=2)
    # Розділові лінії між трьома групами каналів
    seps = [i - 0.5 for i in range(1, len(df)) if df.loc[i, "grp"] != df.loc[i - 1, "grp"]]
    for ax in axes:
        for s_y in seps:
            ax.axhline(s_y, color=GRAY, lw=0.55, linestyle=(0, (3, 2)), zorder=1)
        axes_style(ax)
        ax.set_ylim(-0.65, len(df) - 0.35)
    axes[0].set_yticks(y, df.channel, fontsize=8.5)
    axes[0].tick_params(axis="y", length=0)
    axes[1].tick_params(axis="y", length=0)
    axes[0].set_xlabel("постів, тис.")
    axes[1].set_xlabel("частка російськомовних постів, %")
    axes[1].set_xlim(0, 102)
    fig.legend(handles=[Patch(fc=GROUP[g], ec=INK, lw=0.45, hatch=GROUP_HATCH[g], label=GROUP_UK[g])
                        for g in ("imi_white", "unlabeled", "official_list")],
               loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.06))
    fsave(fig, "2_corpus_channels")


def agreement():
    """2.6 Згода розмітників з автором (src: reports/m7_political/agreement_v3/metrics.json)."""
    a = J("m7_political/agreement_v3/metrics.json")["pairs"]
    fields = [("relevant", "політичність"), ("target_tone_all_actors", "мішень і тон"), ("any_narrative", "наратив")]
    fig, ax = plt.subplots(figsize=(13.5 * CM, 6.4 * CM))
    for k, (pair, lab, col, h) in enumerate([("author~claude", "Claude", ACC_BAR, ""),
                                             ("author~qwen3", "Qwen3-14B", MID, BAR_HATCH_BASE)]):
        v = [a[pair][f]["alpha"] for f, _ in fields]
        xs = np.arange(3) + (k - 0.5) * 0.36
        ax.bar(xs, v, width=0.34, color=col, edgecolor=INK, lw=0.55, hatch=h, label=lab, zorder=3)
        for x, val in zip(xs, v):
            if val >= 0:
                ax.text(x, val + 0.025, comma(val, 2), ha="center", va="bottom", fontsize=9.8, zorder=5,
                        bbox=dict(fc="white", ec="none", pad=0.6))
            else:
                ax.text(x, val - 0.035, comma(val, 2), ha="center", va="top", fontsize=9.8, zorder=5)
    ax.axhline(0.667, color=RED, lw=0.95, linestyle=(0, (5, 2.2)), zorder=2)
    ax.text(2.58, 0.70, "поріг 0,667", fontsize=9.8, color=RED, ha="right", va="bottom", zorder=5,
            bbox=dict(fc="white", ec="none", pad=0.5))
    ax.axhline(0, color=INK, lw=0.65, zorder=4)
    ax.set_xticks(range(3), [n for _, n in fields])
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("α Кріппендорфа з автором")
    ax.set_xlim(-0.55, 2.62)
    ax.set_ylim(-0.82, 1.12)
    fmt_comma(ax, "y", 1)
    axes_style(ax, "y")
    ax.legend(loc="lower left", ncol=2)
    fsave(fig, "2_agreement")


def natural_pairs():
    """3.2–3.3 Природні пари: різниця ru − uk за порогом схожості й детектором
    (src: reports/m1_translation/natural_pairs_v2/metrics.json)."""
    bt = J("m1_translation/natural_pairs_v2/metrics.json")["by_threshold"]
    models = [("baseline_tfidf_fold0", "TF-IDF", "s", "white"), ("xlmr_large_v1_fold0", "XLM-R-large", "D", "white"),
              ("gemma2_2b_lora_v1_fold0", "Gemma 2-2B + LoRA", "o", MID),
              ("gemma2_2b_lora_aug_v1_fold0", "Gemma 2-2B + LoRA, донавчена на перекладах", "o", ACC)]
    ths = ["0.9", "0.93", "0.95"]
    fig, ax = plt.subplots(figsize=(15.0 * CM, 7.2 * CM))
    for k, (m, lab, mk, fc) in enumerate(models):
        xs = np.arange(3) + (k - 1.5) * 0.17
        v = [bt[t][m]["mean_k1_ru_minus_uk"] for t in ths]
        lo = [bt[t][m]["ci90"][0] for t in ths]
        hi = [bt[t][m]["ci90"][1] for t in ths]
        ax.errorbar(xs, v, yerr=[np.subtract(v, lo), np.subtract(hi, v)], fmt=mk, ms=5, mfc=fc, mec=INK, mew=0.6,
                    ecolor=INK, elinewidth=0.7, capsize=2.5, capthick=0.7, label=lab)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_xticks(range(3), [t.replace(".", ",").ljust(4, "0") + "\n(" + f"{bt[t]['pairs']:,}".replace(",", " ")
                             + " пар)" for t in ths])
    ax.set_xlabel("поріг схожості текстів пари")
    ax.set_ylabel("різниця оцінок ru − uk")
    ax.set_ylim(-0.01, 0.175)
    fmt_comma(ax, "y", 2)
    axes_style(ax, "y")
    fig.legend(loc="upper center", ncol=2, fontsize=9.5, bbox_to_anchor=(0.54, 1.12))
    fsave(fig, "3_natural_pairs")


def h1_effects():
    """3.4 H1: ефект воєнної тематики порівняно з ефектами мови й групи
    (src: reports/m3_sqi_e/h1_topic_v1/metrics.json)."""
    m = J("m3_sqi_e/h1_topic_v1/metrics.json")["models"]
    rows = [("воєнна тематика", "post_level_war_effect_on_k1"), ("мова (ru − uk)", "post_level_ru_effect"),
            ("група (переліки − ІМІ)", "post_level_group_effect")]
    fig, ax = plt.subplots(figsize=(15.0 * CM, 5.6 * CM))
    for k, (tag, lab, fc) in enumerate([("gemma2_2b_lora_v1_fold0", "детектор без корекції мови", "white"),
                                         ("gemma2_2b_lora_aug_v1_fold0", "основний детектор (з корекцією мови)", ACC)]):
        for y, (_, key) in enumerate(rows):
            e = m[tag][key]
            yy = y + (k - 0.5) * 0.30
            ax.errorbar(e["coef"], yy, xerr=[[e["coef"] - e["lo"]], [e["hi"] - e["coef"]]], fmt="o", ms=5.2, mfc=fc,
                        mec=INK, mew=0.65, ecolor=INK, elinewidth=0.75, capsize=2.6, capthick=0.75, zorder=3,
                        label=lab if y == 0 else None)
            tx = max(e["hi"], 0.0) + 0.014 if e["hi"] <= 0.0 else e["hi"] + 0.012
            ax.text(tx, yy, comma(e["coef"]), va="center", fontsize=10, zorder=4)
    ax.axvline(0, color=INK, lw=0.65, zorder=2)
    ax.set_yticks(range(3), [r[0] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.invert_yaxis()
    ax.set_xlim(-0.08, 0.62)
    ax.set_xlabel("зміна оцінки поста за інших рівних умов, 90 % інтервал")
    fmt_comma(ax, "x", 1)
    axes_style(ax)
    ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor=GRID, framealpha=0.95)
    fsave(fig, "3_h1_effects")


def h6_selectivity():
    """3.5 H6: розрізнення груп із сигналом замовчування до і після контролю мови
    (src: reports/m3_sqi_e/h6_selectivity_v2/metrics.json)."""
    h = J("m3_sqi_e/h6_selectivity_v2/metrics.json")
    rows = [("SQI-E", h["auc_sqi_e"], ACC_BAR, ""),
            ("SQI-E + замовчування", h["auc_sqi_e_plus_omission"], MID, BAR_HATCH_BASE),
            ("SQI-E + замовчування,\nконтроль мови", h["auc_sqi_e_plus_omission_lang"], MID, BAR_HATCH_BASE),
            ("лише замовчування", h["auc_omission"], "white", ""),
            ("лише замовчування,\nконтроль мови", h["auc_omission_lang"], "white", "")][::-1]
    fig, ax = plt.subplots(figsize=(14.0 * CM, 6.2 * CM))
    for y, (n, v, c, ht) in enumerate(rows):
        ax.barh(y, v - 0.5, left=0.5, height=0.6, color=c, edgecolor=INK, lw=0.55, hatch=ht, zorder=2)
        ax.text(v + 0.008, y, comma(v), va="center", fontsize=10)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0.5, 1.045)
    ax.set_xlabel("AUC розрізнення: білий список ІМІ проти переліків СБУ/РНБО")
    fmt_comma(ax, "x", 1)
    axes_style(ax)
    fsave(fig, "3_h6_selectivity")


def articles_model():
    """3.9 Детектор постів M1 і детектор статей M1′ (src: reports/m10_online_media/art_model_eval_v1/metrics.json)."""
    a = J("m10_online_media/art_model_eval_v1/metrics.json")
    b, n = a["base"], a["new"]
    fig, axes = plt.subplots(1, 2, figsize=(16.5 * CM, 6.6 * CM),
                             gridspec_kw={"wspace": 0.28, "width_ratios": [1.0, 1.38]})
    g1 = [("хибні\nспрацювання", b["articles"]["neutral_fpr"] * 100, n["articles"]["neutral_fpr"] * 100),
          ("абзаци\nз технікою", b["articles"]["pred_any_share"] * 100, n["articles"]["pred_any_share"] * 100)]
    g2 = [("статті\nmicro-F1", b["articles"]["micro_f1"], n["articles"]["micro_f1"]),
          ("тест UNLP\nmacro-F1", b["unlp"]["test_private_macro_f1"], n["unlp"]["test_private_macro_f1"]),
          ("пости\nmicro-F1", b["telegram"]["micro_f1"], n["telegram"]["micro_f1"])]
    for idx, (ax, g, nd, yl) in enumerate(((axes[0], g1, 1, "%"), (axes[1], g2, 3, "F1"))):
        bw, off = (0.35, 0.20) if idx == 0 else (0.34, 0.20)
        for k, (_, v0, v1) in enumerate(g):
            ax.bar(k - off, v0, width=bw, color=MID, edgecolor=INK, lw=0.55, hatch=BAR_HATCH_BASE,
                   label="M1 (детектор постів)" if k == 0 else None, zorder=2)
            ax.bar(k + off, v1, width=bw, color=ACC_BAR, edgecolor=INK, lw=0.55,
                   label="M1′ (детектор статей)" if k == 0 else None, zorder=2)
            for j_bar, (x, v) in enumerate(((k - off, v0), (k + off, v1))):
                if idx == 0 and k == 1 and j_bar == 1:
                    # 6,6 % — всередині темного стовпця, щоб не перетинатися з лінією еталону 7,1 %
                    ax.text(x, v / 2, comma(v, nd), ha="center", va="center", fontsize=9.2,
                            color="white", fontweight="bold", zorder=4)
                else:
                    ax.text(x, v + (0.7 if nd == 1 else 0.011), comma(v, nd), ha="center", va="bottom",
                            fontsize=9.2 if idx == 0 else 8.8, zorder=4)
        ax.set_xticks(range(len(g)), [r[0] for r in g], fontsize=9.5)
        ax.tick_params(axis="x", length=0)
        ax.set_ylabel(yl)
        axes_style(ax, "y")
    gold = b["articles"]["gold_any_share"] * 100
    axes[0].plot([0.52, 1.48], [gold, gold], color=RED, lw=0.95, linestyle=(0, (5, 2.2)), zorder=3)
    axes[0].text(1.52, gold, "еталон\n7,1 %", fontsize=9.5, color=RED, ha="left", va="center")
    axes[0].set_xlim(-0.5, 2.15)
    axes[0].set_ylim(0, 34)
    axes[1].set_xlim(-0.55, 2.55)
    axes[1].set_ylim(0, 0.56)
    fmt_comma(axes[1], "y", 1)
    hh, ll = axes[0].get_legend_handles_labels()
    fig.legend(hh, ll, loc="upper center", ncol=2, fontsize=9.5, bbox_to_anchor=(0.5, 1.05))
    fsave(fig, "3_articles_model")


ALL = {f.__name__: f for f in (rating_factors, ideas_hypotheses, pipeline_candidate, corpora, annotation_protocol,
                               events_scheme, attribution, claim_matching, m4_arch, corpus_channels, agreement,
                               natural_pairs, h1_effects, h6_selectivity, articles_model)}


# ================================================================ РИСУНКИ v2 З ОНОВЛЕНИМИ ПІДПИСАМИ
def _exec_v2(name, reps, call=None):
    """Виконує код рисунка v2 з заміною написів (терміни й номери формул v3) і збереженням у теку v3."""
    path = V2SRC / "acad" / name
    src = path.read_text(encoding="utf-8")
    for a, b in reps:
        assert a in src, (name, a)
        src = src.replace(a, b)
    imp = "from _acad import *  # noqa: E402,F403"
    assert imp in src
    src = src.replace(imp, imp + "\nsave = lambda fig, name, chapter=None: __fs(fig, name)")
    ns = {"__file__": str(path), "__name__": "v2_patched", "__fs": fsave}
    exec(compile(src, str(path), "exec"), ns)
    for f in call or ():
        ns[f]()


def v2_schemes():
    _exec_v2("schemes.py", [("мов ярлика не виявляє", "мов зміщення не виявляє"), ("ярлик λ_ℓ", "зміщення λ_ℓ"),
                            ("(2.18)", "(2.11)"),
                            ("FPR нейтральних текстів: ru вищий за uk", "Хибні спрацювання: ru частіше, ніж uk")],
             call=("shortcut", "dag", "shadow"))


def v2_post_path():
    _exec_v2("2_post_path.py", [("мовно-збалансована база (2.13)", "база з рівною вагою мов (2.5)"),
                                (r'→ сигнал $x^{\mathrm{adj}}$ (2.11)', r'→ оцінка $x^{\mathrm{adj}}$ (2.7)'),
                                ("Агрегація (2.20)", "Агрегація (2.13)"),
                                ("→ оцінка 0–100, інтервал (2.8)", "→ індекс 0–100, 90 % інтервал"),
                                ("→ ймовірності 10 технік, $k_1$", "→ ймовірності 10 технік, $x_i$"),
                                (r'$\mu^{\mathrm{bal}}$', r'$\mu^{\star}$')])


def index_effects(final_sqil=False):
    """3.6 Ефекти групи й мови у варіантах індексу (src: reports/m3_sqi_e/sqi_e_v2_lang_balanced, sqi_e_v3_aug;
    варіант 5 — reports/m3_sqi_e/review_dec_corpus_v2, effects.5_valid з 90 % інтервалом)."""
    base = J("m3_sqi_e/sqi_e_v2_lang_balanced/metrics.json")
    aug = J("m3_sqi_e/sqi_e_v3_aug/metrics.json")
    v5 = J("m3_sqi_e/review_dec_corpus_v2/metrics.json")["effects"]["5_valid"]
    new = {f"H5_{e}_effect_v5": {"coef": v5[e]["coef"], "lo": v5[e]["ci90"][0], "hi": v5[e]["ci90"][1]} for e in ("group", "language")}
    conf = [("1. без поправок (SQI)", base, "raw"), ("2. лише поправка на подію", base, "adjusted"),
            ("3. SQI-L: корекція мови" if final_sqil else "3. лише корекція мови", aug, "raw"), ("4. обидві, база на всіх подіях", aug, "adjusted"),
            ("5. SQI-E (2.13)", new, "v5")]
    fig, axes = plt.subplots(1, 2, figsize=(16.5 * CM, 6.6 * CM), sharey=True)
    hi_row = 2 if final_sqil else 4
    for ax, eff, title in [(axes[0], "group", "а) ефект групи (переліки − ІМІ)"),
                           (axes[1], "language", "б) ефект мови (ru − uk)")]:
        ax.axhspan(hi_row - 0.42, hi_row + 0.42, color=ACC_L, alpha=0.65, zorder=0)
        for y, (lab, d, k) in enumerate(conf):
            e = d[f"H5_{eff}_effect_{k}"]
            ax.errorbar(e["coef"], y, xerr=[[e["coef"] - e["lo"]], [e["hi"] - e["coef"]]], fmt="o",
                        ms=5.2 if y == hi_row else 4.5, mfc=ACC if y == hi_row else "white", mec=INK, mew=0.7,
                        ecolor=INK, elinewidth=0.75, capsize=2.6, capthick=0.75, zorder=3)
            ax.text(e["hi"] + 0.008, y, comma(e["coef"]), va="center", fontsize=10,
                    fontweight="bold" if y == hi_row else "normal")
        ax.axvline(0, color=INK, lw=0.65, zorder=2)
        ax.text(0.5, -0.23, title, transform=ax.transAxes, ha="center", fontsize=11, style="italic")
        fmt_comma(ax, "x")
        axes_style(ax)
    axes[0].set_yticks(range(len(conf)), [c[0] for c in conf])
    axes[0].get_yticklabels()[hi_row].set_fontweight("bold")
    axes[0].tick_params(axis="y", length=0)
    axes[1].tick_params(axis="y", length=0)
    axes[0].invert_yaxis()
    axes[0].set_xlim(-0.02, 0.62)
    axes[1].set_xlim(-0.02, 0.24)
    fsave(fig, "3_index_effects_sqil" if final_sqil else "3_index_effects")


ALL.update({f.__name__: f for f in (v2_schemes, v2_post_path, index_effects)})
def v2_charts():
    """Графіки v2 з позначеннями v3: зсув оцінки під перекладом (без k1), хибні спрацювання (без FPR)."""
    _exec_v2("charts.py", [(r'ax.set_ylabel(r"$\Delta k_1$ (переклад − оригінал)")', 'ax.set_ylabel("зсув оцінки поста (переклад − оригінал)")'),
                           ('ax.set_ylabel("FPR нейтральних текстів, %")', 'ax.set_ylabel("хибні спрацювання на\\nнейтральних текстах, %")')])


ALL["v2_charts"] = v2_charts
def channels_wide(final_sqil=False):
    """3.6 SQI-E каналів: ширший з двох 90 % інтервалів — узгоджений бета-інтервал і блоковий бутстреп за днями
    (src: reports/m3_sqi_e/review_dec_channels_v1/channels.csv — форма (2.13), поправка лише на двомовних подіях)."""
    run, col = ("sqil_channels_v2", "3_lang") if final_sqil else ("review_dec_channels_v1", "5_valid")
    d = pd.read_csv(REP / f"m3_sqi_e/{run}/channels.csv", encoding="utf-8-sig")
    d = d.sort_values(col)
    lo, hi = d[["ci_lo", "block_lo"]].min(axis=1), d[["ci_hi", "block_hi"]].max(axis=1)
    fig, ax = plt.subplots(figsize=(16.5 * CM, 12.6 * CM))
    MK = {"imi_white": "o", "official_list": "s", "unlabeled": "D"}
    for y in range(len(d)):
        if y % 2 == 1:
            ax.axhspan(y - 0.5, y + 0.5, color=ZEBRA, zorder=0)
    for y, (v, a_, b_, g) in enumerate(zip(d[col], lo, hi, d["grp"])):
        ax.errorbar(v, y, xerr=[[v - a_], [b_ - v]], fmt=MK[g], ms=5.0, mfc=GROUP_MK[g], mec=INK, mew=0.65, ecolor=INK,
                    elinewidth=0.65, capsize=2.0, capthick=0.65, zorder=3)
    ax.set_yticks(range(len(d)), d["channel"], fontsize=9.5)
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.6, len(d) - 0.4)
    ax.set_xlabel(("SQI-L" if final_sqil else "SQI-E") + " (0–100), відрізки – 90 % інтервал")
    axes_style(ax)
    ax.legend(handles=[Line2D([], [], ls="", marker=MK[g], mfc=GROUP_MK[g], mec=INK, mew=0.65, ms=5.5, label=GROUP_UK[g])
                       for g in ("imi_white", "official_list", "unlabeled")], loc="lower right", frameon=True,
              facecolor="white", edgecolor=GRID, framealpha=0.95)
    fsave(fig, "3_channels_sqi_l" if final_sqil else "3_channels_sqi_e")


ALL["channels_wide"] = channels_wide

def post_path_sqil():
    """3.8 Остаточний конвеєр з індексом SQI-L: поправка на подію не входить в оцінку джерела (база: 2_post_path.py)."""
    path = Path(__file__).resolve().parent / "base/acad/2_post_path.py"
    src = path.read_text(encoding="utf-8")
    a, b = src.index('model(0, 1, "M3"'), src.index("model(1, 0,")
    src = src[:a] + '''model(0, 1, "M3", "multilingual-e5-base", "теми новин; не в індексі", "→ подія та її джерела", fill=LIGHT)
model(0, 3, "SQI-L", "Агрегація (2.4)", "емпірико-баєсова модель", "→ індекс 0–100, 90 % інтервал",
      fill=ACC_L, edge=ACC, lw=1.0)
''' + src[b:]
    a, b = src.index("# стрілки лівої колонки"), src.index("# перевірка: жоден напис")
    src = src[:a] + '''x0 = CX[0] - BW / 2
xe = x0 - PAD / 2
ax.plot([x0, xe, xe], [ROWS[0], ROWS[0], ROWS[3]], color=INK, lw=LW, solid_joinstyle="miter", zorder=1)
arrow(ax, (xe, ROWS[3]), (x0, ROWS[3]))
ax.text(CX[0], ROWS[2], r"оцінка поста $f^{+}$ з корекцією мови", fontsize=10.5, ha="center", va="center")

''' + src[b:]
    for x, y in (("в оцінку джерела SQI-E", "в оцінку джерела SQI-L"), (r"→ ймовірності 10 технік, $k_1$", r"→ ймовірності 10 технік, $x_i$")):
        assert x in src, x
        src = src.replace(x, y)
    imp = "from _acad import *  # noqa: E402,F403"
    src = src.replace(imp, imp + "\nsave = lambda fig, name, chapter=None: __fs(fig, '2_post_path_sqil')")
    exec(compile(src, str(path), "exec"), {"__file__": str(path), "__name__": "sqil", "__fs": fsave})


def index_effects_sqil():
    index_effects(final_sqil=True)


def channels_sqil():
    channels_wide(final_sqil=True)


ALL.update({f.__name__: f for f in (post_path_sqil, index_effects_sqil, channels_sqil)})

if __name__ == "__main__":
    for k in (sys.argv[1:] or ALL):
        ALL[k]()

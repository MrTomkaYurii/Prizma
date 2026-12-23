"""Схеми записки v2 в академічному стилі (_acad.py): точна сітка в сантиметрах (реальний розмір друку),
Times New Roman 10–11 пт, ортогональні стрілки, автоматична перевірка виходу тексту за межі блоків.
Запуск: python schemes.py [назва ...] → diploma/src/figures/acad/*.png"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _acad import *  # noqa: E402,F403

OUT = "acad"


class D:
    """Полотно схеми з реєстром блоків для перевірки тексту."""

    def __init__(self, w, h):
        self.fig, self.ax = canvas(w, h)
        self.checks = []

    def node(self, x, y, w, h, lines, fill="white", edge=INK, lw=LW, align="center", dash=None, r=0.05, size=11):
        """lines: рядок або список (текст, стиль); стиль: 'n' звичайний, 'b' жирний, 'i' курсив, 's' дрібний."""
        box(self.ax, x, y, w, h, fill=fill, edge=edge, lw=lw, r=r, dash=dash)
        if isinstance(lines, str):
            lines = [(t, "n") for t in lines.split("\n")]
        n = len(lines)
        step = 0.42 if size >= 11 else 0.38
        for k, (t, st) in enumerate(lines):
            yy = y + (n - 1) / 2 * step - k * step
            kw = dict(fontsize=size if st in "nbi" else size - 1, va="center", zorder=4)
            if st == "b":
                kw["fontweight"] = "bold"
            if st in "is":
                kw.update(style="italic", color=DARK)
            if align == "center":
                a = self.ax.text(x, yy, t, ha="center", **kw)
            else:
                a = self.ax.text(x - w / 2 + 0.22, yy, t, ha="left", **kw)
            self.checks.append((a, x - w / 2 + 0.08, x + w / 2 - 0.08, t))
        return (x, y, w, h)

    def path(self, pts, label=None, lpos=None, color=INK, dash=None, head=True, size=10, ha="left", lbox=False):
        """Ортогональна (або пряма) ламана з вістрям на кінці; label у точці lpos=(x, y)."""
        xs, ys = zip(*pts)
        if len(pts) > 2:
            self.ax.plot(xs[:-1], ys[:-1], color=color, lw=LW, linestyle=dash or "solid", solid_joinstyle="miter",
                         zorder=1)
        arrow(self.ax, pts[-2], pts[-1], color=color, dash=dash, style="-|>" if head else "-")
        if label:
            kw = dict(bbox=dict(fc="white", ec="none", pad=1.2)) if lbox else {}
            self.ax.text(*lpos, label, fontsize=size, va="center", ha=ha, color=color, zorder=4, **kw)

    def text(self, x, y, s, **kw):
        kw.setdefault("fontsize", 10.5)
        kw.setdefault("ha", "center")
        kw.setdefault("va", "center")
        return self.ax.text(x, y, s, **kw)

    def frame(self, x0, y0, x1, y1, title=None, where="top"):
        box(self.ax, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, fill="none", edge=GRAY, lw=0.6,
            dash=(0, (3, 2)), r=0.0)
        if title:
            if where == "top":
                self.ax.text(x0 + 0.2, y1 - 0.3, title, fontsize=10.5, style="italic", color=DARK, va="center")
            else:
                self.ax.text((x0 + x1) / 2, y0 - 0.35, title, fontsize=10.5, style="italic", ha="center", va="center")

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
        save(self.fig, name, chapter=OUT)


def T(x, s):  # точка зі зручним записом
    return (x, s)


# ---------------------------------------------------------------- 1.1 екосистема Telegram
def ecosystem():
    d = D(16.5, 9.9)
    cw, ch = 4.6, 1.2
    XL, XM, XA = 2.75, 8.25, 13.75
    R = [8.7, 7.0, 5.3, 3.6]
    for x, t in ((XL, "Першоджерела"), (XM, "Канали-посередники в Telegram"), (XA, "Споживання")):
        d.text(x, 9.6, t, style="italic", color=DARK)
    d.node(XL, R[0], cw, ch, "Сайти онлайн-видань", fill=LIGHT)
    d.node(XL, R[1], cw, ch, "Офіційні канали\n(органи влади, ЗСУ)", fill=LIGHT)
    d.node(XM, R[0], cw, ch, "Канали редакцій\n(білий список ІМІ)")
    d.node(XM, R[1], cw, ch, "Агрегатори новин\n(без власних редакцій)")
    d.node(XM, R[2], cw, ch, "Анонімні канали")
    d.node(XM, R[3], cw, ch, "Канали з переліків\nСБУ/РНБО")
    aw, ah = 4.0, R[0] - R[3] + ch
    au = d.node(XA, (R[0] + R[3]) / 2, aw, ah, [("Аудиторія:", "b"), ("читання,", "n"), ("пересилання", "n")],
                fill=ACC_L, edge=ACC, lw=1.0)
    yfc = 1.35
    fc = d.node(XA, yfc, aw, ch, "Фактчекери", fill=LIGHT)
    xl_r, xm_l, xm_r, xa_l = XL + cw / 2, XM - cw / 2, XM + cw / 2, XA - aw / 2
    d.path([(xl_r, R[0]), (xm_l, R[0])], "анонс", ((xl_r + xm_l) / 2, R[0] + 0.25), dash=(0, (4, 2)), ha="center")
    d.path([(xl_r, R[1]), (xm_l, R[1])])
    d.path([(XM, R[3] + ch / 2), (XM, R[2] - ch / 2)], "передрук, переклад", (XM + 0.15, (R[2] + R[3]) / 2), color=RED,
           dash=(0, (5, 1.8, 1.2, 1.8)) if GRAY_MODE else None)
    d.path([(XM, R[2] + ch / 2), (XM, R[1] - ch / 2)], "пересилання", (XM + 0.15, (R[1] + R[2]) / 2))
    for r in R:
        d.path([(xm_r, r), (xa_l, r)])
    yb, yt = au[1] - ah / 2, yfc + ch / 2
    d.path([(XA - 0.7, yb), (XA - 0.7, yt)], "сигнали", (XA - 0.82, (yb + yt) / 2), size=10, ha="right")
    d.path([(XA + 0.5, yt), (XA + 0.5, yb)], "спростування", (XA + 0.62, (yb + yt) / 2), dash=(0, (4, 2)), size=10)
    d.save("1_telegram_ecosystem")


# ---------------------------------------------------------------- 1.3 сирий рейтинг як суміш
def rating_mixture():
    d = D(16.5, 6.4)
    XL, XM, XR = 3.3, 9.6, 14.15
    R = [5.5, 4.1, 2.7, 1.3]
    items = [("Поведінка джерела", "цільова величина", ACC_L, ACC), ("Склад подій", "тематика висвітлення", "white", INK),
             ("Склад мов", "мовний ярлик детектора", "white", INK), ("Обсяг даних", "випадкова похибка", "white", INK)]
    if SLIDES:  # слайди: формулювання в термінах технік (рішення автора 09.11.2026); записку не змінюємо
        items = [("Техніки самого джерела", "цільова величина", ACC_L, ACC), ("Подія", "техніки, типові для події", "white", INK),
                 ("Мова", "зміщення детектора", "white", INK), ("Обсяг даних", "випадкова похибка", "white", INK)]
    for y, (a, b, f, e) in zip(R, items):
        d.node(XL, y, 5.8, 1.05, [(a, "n"), (b, "i")], fill=f, edge=e, lw=1.0 if e == ACC else LW)
    mid = (R[0] + R[3]) / 2
    if SLIDES:
        xm = d.node(XM, mid, 4.0, 1.4, "Оцінки технік\nу постах")
        xr = d.node(XR, mid, 4.1, 1.4, [("Рейтинг надійності", "b"), ("без поправок", "i")], fill=LIGHT)
    else:
        xm = d.node(XM, mid, 4.0, 1.4, "Оцінки публікацій\nдетектором")
        xr = d.node(XR, mid, 4.1, 1.4, [("Сирий рейтинг", "b"), ("середнє за джерелом", "i")], fill=LIGHT)
    xbus = XL + 2.9 + 0.55
    for y in R:
        d.ax.plot([XL + 2.9, xbus], [y, y], color=INK, lw=LW)
    d.ax.plot([xbus, xbus], [R[3], R[0]], color=INK, lw=LW)
    d.path([(xbus, mid), (XM - 2.0, mid)])
    d.path([(XM + 2.0, mid), (XR - 2.05, mid)])
    d.save("1_rating_mixture")


# ---------------------------------------------------------------- 1.4 механізм мовного ярлика
def shortcut():
    d = D(16.5, 9.0)
    X, W, H = 6.0, 6.6, 1.15
    R = [8.15, 6.65, 5.15, 3.4, 1.65]
    n0 = d.node(X, R[0], W, H, [("Навчальні дані UNLP 2025:", "n"), ("маніпулятивних uk 61,9 %, ru 75,5 %", "n")], fill=LIGHT)
    d.node(X, R[1], W, H, "Кореляція «мова – мітка»")
    d.node(X, R[2], W, H, "Детектор засвоює мову як ознаку")
    d.node(X, R[3], W, H, "Завищена ймовірність маніпуляції")
    d.node(X, R[4], W, H, [("Нижчий рейтинг", "b"), ("російськомовних джерел", "n")], fill=ACC_L, edge=ACC, lw=1.0)
    for a, b in zip(R[:-1], R[1:]):
        d.path([(X, a - H / 2), (X, b + H / 2)])
    nx = 13.0
    d.node(nx, R[3], 5.6, H, "Нейтральний текст\nросійською мовою", fill=LIGHT)
    d.path([(nx - 2.8, R[3]), (X + W / 2, R[3])])
    d.node(nx, R[2], 5.6, H, [("Тест з тим самим розподілом", "i"), ("мов ярлика не виявляє", "i")], dash=(0, (3, 2)),
           edge=GRAY, lw=0.6)
    d.ax.plot([X + W / 2, nx - 2.8], [R[2], R[2]], color=GRAY, lw=0.6, linestyle=(0, (3, 2)))
    d.save("1_shortcut_mechanism")


# ---------------------------------------------------------------- 1.5 позиціонування робіт
def positioning():
    d = D(16.5, 7.0)
    x0, xc1, xc2 = 3.3, 7.95, 13.35
    cw, chh = 5.2, 2.15
    y1, y2 = 4.55, 2.2
    d.text(xc1, 6.25, "Оцінка окремого тексту", fontweight="bold", fontsize=11)
    d.text(xc2, 6.25, "Оцінка цілого джерела", fontweight="bold", fontsize=11)
    d.text(x0 - 0.1, y1, "Є контроль\nмови / події", ha="right", fontweight="bold", fontsize=11)
    d.text(x0 - 0.1, y2, "Немає контролю\nмови й події", ha="right", fontweight="bold", fontsize=11)
    d.node(xc1, y1, cw, chh, [("Контроль зміщень у тексті", "b"),
                             ("пари текстів (Kaushik, 2020),", "i"),
                             ("одна подія (Mor-Lan, 2025)", "i"),
                             ("не оцінюють джерело", "n")], fill="white")
    d.node(xc2, y1, cw, chh, [("Ця робота («ПРИЗМА»)", "b"),
                             ("рейтинг джерела за техніками", "n"),
                             ("+ перевірка мови й події", "n"),
                             ("+ 90 % інтервали довіри", "n")], fill=ACC_L, edge=ACC, lw=1.0)
    d.node(xc1, y2, cw, chh, [("Детектори технік у тексті", "b"),
                             ("SemEval-2020/23, UNLP 2025,", "i"),
                             ("LLM-детектори пропаганди", "i"),
                             ("без оцінки джерела й мови", "n")], fill=LIGHT)
    d.node(xc2, y2, cw, chh, [("Рейтинги медіа та доменів", "b"),
                             ("профілювання (Baly, 2018),", "i"),
                             ("LLM-рейтинги (Yang, 2025)", "i"),
                             ("не контролюють мову й подію", "n")], fill=LIGHT)
    d.save("1_positioning")


# ---------------------------------------------------------------- 2.1 причинна схема (DAG)
def dag():
    d = D(16.5, 9.2)
    W, H = 4.8, 1.1
    xs = [3.0, 8.25, 13.5]
    R = [8.35, 6.45, 4.55, 2.65, 0.85]
    S = d.node(xs[1], R[0], W, H, [("Джерело s", "b"), ("поведінка θ_s", "i")], fill=ACC_L, edge=ACC, lw=1.0)
    E = d.node(xs[0], R[1], W, H, [("Вибір подій", "n"), ("тематика η_e", "i")])
    L = d.node(xs[1], R[1], W, H, [("Мова публікації", "n"), ("ℓ = uk або ru", "i")])
    Dd = d.node(xs[2], R[1], W, H, [("Навчальні дані", "n"), ("кореляція мова – мітка", "i")], fill=LIGHT)
    M = d.node(xs[0], R[2], W, H, "Реальна маніпулятивність\nтексту")
    F = d.node(xs[2], R[2], W, H, [("Детектор f", "n"), ("ярлик λ_ℓ", "i")])
    X = d.node(xs[1], R[3], W, H, "Оцінка публікації x_i")
    Q = d.node(xs[1], R[4], W, H - 0.15, "Рейтинг джерела SQI_s", fill=LIGHT)
    # заміна підписів на математичні (після перевірки ширини простих рядків)
    for a, lo, hi, t in d.checks:
        a.set_text(t.replace("θ_s", r"$\theta_s$").replace("η_e", r"$\eta_e$").replace("λ_ℓ", r"$\lambda_\ell$")
                   .replace("x_i", r"$x_i$").replace("SQI_s", r"SQI$_s$").replace("ℓ =", r"$\ell$ =")
                   .replace("Джерело s", r"Джерело $s$").replace("Детектор f", r"Детектор $f$"))
    h = H / 2
    d.path([(xs[1] - W / 2, R[0] + 0.25), (xs[0], R[0] + 0.25), (xs[0], R[1] + h)])
    d.path([(xs[1] - W / 2, R[0] - 0.25), (0.3, R[0] - 0.25), (0.3, R[2]), (xs[0] - W / 2, R[2])])
    d.path([(xs[1], R[0] - h), (xs[1], R[1] + h)])
    d.path([(xs[0], R[1] - h), (xs[0], R[2] + h)])
    d.path([(xs[2], R[1] - h), (xs[2], R[2] + h)], color=RED, dash=(0, (5, 1.8, 1.2, 1.8)))
    d.path([(xs[0], R[2] - h), (xs[0], R[3]), (xs[1] - W / 2, R[3])])
    d.path([(xs[2], R[2] - h), (xs[2], R[3]), (xs[1] + W / 2, R[3])])
    d.path([(xs[1], R[1] - h), (xs[1], R[3] + h)], r"$\lambda_\ell$", (xs[1] + 0.16, R[2] + 0.1), color=RED,
           dash=(0, (5, 1.8, 1.2, 1.8)))
    xg = (xs[0] + W / 2 + xs[1] - W / 2) / 2
    d.path([(xs[0] + W / 2, R[1] - 0.25), (xg, R[1] - 0.25), (xg, R[3] + 0.25), (xs[1] - W / 2, R[3] + 0.25)],
           r"$\eta_e$", (xg + 0.1, R[2] + 0.1), color=ACC, dash=(0, (4, 2)))
    d.path([(xs[1], R[3] - h), (xs[1], R[4] + (H - 0.15) / 2)])
    d.checks = []
    d.save("2_dag_source_score")


# ---------------------------------------------------------------- 2.2 «тінь» мови
def shadow():
    d = D(16.5, 8.4)
    X, W, H = 8.25, 9.4, 1.1
    R = [7.6, 6.05, 4.5, 2.95, 1.4]
    rows = [([("Частки маніпулятивних текстів у даних UNLP 2025:", "n"), ("uk 61,9 %, ru 75,5 %", "n")], LIGHT),
            ("Апріорні шанси: uk 1,62, ru 3,09", "white"),
            ([("Зсув логіта для однакового змісту (2.18):", "n"), ("ln(3,09 / 1,62) ≈ 0,64", "n")], "white"),
            ([("Нейтральний російськомовний текст", "n"), ("частіше перетинає поріг рішення", "n")], "white"),
            ([("FPR нейтральних текстів: ru вищий за uk", "b")], ACC_L)]
    for y, (lines, f) in zip(R, rows):
        d.node(X, y, W, H, lines, fill=f, edge=ACC if f == ACC_L else INK, lw=1.0 if f == ACC_L else LW)
    for a, b in zip(R[:-1], R[1:]):
        d.path([(X, a - H / 2), (X, b + H / 2)])
    d.save("2_shadow")


# ---------------------------------------------------------------- 2.3 корекція мовного ярлика
def augmentation():
    d = D(16.5, 7.4)
    d.frame(0.3, 3.95, 16.2, 7.1, "навчання (лише навчальна частина фолду)")
    d.frame(0.3, 0.3, 16.2, 3.45, "перевірка на даних, яких модель не бачила")
    y1, H, g = 5.2, 1.15, 0.5
    ws = [3.7, 3.3, 3.5, 3.3]
    g = 0.45
    xs, x = [], 0.6
    for w in ws:
        xs.append(x + w / 2)
        x += w + g
    d.node(xs[0], y1, ws[0], H, [("Навчальні тексти D", "n"), ("uk і ru з мітками", "i")], fill=LIGHT)
    d.node(xs[1], y1, ws[1], H, [("Переклад NLLB", "n"), ("uk → ru, ru → uk", "i")])
    d.node(xs[2], y1, ws[2], H, r"$D^{+} = D \cup \{(g(x),\,y)\}$")
    d.node(xs[3], y1, ws[3], H, [("Донавчання", "n"), ("→ детектор f⁺", "n")], fill=ACC_L, edge=ACC, lw=1.0)
    for k in range(3):
        d.path([(xs[k] + ws[k] / 2, y1), (xs[k + 1] - ws[k + 1] / 2, y1)])
    d.path([(xs[0], y1 + H / 2), (xs[0], 6.35), (xs[2], 6.35), (xs[2], y1 + H / 2)])
    y2 = 1.45
    xt = [3.15, 8.25, 13.35]
    tx = [[("Закритий тест UNLP", "n"), ("якість на оригіналах", "i")],
          [("Переклад M2M-100", "n"), ("інший перекладач", "i")],
          [("Природні пари uk / ru", "n"), ("переклала редакція", "i")]]
    for x_, t in zip(xt, tx):
        d.node(x_, y2, 4.5, H, t)
    ybus = 2.6
    d.ax.plot([xs[3], xs[3]], [y1 - H / 2, ybus], color=INK, lw=LW)
    d.ax.plot([xt[0], xs[3]], [ybus, ybus], color=INK, lw=LW)
    for x_ in xt:
        d.path([(x_, ybus), (x_, y2 + H / 2)])
    for a_, lo, hi, t in d.checks:
        if "f⁺" in t:
            a_.set_text(r"→ детектор $f^{+}$")
    d.checks = [c_ for c_ in d.checks if "cup" not in c_[3]]
    d.save("2_augmentation")


# ---------------------------------------------------------------- 2.4 послідовність обчислення SQI-E
def sqi_flow():
    steps = [("Оцінки публікацій детектором M1 після корекції ярлика", r"$f^{+}$, $k_1$", "(2.19)"),
             ("Кластеризація подій M3: e5, поріг 0,92, вікно 48 год", r"$e(i)$", "(2.9)"),
             ("Середнє інших джерел події за мовами, рівні ваги", r"$\mu^{\mathrm{bal}}_{-s}$", "(2.13)"),
             ("Згладжування до середнього корпусу, k = 3", r"$\mu^{\star}_{-s}$", "(2.10)"),
             ("Надлишкова маніпулятивність і скоригований сигнал", r"$r_i$, $x^{\mathrm{adj}}_i$", "(2.11)"),
             ("Ваги давності, період напіврозпаду 30 діб", r"$\omega_i$", "(2.4)"),
             ("Емпірико-баєсове згладжування", r"$n_0 = \sigma^2_w / \tau^2_b$", "(2.7)"),
             ("Індекс SQI-E і 90 % інтервал", r"$\mathrm{SQI\text{-}E}_s$", "(2.20), (2.8)")]
    n = len(steps)
    H, G = 0.82, 0.32
    h_tot = n * H + (n - 1) * G + 0.9
    d = D(16.5, h_tot)
    x0, x1 = 0.35, 16.15
    cn, cf = 0.9, 3.2            # ширини колонок: номер і формула
    d.text(x0 + cn / 2, h_tot - 0.3, "№", fontweight="bold")
    d.text((x0 + cn + x1 - cf - 1.6) / 2, h_tot - 0.3, "крок", fontweight="bold")
    d.text(x1 - cf - 0.8, h_tot - 0.3, "величина", fontweight="bold")
    d.text(x1 - cf / 2 + 0.5, h_tot - 0.3, "формула", fontweight="bold")
    for k, (txt, sym, ref) in enumerate(steps):
        y = h_tot - 0.75 - H / 2 - k * (H + G)
        last = k == n - 1
        d.node((x0 + x1) / 2, y, x1 - x0, H, "", fill=ACC_L if last else ("white" if k % 2 else LIGHT),
               edge=ACC if last else INK, lw=1.0 if last else LW)
        d.text(x0 + cn / 2, y, str(k + 1), fontweight="bold")
        d.ax.plot([x0 + cn] * 2, [y - H / 2, y + H / 2], color=INK, lw=LW * 0.8)
        a = d.ax.text(x0 + cn + 0.2, y, txt, fontsize=10.5, va="center")
        d.checks.append((a, x0 + cn, x1 - cf - 1.75, txt))
        d.text(x1 - cf - 0.8, y, sym, fontsize=10.5)
        d.text(x1 - cf / 2 + 0.5, y, ref, fontsize=10.5)
        if k < n - 1:
            d.path([((x0 + x1) / 2 - 3, y - H / 2), ((x0 + x1) / 2 - 3, y - H / 2 - G)])
    d.save("2_sqi_e_flow")


# ---------------------------------------------------------------- 3.7 офлайн- і онлайн-частини системи
def offline_online():
    d = D(16.5, 9.0)
    d.frame(0.3, 1.55, 8.1, 8.75, "а) офлайн: дослідження й навчання", where="bottom")
    d.frame(8.4, 1.55, 16.2, 8.75, "б) онлайн: живий конвеєр", where="bottom")
    W, H = 6.6, 1.2
    R = [7.85, 6.2, 4.55, 2.9]
    L = [[("Архів даних", "n"), ("пости, статті, спростування, фото", "i")],
         [("Розмітка мовною моделлю", "n"), ("і сліпа перевірка автора", "i")],
         [("Навчання моделей M1–M5", "n"), ("5 фолдів, OOF, калібрування", "i")],
         [("Перевірка гіпотез", "n"), ("звіти метрик, ваги моделей", "i")]]
    Rr = [[("Збирачі", "n"), ("Telegram – 5 хв, сайти – 30 хв", "i")],
          [("Сервіс моделей (FastAPI)", "n"), ("M1–M5 і SQI-L", "i")],
          [("База застосунку (SQLite)", "n"), ("готові результати", "i")],
          [("Застосунок (.NET 10, Blazor)", "n"), ("перегляд і аналіз тексту", "i")]]
    for k, (a, b) in enumerate(zip(L, Rr)):
        d.node(4.2, R[k], W, H, a, fill=ACC_L if k == 2 else "white", edge=ACC if k == 2 else INK,
               lw=1.0 if k == 2 else LW)
        d.node(12.3, R[k], W, H, b, fill=ACC_L if k == 1 else "white", edge=ACC if k == 1 else INK,
               lw=1.0 if k == 1 else LW)
    for x in (4.2, 12.3):
        for a, b in zip(R[:-1], R[1:]):
            d.path([(x, a - H / 2), (x, b + H / 2)])
    d.path([(4.2 + W / 2, R[2]), (8.25, R[2]), (8.25, R[1]), (12.3 - W / 2, R[1])], "ваги", (8.25, (R[1] + R[2]) / 2), ha="center",
           dash=(0, (4, 2)), lbox=True)
    d.save("3_offline_online")


ALL = {"ecosystem": ecosystem, "rating_mixture": rating_mixture, "shortcut": shortcut, "positioning": positioning,
       "dag": dag, "shadow": shadow, "augmentation": augmentation, "sqi_flow": sqi_flow, "offline_online": offline_online}
if __name__ == "__main__":
    for k in (sys.argv[1:] or ALL):
        ALL[k]()

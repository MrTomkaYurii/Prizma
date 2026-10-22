"""Блок-схеми до математичної моделі SQI-E (thesis/chapters/2_design/2_math_model_sqi_e_full.md).
Запуск: python make_figs_model.py  →  figM_1_pipeline.png, figM_2_event_correction.png, figM_3_translation_test.png

Схеми концептуальні: жодних чисел з експериментів, лише оператори, формули й розгалуження моделі.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 13, "text.color": "black",
                     "savefig.dpi": 250, "savefig.bbox": "tight", "savefig.facecolor": "white",
                     "mathtext.fontset": "stix"})
FILL = {"in": "#f1efe8", "op": "#e6f1fb", "fix": "#e1f5ee", "out": "#faeeda", "warn": "#faece7", "dec": "#eeedfe"}


BOXES = []


def box(ax, x, y, w, h, text, kind="op", fs=13, bold_first=True):
    texts = []
    patch = ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=FILL[kind], ec="black", lw=0.9))
    lines = text.split("\n")
    n = len(lines)
    for i, ln in enumerate(lines):
        yy = y + (n - 1) * 0.5 * 0.34 - i * 0.34
        texts.append(ax.text(x, yy, ln, ha="center", va="center", fontsize=fs if i == 0 else fs - 1.5,
                             fontweight="bold" if (i == 0 and bold_first) else "normal"))
    BOXES.append((patch, texts, lines[0]))


def check(fig, name):
    """Перевіряє, що кожен рядок тексту вміщується у свій блок (без перегляду зображення)."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    bad = []
    for patch, texts, title in BOXES:
        pb = patch.get_window_extent(r)
        for t in texts:
            tb = t.get_window_extent(r)
            if tb.x0 < pb.x0 + 2 or tb.x1 > pb.x1 - 2 or tb.y0 < pb.y0 + 1 or tb.y1 > pb.y1 - 1:
                bad.append((title[:40], t.get_text()[:50], round(tb.width - pb.width), round(tb.height - pb.height)))
    print(name, "OK" if not bad else bad)
    BOXES.clear()


def arrow(ax, x1, y1, x2, y2, label=None, lx=0.12, ly=0.0, ha="left"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14, lw=1.0, color="black"))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, fontsize=11.5, ha=ha, va="center")


def fig_pipeline():
    fig, ax = plt.subplots(figsize=(11, 13.5))
    ax.set_xlim(0, 11); ax.set_ylim(0, 15); ax.axis("off")
    X, W = 4.2, 6.2
    steps = [
        (14.2, "Вхід: публікації d з атрибутами (s, t, ℓ, текст)\nподії ε — розбиття публікацій на «одну реальну подію»", "in"),
        (12.5, "Детектор $f_{\\theta^*}$ (донавчений на парах перекладів, (16))\nлогіти $z_k(d)$ для K = 10 технік", "fix"),
        (10.8, "Калібрування Платта $\\mathcal{P}$, (2)–(3), $a_k>0$\n$p_k(d)=\\sigma(a_k z_k(d)+b_k)$", "op"),
        (9.1, "Згортка $g$, (5): $x(d)=\\max_k v_k p_k(d)$\nнижня межа Фреше — Буля ймовірності маніпуляції (5а)", "op"),
        (7.4, "Поправка на подію $\\mathcal{A}_{\\mathcal{E}}$, (17)–(24)\n«без себе», мовне балансування, згладжування $k_0$\n$\\tilde x(d)=\\mathrm{clip}(m+x(d)-\\mu^*_{-s}(e))$", "fix"),
        (5.4, "Агрегація $\\Psi$, (25)–(32)\nвага давності $\\omega(d)$, довіра Бюльмана $Z_s=W_s/(W_s+n_0)$\nапостеріорний бета-інтервал", "fix"),
        (3.5, "Вихід: $\\mathrm{SQI\\text{-}E}_s=100(1-\\hat r_s)$\nінтервал невизначеності, ефективний обсяг $W_s$", "out"),
    ]
    hs = [1.0, 1.0, 1.0, 1.0, 1.35, 1.35, 1.0]
    for (y, t, k), h in zip(steps, hs):
        box(ax, X, y, W, h, t, k, fs=13.5)
    for (y1, _, _), h1, (y2, _, _), h2 in zip(steps[:-1], hs[:-1], steps[1:], hs[1:]):
        arrow(ax, X, y1 - h1 / 2, X, y2 + h2 / 2)
    notes = [(12.5, "усуває мовний ярлик $\\gamma$\n(прилад; твердження 2, 4)"),
             (10.8, "частотний зміст ймовірностей;\nзберігає порядок текстів"),
             (7.4, "усуває частку $w_e$ навантаження\nподії $\\eta_e$ (світ; твердження 5, 5а);\nзахищає від відбілювання"),
             (5.4, "застарілі дані (В-4);\nвипадкові крайні оцінки\nмалих джерел (В-3)")]
    for y, t in notes:
        ax.text(7.55, y, t, fontsize=12, va="center", ha="left")
        ax.plot([X + W / 2 + 0.05, 7.45], [y, y], color="black", lw=0.6, ls=(0, (3, 2)))
    ax.text(X, 2.4, "Модель спостереження (7): $x(d)=m+\\beta_{s(d)}+\\eta_{e(d)}+\\gamma\\lambda(d)+\\varepsilon_d$\n"
                    "мета — $\\beta_s$; зелені блоки усувають сторонні складові", ha="center", fontsize=12.5)
    check(fig, "figM_1_pipeline")
    fig.savefig(os.path.join(OUT, "figM_1_pipeline.png")); plt.close(fig)


def fig_event():
    fig, ax = plt.subplots(figsize=(12, 13))
    ax.set_xlim(0, 12); ax.set_ylim(0, 14.5); ax.axis("off")
    box(ax, 6, 13.6, 7.2, 0.9, "Публікація d джерела s у події e\nсирий сигнал x(d)", "in")
    box(ax, 6, 11.9, 6.0, 1.0, "Чи є в події інші джерела?\n$e_{-s}\\neq\\varnothing$", "dec")
    arrow(ax, 6, 13.15, 6, 12.4)
    box(ax, 1.9, 10.0, 3.4, 1.55, "Ні: $\\mathcal{L}_{e,-s}=\\varnothing$\n$\\mu^{bal}=m,\\ n_{e,-s}=0$\n$\\tilde x(d)=x(d)$ (тв. 6)", "out")
    arrow(ax, 3.0, 11.9, 1.9, 10.8, "ні", lx=-0.45)
    box(ax, 7.2, 10.0, 6.4, 1.0, "Так: розділити інші джерела за мовою\n$e^{(\\mathrm{uk})}_{-s}$, $e^{(\\mathrm{ru})}_{-s}$; множина мов $\\mathcal{L}_{e,-s}$", "op")
    arrow(ax, 7.0, 11.4, 7.2, 10.5, "так")
    box(ax, 7.2, 8.4, 5.4, 0.95, "Скільки мов у групі порівняння?\n$|\\mathcal{L}_{e,-s}|$", "dec")
    arrow(ax, 7.2, 9.5, 7.2, 8.9)
    box(ax, 3.4, 6.5, 5.6, 1.6, "Одна мова\n$\\mu^{bal}=\\mu^{(\\ell)}_{-s}(e)$\nвідбілювання можливе, ярлик маскується\n(п. 5.5; критичне припущення А4)", "warn", fs=12.5)
    box(ax, 9.1, 6.5, 5.2, 1.6, "Дві мови\n$\\mu^{bal}=\\frac{1}{2}(\\mu^{(\\mathrm{uk})}+\\mu^{(\\mathrm{ru})})$\nгрупа порівняння не залежить\nвід мови джерела", "fix", fs=12.5)
    arrow(ax, 6.0, 7.92, 4.2, 7.3, "1", lx=-0.3)
    arrow(ax, 8.4, 7.92, 9.1, 7.3, "2", lx=0.1)
    box(ax, 6.3, 4.4, 7.6, 1.15, "Ефективна кількість порівнянь і частка поправки\n$n_{e,-s}=|\\mathcal{L}_{e,-s}|\\cdot\\min_\\ell|e^{(\\ell)}_{-s}|$,   $w_e=n_{e,-s}/(n_{e,-s}+k_0)$", "op")
    arrow(ax, 3.4, 5.7, 5.2, 4.98); arrow(ax, 9.1, 5.7, 7.6, 4.98)
    box(ax, 6.3, 2.75, 7.6, 1.15, "Згладжений рівень події (22)\n$\\mu^*_{-s}(e)=w_e\\,\\mu^{bal}_{-s}(e)+(1-w_e)\\,m$", "op")
    arrow(ax, 6.3, 3.82, 6.3, 3.33)
    box(ax, 6.3, 1.05, 7.6, 1.2, "Скоригований сигнал (24)\n$\\tilde x(d)=\\mathrm{clip}_{[0,1]}(m+x(d)-\\mu^*_{-s}(e))$\nусунено частку $w_e$ навантаження події; залишок $(1-w_e)\\eta_e$", "out", fs=12.5)
    arrow(ax, 6.3, 2.17, 6.3, 1.65)
    check(fig, "figM_2_event_correction")
    fig.savefig(os.path.join(OUT, "figM_2_event_correction.png")); plt.close(fig)


def fig_translation():
    fig, ax = plt.subplots(figsize=(12.5, 9.5))
    ax.set_xlim(0, 12.5); ax.set_ylim(0, 10); ax.axis("off")
    box(ax, 2.2, 9.0, 3.6, 0.9, "Україномовні тексти\n$\\ell(d)=\\mathrm{uk}$", "in")
    box(ax, 6.25, 9.0, 3.6, 0.9, "Російськомовні тексти\n$\\ell(d)=\\mathrm{ru}$", "in")
    box(ax, 10.3, 9.0, 3.6, 0.9, "Природні пари\nта сама новина uk / ru", "in")
    box(ax, 2.2, 7.1, 3.8, 1.25, "Переклад uk→ru\n$\\Delta_{uk\\to ru}=\\gamma+\\bar\\nu$\n(13)", "op")
    box(ax, 6.25, 7.1, 3.8, 1.25, "Переклад ru→uk\n$\\Delta_{ru\\to uk}=-\\gamma+\\bar\\nu$\n(13)", "op")
    box(ax, 10.3, 7.1, 3.8, 1.25, "Без машинного перекладу\n$\\Delta^{nat}=\\gamma+\\bar\\nu^{ed}$\n(15)", "op")
    for x in (2.2, 6.25, 10.3):
        arrow(ax, x, 8.55, x, 7.73)
    box(ax, 4.2, 4.9, 6.2, 1.5, "Твердження 3, (14)\n$\\hat\\gamma=\\frac{1}{2}(\\Delta_{uk\\to ru}-\\Delta_{ru\\to uk})$ — мовний ярлик\n$\\hat{\\bar\\nu}=\\frac{1}{2}(\\Delta_{uk\\to ru}+\\Delta_{ru\\to uk})$ — артефакт перекладу", "fix", fs=12.5)
    arrow(ax, 2.2, 6.47, 3.3, 5.65); arrow(ax, 6.25, 6.47, 5.2, 5.65)
    box(ax, 1.9, 2.4, 3.6, 1.6, "Стратифікація\nза рівнем $x(d)$\nоднаковий розподіл\nв обох напрямах (14а)", "op", fs=12.5)
    box(ax, 6.3, 2.4, 4.4, 1.6, "Круговий переклад (14б)\n$\\Delta^{rt}\\approx\\bar\\nu_{a\\to b}+\\bar\\nu_{b\\to a}$\nперевірка: $\\Delta^{rt}\\approx2\\hat{\\bar\\nu}$?", "op", fs=12.5)
    box(ax, 10.6, 2.4, 3.4, 1.6, "Узгодженість\n$\\hat\\gamma$ (14) і $\\Delta^{nat}$ (15)\n$\\Rightarrow$ ярлик — властивість\nдетектора", "out", fs=12.5)
    arrow(ax, 3.2, 4.15, 2.2, 3.22); arrow(ax, 5.2, 4.15, 6.0, 3.22)
    arrow(ax, 7.3, 4.9, 10.3, 3.22); arrow(ax, 10.3, 6.47, 10.6, 3.22)
    ax.text(6.25, 0.75, "Протилежні знаки $\\Delta_{uk\\to ru}$ і $\\Delta_{ru\\to uk}$ $\\Rightarrow$ діє ярлик детектора, а не перекладач",
            ha="center", fontsize=12.5)
    check(fig, "figM_3_translation_test")
    fig.savefig(os.path.join(OUT, "figM_3_translation_test.png")); plt.close(fig)


if __name__ == "__main__":
    fig_pipeline(); fig_event(); fig_translation()
    print("Готово:", sorted(f for f in os.listdir(OUT) if f.startswith("figM_")))

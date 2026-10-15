"""Рисунки до розділу 2 (формальна модель SQI). Запуск: python make_figs_ch2.py
Симуляції — ілюстративні (синтетичні дані), фіксоване зерно для відтворюваності."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 13, "text.color": "black",
    "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
    "axes.edgecolor": "black", "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 250, "mathtext.fontset": "stix", "savefig.bbox": "tight", "savefig.facecolor": "white",
})
K, GRID = "black", "#d9d8d3"
S1, S2, S3, S4 = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
L1, L2, L3, L4 = "#e8f1fc", "#fdeee7", "#e5f6ef", "#fdf3d6"
rng = np.random.default_rng(2026)


def box(ax, x, y, w, h, text, fc="white", ec=K, fs=12, bold=False, lw=1.3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.008,rounding_size=0.012", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=K,
            fontweight="bold" if bold else "normal", linespacing=1.2)


def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=K, lw=1.3))


def save(fig, name):
    fig.savefig(os.path.join(OUT, name)); plt.close(fig)


# ---------- Рис. 2.1 Схема методу ----------
def fig_method():
    fig, ax = plt.subplots(figsize=(8.6, 7.6)); ax.set_xlim(-0.02, 1.02); ax.set_ylim(0, 1.0); ax.axis("off")
    ax.text(0.5, 0.995, "Рівень повідомлення $p$", ha="center", va="top", fontsize=13, fontweight="bold")
    sig = [("$k_1$ техніки\n(× ваги $v_j$)", L1, S1), ("$k_2$ фрагменти", L1, S1), ("$k_3$–$k_5$\nзображення", L2, S2),
           ("$k_6$ підтвер-\nдження події", L3, S3), ("$k_8$ збіг зі\nспростуванням", L3, S3)]
    w, g = 0.18, 0.025
    for i, (t, fc, ec) in enumerate(sig):
        x = i * (w + g) + 0.005
        box(ax, x, 0.84, w, 0.10, t, fc=fc, ec=ec, fs=11.5)
        arrow(ax, x + w / 2, 0.84, x + w / 2, 0.79)
    box(ax, 0.005, 0.71, 0.99, 0.075, r"Калібрування:   $\tilde{x}_k(p)=\sigma\left(z_k(p)/T_k\right)$", fc="#f3f2ee", fs=13)
    arrow(ax, 0.5, 0.71, 0.5, 0.675)
    box(ax, 0.005, 0.595, 0.99, 0.075, r"Вага повідомлення:   $\omega(p)=\pi(p)\cdot e^{-\lambda\,(t-t_p)}$   (релевантність × свіжість)", fc="#f3f2ee", fs=13)
    arrow(ax, 0.5, 0.595, 0.5, 0.505)
    ax.text(0.5, 0.56, "Рівень джерела $s$", ha="center", va="center", fontsize=13, fontweight="bold",
            bbox=dict(fc="white", ec="none", pad=2), zorder=5)
    box(ax, 0.005, 0.395, 0.99, 0.105, "Байєсівське згладжування (емпіричний Баєс):\n" + r"$\hat{r}_k(s,t)=\left(\alpha_k+\Sigma_i \omega_i\,\tilde{x}_k(p_i)\right)\,/\,\left(\alpha_k+\beta_k+\Sigma_i \omega_i\right)$", fc=L1, ec=S1, fs=13)
    arrow(ax, 0.5, 0.395, 0.5, 0.355)
    box(ax, 0.005, 0.245, 0.99, 0.105, r"Агрегування:   $\mathrm{SQI}(s,t)=100\cdot\left(1-\Sigma_k w_k\,\hat{r}_k(s,t)\right)$" + "\nваги $w_k$: апріорні (рівні) → навчені за еталонами", fc=L1, ec=S1, fs=13)
    for x in (0.15, 0.5, 0.85): arrow(ax, x, 0.245, x, 0.175)
    box(ax, 0.005, 0.03, 0.29, 0.14, "Оцінка SQI\n(0–100)", fs=12.5, bold=True)
    box(ax, 0.355, 0.03, 0.29, 0.14, "Довірчий інтервал\n(бутстреп / Beta)", fs=12.5, bold=True)
    box(ax, 0.705, 0.03, 0.29, 0.14, "Розклад: внесок\n" + r"$\Delta_k$" + " кожного\nкомпонента", fs=12.5, bold=True)
    save(fig, "fig2_1_method.png")


# ---------- Рис. 2.2 Згасання ваги ----------
def fig_decay():
    t = np.linspace(0, 180, 400)
    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    for tau, c, ls in [(7, S2, "-"), (30, S1, "-"), (90, S3, "--")]:
        ax.plot(t, np.exp(-np.log(2) / tau * t), color=c, lw=2.2, ls=ls, label=f"τ = {tau} діб")
    ax.axhline(0.5, color=K, lw=0.8, ls=":"); ax.text(181, 0.5, "0,5", va="center", fontsize=12)
    ax.set_xlabel("Вік повідомлення $t-t_p$, діб"); ax.set_ylabel("Вага за свіжістю")
    ax.set_xlim(0, 180); ax.set_ylim(0, 1.03)
    ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=12.5)
    save(fig, "fig2_2_decay.png")


# ---------- Рис. 2.3 Симуляція: наївне середнє vs байєсівське згладжування ----------
def fig_shrinkage():
    true_r, m0, n0 = 0.30, 0.20, 10.0            # істинний ризик джерела; апріорне середнє; псевдоспостереження
    a0, b0 = m0 * n0, (1 - m0) * n0
    conc = 2.0                                     # велика дисперсія сигналу між постами
    a_sig, b_sig = true_r * conc, (1 - true_r) * conc
    ns = np.array([1, 2, 3, 5, 8, 12, 20, 35, 60, 100, 200, 400])
    R = 4000
    stats = {"naive": [], "bayes": []}
    for n in ns:
        x = rng.beta(a_sig, b_sig, size=(R, n))
        S = x.sum(1)
        naive = S / n
        bayes = (a0 + S) / (a0 + b0 + n)
        for k, v in (("naive", naive), ("bayes", bayes)):
            stats[k].append(np.percentile(v, [5, 50, 95]))
    fig, axs = plt.subplots(1, 2, figsize=(8.2, 3.9), sharey=True)
    for ax, k, title, c in [(axs[0], "naive", "а) Наївне середнє", S2), (axs[1], "bayes", "б) Байєсівське згладжування", S1)]:
        q = np.array(stats[k])
        ax.fill_between(ns, q[:, 0], q[:, 2], color=c, alpha=0.18, lw=0)
        ax.plot(ns, q[:, 1], color=c, lw=2.2, marker="o", ms=4.5)
        ax.plot(ns, q[:, 0], color=c, lw=1, ls="--"); ax.plot(ns, q[:, 2], color=c, lw=1, ls="--")
        ax.axhline(true_r, color=K, lw=1.2, ls=":")
        ax.set_xscale("log"); ax.set_xticks([1, 3, 10, 30, 100, 400]); ax.set_xticklabels(["1", "3", "10", "30", "100", "400"])
        ax.set_title(title, fontsize=13); ax.set_xlabel("Кількість повідомлень джерела")
        ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.set_ylim(0, 1)
    axs[0].set_ylabel(r"Оцінка ризику $\hat{r}$")
    axs[0].text(1.1, true_r + 0.03, "істинне значення 0,30", fontsize=11.5)
    fig.tight_layout()
    save(fig, "fig2_3_shrinkage.png")
    # числа для тексту
    q_n = np.array(stats["naive"]); q_b = np.array(stats["bayes"])
    i3 = list(ns).index(3); i100 = list(ns).index(100)
    print(f"n=3: naive 90%-range {q_n[i3,0]:.2f}–{q_n[i3,2]:.2f} (width {q_n[i3,2]-q_n[i3,0]:.2f}); bayes {q_b[i3,0]:.2f}–{q_b[i3,2]:.2f} (width {q_b[i3,2]-q_b[i3,0]:.2f})")
    print(f"n=100: naive {q_n[i100,0]:.2f}–{q_n[i100,2]:.2f}; bayes {q_b[i100,0]:.2f}–{q_b[i100,2]:.2f}; median bayes {q_b[i100,1]:.3f}")


def worked_example():
    m0, n0 = 0.20, 10.0; a0, b0 = m0 * n0, (1 - m0) * n0
    A = np.array([0.90, 0.80, 0.95]); nB, meanB = 200, 0.60
    rA = (a0 + A.sum()) / (a0 + b0 + len(A)); rB = (a0 + nB * meanB) / (a0 + b0 + nB)
    def beta_ci(a, b):
        from scipy.stats import beta as Bt
        return Bt.ppf(0.05, a, b), Bt.ppf(0.95, a, b)
    try:
        ciA = beta_ci(a0 + A.sum(), b0 + len(A) - A.sum()); ciB = beta_ci(a0 + nB * meanB, b0 + nB - nB * meanB)
    except Exception:
        ciA = ciB = (float("nan"), float("nan"))
    print(f"A naive={A.mean():.3f} bayes={rA:.3f} CI={ciA[0]:.3f}-{ciA[1]:.3f}; B naive={meanB:.3f} bayes={rB:.3f} CI={ciB[0]:.3f}-{ciB[1]:.3f}")


# ---------- Рис. 2.4 Процес формування даних ----------
def fig_data():
    fig, ax = plt.subplots(figsize=(8.8, 7.0)); ax.set_xlim(-0.01, 1.01); ax.set_ylim(0, 1); ax.axis("off")
    # колонка А — зовнішні еталони
    ax.text(0.17, 0.99, "А. Зовнішні експертні\nеталони", ha="center", va="top", fontsize=12.5, fontweight="bold")
    ext = ["UNLP 2025 (Texty.org.ua):\nтехніки, фрагменти", "Фактчекери (StopFake,\nVoxCheck): спростування,\nпари «пост — спростування»",
           "MBFC (NELA-GT-2022):\nякість EN-джерел", "Білий список ІМІ;\nпереліки СБУ і РНБО:\nеталон UA-джерел"]
    for i, t in enumerate(ext):
        box(ax, 0.0, 0.73 - i * 0.165, 0.34, 0.135, t, fc=L3, ec=S3, fs=11)
    # колонка Б — панель LLM
    ax.text(0.665, 0.99, "Б. Розмітка панеллю мовних моделей\n(лише там, де еталонів немає)", ha="center", va="top", fontsize=12.5, fontweight="bold")
    steps = [("Стратифікована вибірка постів\n(канали × періоди), 1 500–2 000", "white", K),
             ("Кодова книга: визначення N1–N9,\nрелевантності, приклади", "white", K),
             ("3 моделі різних родин незалежно\n(temperature = 0, JSON + обґрунтування)", L1, S1),
             ("Мітка більшістю (≥ 2 з 3);\nрозбіжності → рішення автора", L1, S1),
             ("Узгодженість: α Кріппендорфа ≥ 0,67", L1, S1)]
    for i, (t, fc, ec) in enumerate(steps):
        y = 0.80 - i * 0.135
        box(ax, 0.43, y, 0.47, 0.105, t, fc=fc, ec=ec, fs=11)
        if i < len(steps) - 1:
            arrow(ax, 0.665, y, 0.665, y - 0.03)
    # колонка В — перевірка автором
    box(ax, 0.43, 0.05, 0.47, 0.12, "В. Вибіркова перевірка автором\n(200 постів): точність панелі,\nаналіз помилок", fc=L4, ec=S4, fs=11.5)
    arrow(ax, 0.665, 0.26, 0.665, 0.17)
    ax.text(0.17, 0.06, "Метадані кожної мітки:\nмодель, версія, промпт, дата", ha="center", va="center", fontsize=11, style="italic")
    save(fig, "fig2_4_data.png")


if __name__ == "__main__":
    fig_method(); fig_decay(); fig_shrinkage(); fig_data(); worked_example(); print("done")

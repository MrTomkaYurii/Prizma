"""Рисунки до розділу 3 (експерименти ядра роботи: H3, H4, SQI-E). Запуск: python make_figs_ch3.py

Усі числа читаються зі звітів у reports/ (нічого не вводиться вручну), тому рисунки завжди відповідають
збереженим результатам. «База» — Gemma 2-2B + LoRA (gemma2_2b_lora_v1), «+ переклади» — та сама модель,
донавчена на оригінал + переклад NLLB (gemma2_2b_lora_aug_v1).
"""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = os.path.dirname(os.path.abspath(__file__))
REP = os.path.join(OUT, "..", "..", "reports")
plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 14, "text.color": "black",
    "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
    "axes.edgecolor": "black", "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 250, "savefig.bbox": "tight", "savefig.facecolor": "white",
})
K, GRID = "black", "#d9d8d3"
BASE, AUG = "#9a9893", "#2a78d6"          # база — сірий, покращення — синій
GRP = {"imi_white": ("#1baf7a", "білий список ІМІ"), "official_list": ("#eb6834", "переліки СБУ/РНБО"),
       "unlabeled": ("#9a9893", "без мітки")}


from matplotlib.ticker import FuncFormatter
COMMA = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−"))


def load(*p):
    with open(os.path.join(REP, *p), encoding="utf-8") as f:
        return json.load(f)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name)); plt.close(fig)


def grid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, lw=0.7); ax.set_axisbelow(True)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(COMMA)


def label_bars(ax, bars, fmt="{:.3f}", dy=0.0):
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + (dy if h >= 0 else -dy), fmt.format(h).replace(".", ","),
                ha="center", va="bottom" if h >= 0 else "top", fontsize=12)


# ---------- Рис. 3.1 Тест перекладу: Δk1 до і після донавчання ----------
def fig_translation():
    base, aug = load("m1_translation", "translation_v1_base_f0", "metrics.json"), \
        load("m1_translation", "translation_v1_aug_f0", "metrics.json")
    keys = [("telegram_uk_to_ru", "Telegram\nuk → ru"), ("telegram_ru_to_uk", "Telegram\nru → uk"),
            ("unlp_uk_to_ru", "UNLP\nuk → ru"), ("unlp_ru_to_uk", "UNLP\nru → uk")]
    x, w = np.arange(len(keys)), 0.36
    fig, ax = plt.subplots(figsize=(9, 5.2))
    for off, res, col, name in ((-w / 2, base, BASE, "база"), (w / 2, aug, AUG, "+ переклади")):
        m = np.array([res[k]["mean_delta_k1"] for k, _ in keys])
        lo = np.array([res[k]["ci90"][0] for k, _ in keys]); hi = np.array([res[k]["ci90"][1] for k, _ in keys])
        bars = ax.bar(x + off, m, w, color=col, label=name, yerr=[m - lo, hi - m], capsize=4, ecolor=K)
        for b, v, l, h in zip(bars, m, lo, hi):
            yy = h + 0.004 if v >= 0 else l - 0.004
            ax.text(b.get_x() + b.get_width() / 2, yy, f"{v:+.3f}".replace(".", ",").replace("-", "−"),
                    ha="center", va="bottom" if v >= 0 else "top", fontsize=12)
    ax.axhline(0, color=K, lw=1)
    ax.set_xticks(x, [l for _, l in keys]); ax.set_ylabel("Δk₁ = k₁(переклад) − k₁(оригінал)")
    ax.legend(frameon=False, loc="lower left"); grid(ax)
    ax.set_title("Тест перекладу: зміна оцінки того самого змісту іншою мовою (90 % ДІ)", fontsize=14)
    save(fig, "fig3_1_translation_test.png")


# ---------- Рис. 3.2 Хибні спрацювання на нейтральних постах і якість ----------
def fig_fpr_quality():
    r = load("m1_translation", "h4_full_eval.json")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.8), gridspec_kw={"width_ratios": [1, 1.25]})
    x, w = np.arange(2), 0.36
    for off, k, col, name in ((-w / 2, "base", BASE, "база"), (w / 2, "aug", AUG, "+ переклади")):
        v = [100 * r[k]["test_fpr_neutral"][l] for l in ("uk", "ru")]
        label_bars(a1, a1.bar(x + off, v, w, color=col, label=name), "{:.1f} %", 0.6)
    a1.set_xticks(x, ["українська", "російська"]); a1.set_ylabel("хибні спрацювання, %")
    a1.set_title("а) нейтральні пости тесту UNLP", fontsize=14); a1.legend(frameon=False, loc="upper left"); grid(a1)
    a1.set_ylim(0, 55)
    cats = [("test_private_macro_f1", "Private"), ("test_uk_macro_f1", "uk"), ("test_ru_macro_f1", "ru")]
    x = np.arange(len(cats))
    for off, k, col in ((-w / 2, "base", BASE), (w / 2, "aug", AUG)):
        v = np.array([r[k][c] for c, _ in cats])
        bars = a2.bar(x + off, v, w, color=col)
        a2.errorbar(x[0] + off, v[0], yerr=[[v[0] - r[k]["test_private_ci_lo"]], [r[k]["test_private_ci_hi"] - v[0]]],
                    color=K, capsize=4, lw=1.2)
        for i, b in enumerate(bars):
            top = r[k]["test_private_ci_hi"] if i == 0 else v[i]
            a2.text(b.get_x() + b.get_width() / 2, top + 0.002, f"{v[i]:.3f}".replace(".", ","), ha="center",
                    va="bottom", fontsize=12)
    d = r["private_diff_aug_minus_base"]
    a2.set_xticks(x, [n for _, n in cats]); a2.set_ylabel("macro-F1 (тест UNLP)"); a2.set_ylim(0.38, 0.5); grid(a2)
    a2.set_title("б) якість: різниця Private {:+.3f} [{:+.3f}; {:+.3f}]".format(d["mean"], *d["ci95"]).replace(".", ",").replace("-", "−"),
                 fontsize=14)
    save(fig, "fig3_2_fpr_quality.png")


# ---------- Рис. 3.3 Ефекти мови й групи в індексі: SQI → SQI-E → + донавчання ----------
def fig_effects():
    old, new = load("m3_sqi_e", "sqi_e_v2_lang_balanced", "metrics.json"), load("m3_sqi_e", "sqi_e_v3_aug", "metrics.json")
    conf = [(old, "raw", "SQI\n(база)"), (old, "adjusted", "SQI-E\n(база)"),
            (new, "raw", "SQI\n(+ переклади)"), (new, "adjusted", "SQI-E\n(+ переклади)")]
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    for ax, eff, title, col in ((axs[0], "language", "а) ефект російської мови (менше — краще)", "#eb6834"),
                                (axs[1], "group", "б) ефект групи «переліки» (більше — краще)", "#1baf7a")):
        c = [m[f"H5_{eff}_effect_{kind}"] for m, kind, _ in conf]
        v = np.array([e["coef"] for e in c])
        err = np.array([[e["coef"] - e["lo"] for e in c], [e["hi"] - e["coef"] for e in c]])
        cols = [BASE, BASE, col, col]
        bars = ax.bar(np.arange(4), v, 0.6, color=cols, yerr=err, capsize=4, ecolor=K)
        for i, b in enumerate(bars):
            ax.text(b.get_x() + b.get_width() / 2, 0.006, f"{v[i]:.3f}".replace(".", ","), ha="center",
                    va="bottom", fontsize=12, color="white", fontweight="bold")
        ax.set_xticks(np.arange(4), [l for _, _, l in conf], fontsize=12.5)
        ax.set_ylabel("коефіцієнт OLS (90 % ДІ)"); ax.set_title(title, fontsize=14); grid(ax); ax.axhline(0, color=K, lw=1)
    save(fig, "fig3_3_index_effects.png")


# ---------- Рис. 3.4 SQI-E каналів: база vs + переклади ----------
def fig_channels():
    def rows(run):
        with open(os.path.join(REP, "m3_sqi_e", run, "sources.csv"), encoding="utf-8-sig") as f:
            return {r["channel"]: r for r in csv.DictReader(f)}
    old, new = rows("sqi_e_v2_lang_balanced"), rows("sqi_e_v3_aug")
    ch = sorted(new, key=lambda c: float(new[c]["SQI_E"]))
    fig, ax = plt.subplots(figsize=(9, 10))
    y = np.arange(len(ch))
    for i, c in enumerate(ch):
        a, b = float(old[c]["SQI_E"]), float(new[c]["SQI_E"])
        col = GRP[new[c]["grp"]][0]
        ax.plot([a, b], [i, i], color=GRID, lw=2, zorder=1)
        ax.scatter(a, i, s=40, facecolor="white", edgecolor=col, lw=1.5, zorder=2)
        ax.scatter(b, i, s=55, color=col, zorder=3)
    labels = [f"{c} ({100 * float(new[c]['share_ru']):.0f} % ru)" for c in ch]
    ax.set_yticks(y, labels, fontsize=11.5); ax.set_xlabel("SQI-E (0–100, більше — надійніше)"); grid(ax, "x")
    for g, (col, name) in GRP.items():
        ax.scatter([], [], color=col, s=55, label=name)
    ax.scatter([], [], facecolor="white", edgecolor=K, s=40, label="○ база  ● + переклади")
    ax.legend(frameon=False, loc="lower right", fontsize=12)
    ax.set_title("SQI-E каналів до і після донавчання на перекладах", fontsize=14)
    save(fig, "fig3_4_channels_sqi_e.png")


# ---------- Рис. 3.5 Криві навчання: val macro-F1 за епохами ----------
def fig_learning():
    fig, axs = plt.subplots(1, 5, figsize=(14, 3.8), sharey=True)
    for run, col, name in (("gemma2_2b_lora_v1", BASE, "база"), ("gemma2_2b_lora_aug_v1", AUG, "+ переклади")):
        h = load("m1_text", run, "run.json")["histories"]
        for f in range(5):
            hh = h.get(f"fold{f}")
            if hh:
                axs[f].plot(hh["epoch"], hh["val_macro_f1"], "-o", color=col, lw=2, label=name)
    for f, ax in enumerate(axs):
        ax.set_title(f"фолд {f}", fontsize=14); ax.set_xlabel("епоха"); ax.set_xticks([1, 2, 3]); grid(ax)
    axs[0].set_ylabel("val macro-F1"); axs[0].legend(frameon=False, fontsize=12)
    save(fig, "fig3_5_learning_curves.png")


# ---------- Рис. 3.6 Природні пари перекладів: k1(ru) − k1(uk) ----------
def fig_natural_pairs():
    m = load("m1_translation", "natural_pairs_v2", "metrics.json")["by_threshold"]
    models = [("baseline_tfidf_fold0", "TF-IDF", "#dcdad4"), ("xlmr_large_v1_fold0", "XLM-R", "#c3c1bb"),
              ("gemma2_2b_lora_v1_fold0", "Gemma база", BASE), ("gemma2_2b_lora_aug_v1_fold0", "Gemma + переклади", AUG)]
    thrs = list(m)
    x, w = np.arange(len(thrs)), 0.2
    fig, ax = plt.subplots(figsize=(9.5, 5))
    for i, (key, name, col) in enumerate(models):
        if key not in m[thrs[0]]:
            continue
        v = np.array([m[t][key]["mean_k1_ru_minus_uk"] for t in thrs])
        lo = np.array([m[t][key]["ci90"][0] for t in thrs]); hi = np.array([m[t][key]["ci90"][1] for t in thrs])
        bars = ax.bar(x + (i - 1.5) * w, v, w, color=col, label=name, yerr=[v - lo, hi - v], capsize=3, ecolor=K)
        for b, val, h in zip(bars, v, hi):
            ax.text(b.get_x() + b.get_width() / 2, h + 0.003, f"{val:+.3f}".replace(".", ",").replace("-", "−"),
                    ha="center", va="bottom", fontsize=9.5)
    ax.set_xticks(x, [f"поріг {t.replace('.', ',')}\n({m[t]['pairs']} пар)" for t in thrs])
    ax.set_ylabel("k₁(ru) − k₁(uk), 90 % ДІ"); ax.axhline(0, color=K, lw=1); grid(ax)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=4)
    ax.set_title("Природні пари: та сама новина двома мовами в різних каналах", fontsize=14)
    save(fig, "fig3_6_natural_pairs.png")


if __name__ == "__main__":
    fig_translation(); fig_fpr_quality(); fig_effects(); fig_channels(); fig_learning(); fig_natural_pairs()
    print("Готово: fig3_1 … fig3_6")

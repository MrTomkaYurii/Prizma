"""Графіки записки v2 в академічному стилі (_acad.py): реальний розмір друку, Times New Roman 10–11 пт.
Усі числа — зі звітів reports/ (шляхи в коментарях src:). Запуск: python charts.py → diploma/src/figures/acad/*.png"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _acad import *  # noqa: E402,F403
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

OUT = "acad"
GR = "#9a9a9a"


def bars_h(ax, rows, x0, xmax, label):
    """Горизонтальні смуги: rows = [(назва, значення, lo, hi, власна)]."""
    for y, (n, v, lo, hi, mine) in enumerate(rows):
        ax.barh(y, v - x0, left=x0, height=0.62, color=ACC_BAR if mine else MID, edgecolor=INK, lw=0.55, zorder=2)
        if lo is not None:
            ax.plot([lo, hi], [y, y], color="white", lw=2.0, zorder=2.5)
            ax.errorbar(v, y, xerr=[[v - lo], [hi - v]], fmt="none", ecolor=INK, elinewidth=0.8, capsize=2.6,
                        capthick=0.8, zorder=3)
        ax.text((hi if hi else v) + 0.0025, y, comma(v), va="center", fontsize=10)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(x0, xmax)
    ax.set_xlabel(label)
    fmt_comma(ax, "x")
    axes_style(ax)


# ---- 1.2 таблиця лідерів UNLP 2025 (src: kyslyi2025, табл. 4)
teams = [("GA", 0.49439), ("MolodiAmbitni", 0.46952), ("CVisBetter_SEU", 0.45519), ("OpenBabylon", 0.45265),
         ("KCRL", 0.43518), ("olehmell", 0.43460), ("CUET_DuoVation", 0.43388), ("Moneypulator", 0.41611),
         ("Affix", 0.41065), ("mediguards", 0.40224)]
rows = [(f"{i}. {t}", v, None, None, i <= 3) for i, (t, v) in enumerate(teams, 1)][::-1]
fig, ax = plt.subplots(figsize=(16.5 * CM, 6.6 * CM))
bars_h(ax, rows, 0.38, 0.51, "macro-F1 на закритому тесті (Private)")
save(fig, "1_unlp_leaderboard", chapter=OUT)

# ---- 3.2 власні детектори серед лідерів (src: reports/m1_text/summary.csv; reports/m1_translation/h4_full_eval.json)
s = pd.read_csv(REP / "m1_text/summary.csv", encoding="utf-8-sig", index_col=0)
aug = J("m1_translation/h4_full_eval.json")["aug"]
ours = [(c, s.loc["test_private_macro_f1", c], s.loc["test_private_ci_lo", c], s.loc["test_private_ci_hi", c], True)
        for c in ["TF-IDF + LR", "XLM-R-large", "Gemma 2-2B + LoRA"]]
ours.append(("Gemma 2-2B + LoRA + переклади", aug["test_private_macro_f1"], aug["test_private_ci_lo"],
             aug["test_private_ci_hi"], True))
lead = [("1-ше місце UNLP 2025", 0.49439, None, None, False), ("2-ге місце UNLP 2025", 0.46952, None, None, False),
        ("3-тє місце UNLP 2025", 0.45519, None, None, False)]
rows = sorted(ours + lead, key=lambda r: r[1])
fig, ax = plt.subplots(figsize=(16.5 * CM, 6.0 * CM))
bars_h(ax, rows, 0.38, 0.51, "macro-F1 на закритому тесті (Private); відрізки – 90 % довірчий інтервал")
ax.legend(handles=[Patch(fc=ACC_BAR, ec=INK, lw=0.55, label="власні моделі"),
                   Patch(fc=MID, ec=INK, lw=0.55, label="учасники UNLP 2025")], loc="lower right")
save(fig, "4_leaderboard_ours", chapter=OUT)

# ---- 3.1 криві навчання (src: reports/m1_text/xlmr_large_v1/run.json, gemma2_2b_lora_v1/run.json)
runs = {"а) XLM-R-large": J("m1_text/xlmr_large_v1/run.json"),
        "б) Gemma 2-2B + LoRA": J("m1_text/gemma2_2b_lora_v1/run.json")}
fig, axes = plt.subplots(1, 2, figsize=(16.5 * CM, 6.2 * CM), sharey=True)
for ax, (name, run) in zip(axes, runs.items()):
    for f, h in sorted(run["histories"].items()):
        ax.plot(h["epoch"], h["val_macro_f1"], marker="o", ms=3.8 if f == "fold0" else 3.2,
                lw=1.15 if f == "fold0" else 0.85, color=FOLD_MAIN if f == "fold0" else FOLD_BG,
                zorder=3 if f == "fold0" else 2)
    ax.set_xlabel("епоха")
    ax.set_xticks(sorted({e for h in run["histories"].values() for e in h["epoch"]}))
    ax.text(0.5, -0.30, name, transform=ax.transAxes, ha="center", fontsize=11, style="italic")
    axes_style(ax, "y")
    fmt_comma(ax, "y")
axes[0].set_ylabel("macro-F1 на валідації")
axes[0].yaxis.set_major_locator(plt.MultipleLocator(0.02))
axes[1].tick_params(axis="y", length=0)
axes[1].legend(handles=[Line2D([], [], color=FOLD_MAIN, marker="o", ms=3.8, lw=1.15, label="фолд 0"),
                        Line2D([], [], color=FOLD_BG, marker="o", ms=3.2, lw=0.85, label="фолди 1–4")], loc="lower right")
save(fig, "3_learning_curves", chapter=OUT)

# ---- 3.3 тест перекладу (src: reports/m1_translation/translation_v1, translation_m2m_base)
runs = {"NLLB-200": J("m1_translation/translation_v1/metrics.json"),
        "M2M-100": J("m1_translation/translation_m2m_base/metrics.json")}
cells = [("telegram_uk_to_ru", "Telegram\nuk → ru"), ("telegram_ru_to_uk", "Telegram\nru → uk"),
         ("unlp_uk_to_ru", "UNLP\nuk → ru"), ("unlp_ru_to_uk", "UNLP\nru → uk")]
fig, ax = plt.subplots(figsize=(16.5 * CM, 6.8 * CM))
x = np.arange(len(cells))
w = 0.34
for j, (name, rep) in enumerate(runs.items()):
    m = np.array([rep[c]["mean_delta_k1"] for c, _ in cells])
    lo = m - np.array([rep[c]["ci90"][0] for c, _ in cells])
    hi = np.array([rep[c]["ci90"][1] for c, _ in cells]) - m
    ax.bar(x + (j - 0.5) * w, m, w, color=ACC if j == 0 else "white", edgecolor=INK, lw=0.6,
           hatch="" if j == 0 else "////", yerr=[lo, hi],
           error_kw=dict(ecolor=INK, elinewidth=0.7, capsize=2.5, capthick=0.7), label=name)
    for xi, mi, lo_i, hi_i in zip(x + (j - 0.5) * w, m, lo, hi):
        ax.text(xi, mi + (hi_i + 0.006 if mi > 0 else -(lo_i + 0.006)), comma(mi), ha="center",
                va="bottom" if mi > 0 else "top", fontsize=9)
ax.axhline(0, color=INK, lw=0.7)
ax.set_xticks(x, [lab for _, lab in cells])
ax.tick_params(axis="x", length=0)
ax.set_ylabel(r"$\Delta k_1$ (переклад − оригінал)")
fmt_comma(ax, "y")
ax.set_ylim(-0.19, 0.16)
axes_style(ax, "y")
ax.legend(loc="lower left", ncol=2)
save(fig, "4_h3_translation_test", chapter=OUT)

# ---- 3.4 FPR нейтральних за мовою (src: reports/m1_translation/h4_full_eval.json)
h = J("m1_translation/h4_full_eval.json")
fig, ax = plt.subplots(figsize=(11.5 * CM, 6.4 * CM))
x = np.arange(2)
for j, (k, lab) in enumerate([("base", "до донавчання"), ("aug", "після донавчання на перекладах")]):
    v = [100 * h[k]["test_fpr_neutral"][lang] for lang in ("uk", "ru")]
    ax.bar(x + (j - 0.5) * w, v, w, color=MID if j == 0 else ACC_BAR, edgecolor=INK, lw=0.6,
           hatch=BAR_HATCH_BASE if j == 0 else "", label=lab)
    for xi, vi in zip(x + (j - 0.5) * w, v):
        ax.text(xi, vi + 0.9, comma(vi, 1), ha="center", fontsize=10)
ax.set_xticks(x, ["українська", "російська"])
ax.tick_params(axis="x", length=0)
ax.set_ylabel("FPR нейтральних текстів, %")
ax.set_ylim(0, 52)
axes_style(ax, "y")
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.03), ncol=2, handlelength=1.4, columnspacing=1.2)
save(fig, "4_fpr_by_language", chapter=OUT)

# ---- 3.5 ефекти групи й мови (src: reports/m3_sqi_e/sqi_e_v2_lang_balanced, sqi_e_v3_aug)
base = J("m3_sqi_e/sqi_e_v2_lang_balanced/metrics.json")
aug = J("m3_sqi_e/sqi_e_v3_aug/metrics.json")
conf = [("SQI, без корекції", base, "raw"), ("SQI-E, без корекції", base, "adjusted"),
        ("SQI, з перекладами", aug, "raw"), ("SQI-E, з перекладами", aug, "adjusted")]
fig, axes = plt.subplots(1, 2, figsize=(16.5 * CM, 5.6 * CM), sharey=True)
for ax, eff, title in [(axes[0], "group", "а) ефект групи (переліки − ІМІ)"),
                       (axes[1], "language", "б) ефект мови (ru − uk)")]:
    ax.axhspan(2.6, 3.4, color=ACC_L, alpha=0.55, zorder=0)
    for y, (lab, d, k) in enumerate(conf):
        e = d[f"H5_{eff}_effect_{k}"]
        ax.errorbar(e["coef"], y, xerr=[[e["coef"] - e["lo"]], [e["hi"] - e["coef"]]], fmt="o", ms=5.0 if y == 3 else 4.5,
                    mfc=ACC if y == 3 else "white", mec=INK, mew=0.7, ecolor=INK, elinewidth=0.75, capsize=2.6, capthick=0.75)
        ax.text(e["hi"] + 0.008, y, comma(e["coef"]), va="center", fontsize=10,
                fontweight="bold" if y == 3 else "normal")
    ax.axvline(0, color=INK, lw=0.65)
    ax.text(0.5, -0.27, title, transform=ax.transAxes, ha="center", fontsize=11, style="italic")
    fmt_comma(ax, "x")
    axes_style(ax)
axes[0].set_yticks(range(len(conf)), [c[0] for c in conf])
axes[0].tick_params(axis="y", length=0)
axes[1].tick_params(axis="y", length=0)
axes[0].invert_yaxis()
axes[0].set_xlim(-0.02, 0.62)
axes[1].set_xlim(-0.02, 0.24)
save(fig, "4_index_effects", chapter=OUT)

# ---- 3.6 SQI-E каналів (src: reports/m3_sqi_e/sqi_e_v3_aug/sources.csv)
d = pd.read_csv(REP / "m3_sqi_e/sqi_e_v3_aug/sources.csv", encoding="utf-8-sig").sort_values("SQI_E")
fig, ax = plt.subplots(figsize=(16.5 * CM, 12.6 * CM))
MK = {"imi_white": "o", "official_list": "s", "unlabeled": "D"}
for y in range(len(d)):
    if y % 2 == 1:
        ax.axhspan(y - 0.5, y + 0.5, color=ZEBRA, zorder=0)
for y, r in enumerate(d.itertuples()):
    ax.errorbar(r.SQI_E, y, xerr=[[r.SQI_E - r.SQI_ci_lo_E], [r.SQI_ci_hi_E - r.SQI_E]], fmt=MK[r.grp], ms=5.0,
                mfc=GROUP_MK[r.grp], mec=INK, mew=0.65, ecolor=INK, elinewidth=0.65, capsize=2.0, capthick=0.65, zorder=3)
ax.set_yticks(range(len(d)), d["channel"], fontsize=9.5)
ax.tick_params(axis="y", length=0)
ax.set_ylim(-0.6, len(d) - 0.4)
ax.set_xlabel("SQI-E (0–100), відрізки – 90 % інтервал")
axes_style(ax)
ax.legend(handles=[Line2D([], [], ls="", marker=MK[g], mfc=GROUP_MK[g], mec=INK, mew=0.65, ms=5.5, label=GROUP_UK[g])
                   for g in ("imi_white", "official_list", "unlabeled")], loc="lower right", frameon=True,
          facecolor="white", edgecolor=GRID, framealpha=0.95)
save(fig, "4_channels_sqi_e", chapter=OUT)

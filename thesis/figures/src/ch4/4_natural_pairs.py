"""Рисунок розділу 4 — природні пари: розрив k1(ru) − k1(uk) за порогом схожості й детектором (90 % ДІ)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403
import numpy as np  # noqa: E402

d = J("m1_translation/natural_pairs_v2/metrics.json")["by_threshold"]   # src: reports/m1_translation/natural_pairs_v2/metrics.json
models = [("baseline_tfidf_fold0", "TF-IDF + LR", MUTED, "//"), ("xlmr_large_v1_fold0", "XLM-R-large", "#3A9BFF", ""),
          ("gemma2_2b_lora_v1_fold0", "Gemma 2-2B + LoRA", INK, ""), ("gemma2_2b_lora_aug_v1_fold0", "Gemma + переклади", ACCENT, "")]
th = ["0.9", "0.93", "0.95"]
x = np.arange(len(th))
w = 0.2
fig, ax = plt.subplots(figsize=(7.6, 3.8))
for j, (k, lab, c, h) in enumerate(models):
    m = [d[t][k]["mean_k1_ru_minus_uk"] for t in th]
    lo = [d[t][k]["mean_k1_ru_minus_uk"] - d[t][k]["ci90"][0] for t in th]
    hi = [d[t][k]["ci90"][1] - d[t][k]["mean_k1_ru_minus_uk"] for t in th]
    ax.bar(x + (j - 1.5) * w, m, w, yerr=[lo, hi], color=c, edgecolor=INK, hatch=h, capsize=2, label=lab,
           error_kw=dict(ecolor="#555555", lw=0.8))
ax.axhline(0, color=INK, lw=0.8)
ax.set_xticks(x, [f"поріг {t.replace('.', ',')}\n({d[t]['pairs']} пар)" for t in th])
ax.set_ylabel("k₁(ru) − k₁(uk)")
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v, 2)))
ax.legend(fontsize=9, ncol=2)
save(fig, "4_natural_pairs")

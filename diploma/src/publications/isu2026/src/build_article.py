"""Стаття на 5-ту Міжнародну науково-практичну конференцію «Innovative Approaches in Modern Science and Technology»
(ISU, Лісабон, 18–20.11.2026): рисунок і .docx за вимогами інформаційного листа.

    C:\\prizma\\.venv\\Scripts\\python.exe publications/isu2026/src/build_article.py

Вимоги: до 6 с.; TNR 14; абзац 1 см; інтервал одинарний; поля 2 см; угорі червоним — конференція й секція; назва — 18, великі
літери, напівжирний, центр; автор праворуч; підпис таблиці над нею (12, ліворуч); підпис рисунка під ним (12, центр);
формули — редактор Word, номер праворуч; джерела — ДСТУ 8302:2015. Усі числа — зі звітів reports/ (див. NUMBERS нижче).
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
REP = ROOT / "reports"
OUT = HERE.parents[4] / "diploma" / "final" / "4_Публікації" / "isu2026" / "Томка_публікація.docx"   # документи — лише в diploma/final
FIG = HERE / "fig1_language_bias.png"
J = lambda rel: json.load(open(REP / rel, encoding="utf-8-sig"))

# ---------------------------------------------------------------- числа зі звітів
h4 = J("m1_translation/review_checks_v1/metrics.json")
rc = J("m3_sqi_e/review_checks_v1/metrics.json")
npairs = J("m1_translation/natural_pairs_v2/metrics.json")["by_threshold"]["0.93"]
full = J("m1_translation/h4_full_eval.json")
from decimal import ROUND_HALF_UP, Decimal  # noqa: E402


def _r(v, nd):
    """Округлення «половина вгору» (як у записці) зі знаком мінус «−»."""
    q = Decimal(str(v)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)
    return str(q).replace("-", "−")


f3 = lambda v: _r(v, 3)
pct = lambda v: _r(Decimal(str(v)) * 100, 1)
ci = lambda lo, hi, fmt=f3: f"[{fmt(lo)}; {fmt(hi)}]"
sgn = lambda v: ("+" if v >= 0 else "") + _r(v, 3)
B, A = h4["base_fpr"], h4["aug_fpr"]
E = rc["A3_effects"]
# інтервали ефекту мови — ті самі, що в записці (звіти sqi_e_v2_lang_balanced і sqi_e_v3_aug)
_b, _a = J("m3_sqi_e/sqi_e_v2_lang_balanced/metrics.json"), J("m3_sqi_e/sqi_e_v3_aug/metrics.json")
_ci = lambda d, k: [d[k]["lo"], d[k]["hi"]]
EC = {"1_raw": {"language": _ci(_b, "H5_language_effect_raw")}, "3_lang": {"language": _ci(_a, "H5_language_effect_raw")},
      "4_both": {"language": _ci(_a, "H5_language_effect_adjusted")}}
D = rc["A4_language_effect_diff"]

# ---------------------------------------------------------------- рисунок
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(1, 2, figsize=(16.5 / 2.54, 6.8 / 2.54), gridspec_kw={"wspace": 0.95})
for k, (lab, d, col) in enumerate((("before", B, "#bdbdbd"), ("after", A, "#1f4e79"))):
    for j, lg in enumerate(("uk", "ru")):
        v, lo, hi = d[lg]["fpr"] * 100, d[lg]["ci90"][0] * 100, d[lg]["ci90"][1] * 100
        x = j + (k - 0.5) * 0.36
        ax[0].bar(x, v, 0.34, color=col, edgecolor="black", lw=0.5, label=f"{lab} training on translations" if j == 0 else None)
        ax[0].errorbar(x, v, yerr=[[v - lo], [hi - v]], fmt="none", ecolor="black", elinewidth=0.7, capsize=2.5)
        ax[0].text(x, hi + 1.2, f"{v:.1f}", ha="center", fontsize=10)
ax[0].set_xticks([0, 1], ["Ukrainian", "Russian"])
ax[0].set_ylabel("false positives on neutral posts, %")
ax[0].set_ylim(0, 56)
ax[0].legend(frameon=False, fontsize=9.5, loc="upper center", bbox_to_anchor=(0.5, -0.12))
ax[0].set_title("(a)", fontsize=11)
rows = [("no\ncorrection", "1_raw"), ("corrected\ndetector", "3_lang"), ("corrected detector,\nevent adjustment", "4_both")]
ax[1].tick_params(axis="y", labelsize=9.5)
for y, (lab, key) in enumerate(rows):
    v, (lo, hi) = E[key]["language"], EC[key]["language"]
    ax[1].errorbar(v, y, xerr=[[v - lo], [hi - v]], fmt="o", ms=5, mfc="#1f4e79" if y else "white", mec="black", ecolor="black",
                   elinewidth=0.7, capsize=2.5)
    ax[1].text(hi + 0.006, y, f"{v:.3f}", va="center", fontsize=10)
ax[1].axvline(0, color="black", lw=0.6)
ax[1].set_yticks(range(3), [r[0] for r in rows])
ax[1].invert_yaxis()
ax[1].set_xlim(-0.01, 0.24)
ax[1].set_xlabel("language effect in the source rating")
ax[1].set_title("(b)", fontsize=11)
fig.savefig(FIG, dpi=300, bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- документ
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Cm(2))
st = doc.styles["Normal"]
st.font.name, st.font.size = "Times New Roman", Pt(14)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = st.paragraph_format.space_before = Pt(0)
st.paragraph_format.line_spacing = 1.0


def par(text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True, size=14, bold=False, italic=False, color=None, hl=False):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.first_line_indent = Cm(1) if indent else Cm(0)
    if text:
        r = p.add_run(text)
        r.font.size, r.bold, r.italic = Pt(size), bold, italic
        if color:
            r.font.color.rgb = color
        if hl:
            r.font.highlight_color = 7  # жовтий: уточнити в автора
    return p


M = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
mr = lambda t: f'<m:r><m:t xml:space="preserve">{t}</m:t></m:r>'
msub = lambda b, s: f"<m:sSub><m:e>{mr(b)}</m:e><m:sub>{mr(s)}</m:sub></m:sSub>"
mfrac = lambda n, d: f"<m:f><m:num>{n}</m:num><m:den>{d}</m:den></m:f>"


def equation(omml, number):
    """Формула як об'єкт редактора формул Word: по центру, номер праворуч (табуляції)."""
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(3)
    ts = p.paragraph_format.tab_stops
    ts.add_tab_stop(Cm(8.5), WD_TAB_ALIGNMENT.CENTER)
    ts.add_tab_stop(Cm(17), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run("\t")
    p._p.append(parse_xml(f"<m:oMath {M}>{omml}</m:oMath>"))
    p.add_run(f"\t({number})")


RED = RGBColor(0xFF, 0x00, 0x00)
par("Conference name – «Innovative Approaches in Modern Science and Technology»", WD_ALIGN_PARAGRAPH.LEFT, color=RED)
par("Section name – Information technologies and cybersecurity", WD_ALIGN_PARAGRAPH.LEFT, color=RED)
par()
par("LANGUAGE BIAS OF MANIPULATION-TECHNIQUE DETECTORS AND ITS EFFECT ON RATINGS OF UKRAINIAN- AND RUSSIAN-LANGUAGE TELEGRAM "
    "CHANNELS", WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=18, bold=True)
par()
R_ = WD_ALIGN_PARAGRAPH.RIGHT
par("Tomka Yurii", R_, indent=False, bold=True)
par("[academic degree, title – to be specified]", R_, indent=False, hl=True)
par("Department of Computer Science", R_, indent=False)
par("Yuriy Fedkovych Chernivtsi National University, Ukraine", R_, indent=False)
par("tomka.yurii@gmail.com", R_, indent=False, hl=True)
par()

g_b, g_a = npairs["gemma2_2b_lora_v1_fold0"], npairs["gemma2_2b_lora_aug_v1_fold0"]
NP = J("m1_translation/natural_pairs_v2/metrics.json")["by_threshold"]
tv, tm = J("m1_translation/translation_v1/metrics.json"), J("m1_translation/translation_m2m_base/metrics.json")
pd_ = h4["private_diff"]
d41, d31 = D["4_both-1_raw"], D["3_lang-1_raw"]
ru = rc["A2_ru_channels"]["auc_lists_vs_other_ru"]
loo = rc["A3_loo_range"]
cells = {(c["grp"], c["lang"]): c for c in rc["A3_cells"]}
tau_ll = rc["A8_aggregators"]["max_without_loaded_language"]["kendall_vs_max"]

par("Telegram channels are regularly read by about half of the adult population of Ukraine [1], and automatic detectors of "
    "manipulation techniques have reached a quality that makes their large-scale use feasible, although far from perfect: "
    "the best system of the UNLP 2025 shared task has a macro-F1 of 0.494 on ten techniques in Ukrainian and Russian posts "
    "[2]. A natural next step is to rate news sources by aggregating detector scores over their publications [3]. Such a "
    "rating is fair only if the detector assigns the same score to the same content regardless of the language in which it "
    "is written. In the bilingual Ukrainian information space this condition is critical, because language is strongly "
    "associated with the type of source.")
par("Neural networks tend to exploit shortcuts, that is, features that correlate with the label in the training data but do "
    "not belong to the target concept [4]. In the UNLP 2025 training data 61.9% of Ukrainian-language and 75.5% of "
    "Russian-language posts are labelled as manipulative [2], so the language itself predicts the label. Translation and "
    "counterfactual tests have revealed such biases in a toxicity classifier for German and English [5] and in sentiment "
    "classifiers with respect to countries [6], and training on counterfactual pairs is known to reduce dependence on a "
    "spurious attribute [7]. Back-translation has been applied to the UNLP 2025 data, but to improve quality, without an "
    "analysis by language [8]. To our knowledge (ACL Anthology and arXiv, searched in November 2026), neither the language "
    "bias of manipulation-technique detectors in Ukrainian and Russian nor its effect on source ratings has been measured. "
    "The contribution of this work is the application of known tools to this class of detectors and to source ratings: the "
    "bias is measured, reduced, and traced to the rating of Telegram channels.")
par("Method. ", bold=True).add_run(
    "The detector is Gemma 2-2B [9] fine-tuned with LoRA adapters [10] for multi-label classification of ten techniques on "
    "3,822 training posts of UNLP 2025 (five folds; class thresholds and Platt calibration are fitted on out-of-fold "
    "predictions and refitted for every retrained model). The score of a post is the largest of the ten calibrated "
    "probabilities. The bias is measured in three ways. First, a translation test compares the score of a text before and "
    "after machine translation:").bold = False
equation(mr("Δ(x) = f(g(x)) − f(x),"), 1)
par("where f is the detector and g is a translation into the other language. If translation can only weaken the signal, "
    "both directions give a non-positive shift, so opposite signs indicate an effect of language. This assumption was not "
    "verified manually. The test is run with two independent translators, NLLB-200 [11] and M2M-100 [12], on 600 Telegram "
    "posts and 600 posts of the UNLP 2025 test set (300 per language in each). Second, natural pairs are used: the same news "
    "item published in Ukrainian and in Russian by different channels and assigned to the same event (1,038 mutually nearest "
    "pairs with a cosine similarity of multilingual-e5-base embeddings of at least 0.93). They involve no machine "
    "translation, but the two versions come from different sources, so the difference may also contain source style. Third, "
    "the share of false positives is computed by language on the neutral posts of the UNLP 2025 test set; a neutral post "
    "counts as falsely flagged if at least one of the ten probabilities exceeds its class threshold. Neutral posts of the "
    "two languages come from different sources, so this measure is consistent with a bias rather than proves it.", indent=False)
par("A possible origin of the bias is the dependence of posterior probabilities on class priors [13]. If the likelihood of "
    "the content given the label does not depend on the language, then for the same content")
equation(mr("logit P(y = 1 | x, ru) − logit P(y = 1 | x, uk) = ln ")
         + mfrac(msub("π", "ru") + mr(" / (1 − ") + msub("π", "ru") + mr(")"), msub("π", "uk") + mr(" / (1 − ") + msub("π", "uk") + mr(")"))
         + mr(","), 2)
par("where π is the share of manipulative posts in a language. With 0.619 for Ukrainian and 0.755 for Russian the right-hand "
    "side is about 0.64, i.e. the odds of the label “manipulation” are about 1.9 times higher for a Russian-language text. "
    "Expression (2) is a binary first-order approximation (the actual score is a maximum over ten outputs), and the "
    "empirical difference of logits was not compared with it; a competing explanation is that the detector learns the style "
    "of particular sources of the dataset [14]. To reduce the bias, each training post is translated into the other language "
    "by NLLB-200 and added to the training set with the label of the original, which equalises the class shares of the two "
    "languages; validation and test data are not augmented. Cheaper alternatives, prior correction by language [13] and "
    "class reweighting, were not compared.", indent=False)
par("The rating of a channel is 100·(1 − r), where r is the mean post score weighted by recency (half-life of 30 days) "
    "with empirical-Bayes shrinkage, which is negligible at the available volumes. An optional event adjustment replaces the "
    "post score by its excess over other sources on the same event: posts of different channels are grouped into an event "
    "if the cosine similarity of their multilingual-e5-base embeddings is at least 0.92 within 48 hours, and the mean score "
    "of the other channels on that event, computed with equal weights of the two languages, is subtracted. The effect of "
    "language on the rating is the coefficient of language in a post-level regression with the source group and the language "
    "as predictors. Intervals are 90% bootstrap intervals, resampled over posts for the detector and over channels for "
    "the rating; with few channels such intervals may be too narrow [15].")

par("Results. ", bold=True).add_run(
    f"On Telegram posts translation into Russian raises the detector score by +0.096 [0.081; 0.113], and translation into "
    f"Ukrainian lowers it by −0.070 [−0.085; −0.053]; the second translator gives +0.090 and −0.046. On UNLP 2025 posts the "
    f"shifts are {sgn(tv['unlp_uk_to_ru']['mean_delta_k1'])} {ci(*tv['unlp_uk_to_ru']['ci90'])} and "
    f"{sgn(tv['unlp_ru_to_uk']['mean_delta_k1'])} with NLLB-200 and {sgn(tm['unlp_uk_to_ru']['mean_delta_k1'])} and "
    f"{sgn(tm['unlp_ru_to_uk']['mean_delta_k1'])} with M2M-100, so seven of the eight cells differ from zero. In natural pairs "
    f"the Russian version scores {sgn(g_b['mean_k1_ru_minus_uk'])} higher ({sgn(NP['0.9']['gemma2_2b_lora_v1_fold0']['mean_k1_ru_minus_uk'])} "
    f"and {sgn(NP['0.95']['gemma2_2b_lora_v1_fold0']['mean_k1_ru_minus_uk'])} at similarity thresholds of 0.90 and 0.95); the "
    f"same holds for XLM-R-large [16] ({sgn(npairs['xlmr_large_v1_fold0']['mean_k1_ru_minus_uk'])}) and for a TF-IDF baseline "
    f"({sgn(npairs['baseline_tfidf_fold0']['mean_k1_ru_minus_uk'])}). The detector falsely flags {pct(B['uk']['fpr'])}% of "
    f"neutral Ukrainian-language posts ({B['uk']['n_neutral']:,} posts) and {pct(B['ru']['fpr'])}% of neutral Russian-language "
    f"posts ({B['ru']['n_neutral']} posts). The effect of training on translations is shown in Table 1 and Fig. 1.").bold = False

par("Table 1. Detector before and after training on translations (90% intervals in brackets where available)",
    WD_ALIGN_PARAGRAPH.LEFT, indent=False, size=12)
rows_t = [
    ("Indicator", "Before", "After"),
    ("Mean magnitude of the two directional score shifts under the unseen translator (M2M-100)", "0.068", "0.034"),
    ("Natural pairs, Russian minus Ukrainian score", f"{sgn(g_b['mean_k1_ru_minus_uk'])} {ci(*g_b['ci90'])}",
     f"{sgn(g_a['mean_k1_ru_minus_uk'])} {ci(*g_a['ci90'])}"),
    ("False positives on neutral posts, Ukrainian, %", f"{pct(B['uk']['fpr'])} {ci(*B['uk']['ci90'], pct)}",
     f"{pct(A['uk']['fpr'])} {ci(*A['uk']['ci90'], pct)}"),
    ("False positives on neutral posts, Russian, %", f"{pct(B['ru']['fpr'])} {ci(*B['ru']['ci90'], pct)}",
     f"{pct(A['ru']['fpr'])} {ci(*A['ru']['ci90'], pct)}"),
    ("False-positive gap between the languages, percentage points", f"{pct(B['gap']['v'])} {ci(*B['gap']['ci90'], pct)}",
     f"{pct(A['gap']['v'])} {ci(*A['gap']['ci90'], pct)}"),
    ("Macro-F1 on the closed UNLP 2025 test", f3(full["base"]["test_private_macro_f1"]),
     f"{f3(full['aug']['test_private_macro_f1'])}; difference {sgn(pd_['mean'])} {ci(*pd_['ci90'])}"),
]
tb = doc.add_table(rows=len(rows_t), cols=3)
tb.style = "Table Grid"
tb.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, row in enumerate(rows_t):
    for j, txt in enumerate(row):
        c = tb.cell(i, j)
        c.width = Cm((8.4, 4.0, 4.6)[j])
        pp = c.paragraphs[0]
        pp.paragraph_format.first_line_indent = Cm(0)
        pp.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
        rr = pp.add_run(txt)
        rr.font.size, rr.bold = Pt(12), i == 0
par(f"The false-positive gap between the languages decreased threefold, and the shift under a translator the model had not "
    f"seen was halved, so the model relies much less on language and has not merely adapted to the style of one translator. "
    f"The directional shifts under M2M-100 changed from +0.090 and −0.046 to +0.039 and +0.028: the second one changed sign, "
    f"which points to a slight over-correction. Three reservations are necessary. The bias is reduced but not removed: the "
    f"remaining gap {ci(*A['gap']['ci90'], pct)} does not include zero, and part of the equalisation came from a rise of false "
    f"positives for Ukrainian by {pct(h4['uk_fpr_change']['v'])} percentage points. Quality did not change significantly, "
    f"yet the lower bound of the interval of the difference ({sgn(pd_['ci90'][0])}) is below the non-inferiority margin of "
    f"−0.01 fixed in advance, so a decrease of macro-F1 by up to 0.015 is not excluded [17]. Finally, the augmented training "
    f"set is twice as large, and controls with same-language paraphrases or with reweighting of classes were not run, so the "
    f"mechanism of the correction is not isolated.")
pf = doc.add_paragraph()
pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
pf.paragraph_format.first_line_indent = Cm(0)
pf.add_run().add_picture(str(FIG), width=Cm(13.5))
par("Figure 1. Language bias before and after the correction: (a) false positives on neutral posts by language; "
    "(b) language effect in the rating of channels. Error bars are 90% intervals", WD_ALIGN_PARAGRAPH.CENTER,
    indent=False, size=12)
par()
par("Effect on source ratings. ", bold=True).add_run(
    f"The rating was computed for 27 Ukrainian Telegram channels ({rc['posts']:,} posts, July to October 2026): 14 channels "
    f"of outlets from the white list of the Institute of Mass Information [18], 6 channels from the lists published by the "
    f"Security Service and the National Security and Defence Council of Ukraine in 2021 and 2022 [19], and 7 large news "
    f"channels without a reference label, which enter the regression as a separate group. Language almost coincides with "
    f"the group: white-listed channels have {cells[('imi_white', 'ru')]['posts']:,} Russian-language posts (two channels), "
    f"and listed channels have only {cells[('official_list', 'uk')]['posts']} Ukrainian-language posts, so the effect of "
    f"language is identified mainly by the unlabelled channels. With the original detector a Russian-language post scores "
    f"{f3(E['1_raw']['language'])} higher than a Ukrainian-language post of a channel from the same group; with the corrected "
    f"detector the effect is {f3(E['3_lang']['language'])} (paired difference {sgn(d31['diff'])} {ci(*d31['ci90'])}), and "
    f"with the event adjustment it is {f3(E['4_both']['language'])} (Fig. 1, b; paired difference from the first variant "
    f"{sgn(d41['diff'])} {ci(*d41['ci90'])}). When any single channel is left out, the effect stays within "
    f"{f3(loo['lang_1_raw'][0])} to {f3(loo['lang_1_raw'][1])} without corrections and {f3(loo['lang_4_both'][0])} to "
    f"{f3(loo['lang_4_both'][1])} with both. In five channels that publish in both languages (up to 200 posts per language) "
    f"the difference between Russian- and Ukrainian-language posts was split into a content part, which remains when the "
    f"posts of both languages are translated into one language, and a language part; the latter decreased from +0.047 to "
    f"+0.005 [−0.002; 0.012]. The largest change of the rating concerns the only predominantly Russian-language white-listed "
    f"channel: it rises from 70.3 to 84.4 points and moves above one of the listed channels.").bold = False
par(f"The separation of the two reference groups did not deteriorate: the area under the ROC curve is "
    f"{f3(rc['A1_auc']['1_raw'])} without and {f3(rc['A1_auc']['4_both'])} with the corrections, but the difference (two "
    f"pairs of channels out of 84) is not significant. Moreover, the share of Russian-language posts alone separates the "
    f"groups with an AUC of {f3(79 / 84)}, so AUC on all channels cannot serve as evidence of validity. As an observation "
    f"only: among ten predominantly Russian-language channels the rating orders correctly 20 of 24 pairs without and 21 with "
    f"the corrections when the six listed channels are compared with the other four, of which one is white-listed and three "
    f"are unlabelled and therefore not a valid negative class. The maximum coincides with the probability of loaded "
    f"language in {pct(rc['A8_share_posts_argmax_loaded_language'])}% of posts; the bias was not analysed for each technique.")
par("Conclusions. ", bold=True).add_run(
    "A detector of manipulation techniques trained on UNLP 2025 assigns a higher score to the Russian version of the same "
    "content; this is observed with two translators, in natural pairs and in three architectures and is consistent with the "
    "different shares of manipulative texts in the two languages of the training data. Training on translations reduces the "
    "false-positive gap between the languages from 24.4 to 7.4 percentage points and the language effect in the rating of "
    "channels from 0.131 to 0.071 (paired difference −0.061 [−0.106; −0.005]). The bias is not eliminated, and a decrease of "
    "macro-F1 by up to 0.015 is not excluded. Automatic ratings of news sources in a bilingual space should therefore be "
    "accompanied by a language-bias check of the underlying detector. Limitations: language almost coincides with the "
    "source group and only 20 channels have reference labels, which are several years old; the mechanism of the correction "
    "is not isolated; one corpus of 2026 and a single training seed were used.").bold = False
par()
par("References", WD_ALIGN_PARAGRAPH.CENTER, indent=False, bold=True)
REFS = [
    "Українці, довіра до медіа та дезінформація : загальнонаціональне опитування / Соціологічна група «Рейтинг». Київ, 2025. URL: https://www.ratinggroup.ua/en/news/media-aug2025 (accessed: 05.10.2026).",
    "Kyslyi R., Romanyshyn N., Sydorskyi V. The UNLP 2025 Shared Task on Detecting Social Media Manipulation. Proceedings of the Fourth Ukrainian Natural Language Processing Workshop (UNLP 2025). Vienna, 2025. P. 105–111. DOI: 10.18653/v1/2025.unlp-1.12.",
    "Bianchi J., Pratelli M., Petrocchi M., Pinelli F. Evaluating Trustworthiness of Online News Publishers via Article Classification. arXiv preprint. 2024. arXiv:2401.01781. URL: https://arxiv.org/abs/2401.01781 (accessed: 09.11.2026).",
    "Geirhos R., Jacobsen J.-H., Michaelis C. et al. Shortcut learning in deep neural networks. Nature Machine Intelligence. 2020. Vol. 2. P. 665–673. DOI: 10.1038/s42256-020-00257-z.",
    "Nogara G., Pierri F., Cresci S. et al. Toxic Bias: Perspective API Misreads German as More Toxic. Proceedings of the International AAAI Conference on Web and Social Media. 2025. Vol. 19. P. 1346–1357. DOI: 10.1609/icwsm.v19i1.35876.",
    "Barriere V., Cifuentes S. Are Text Classifiers Xenophobic? A Country-Oriented Bias Detection Method with Least Confounding Variables. Proceedings of the 2024 Joint International Conference on Computational Linguistics, Language Resources and Evaluation (LREC-COLING 2024). Torino, 2024. P. 1511–1518. URL: https://aclanthology.org/2024.lrec-main.134/ (accessed: 15.11.2026).",
    "Kaushik D., Hovy E., Lipton Z. C. Learning the Difference that Makes a Difference with Counterfactually-Augmented Data. International Conference on Learning Representations (ICLR 2020). 2020. URL: https://arxiv.org/abs/1909.12434 (accessed: 05.10.2026).",
    "Hromenko V., Shevchenko V. Fine-Tuning BERT-Based Model for Detecting Social Media Manipulation in Low-Resource Settings. Proceedings of the Workshop on Intelligent Information Technologies (UkrProg-IIT 2025). Kyiv, 2025. P. 143–155. (CEUR Workshop Proceedings ; Vol. 4049). URL: https://ceur-ws.org/Vol-4049/paper12.pdf (accessed: 15.11.2026).",
    "Gemma Team, Riviere M., Pathak S. et al. Gemma 2: Improving Open Language Models at a Practical Size. arXiv preprint. 2024. arXiv:2408.00118. URL: https://arxiv.org/abs/2408.00118 (accessed: 05.10.2026).",
    "Hu E. J., Shen Y., Wallis P. et al. LoRA: Low-Rank Adaptation of Large Language Models. International Conference on Learning Representations (ICLR 2022). 2022. URL: https://arxiv.org/abs/2106.09685 (accessed: 05.10.2026).",
    "NLLB Team, Costa-jussà M. R., Cross J. et al. Scaling neural machine translation to 200 languages. Nature. 2024. Vol. 630. P. 841–846. DOI: 10.1038/s41586-024-07335-x.",
    "Fan A., Bhosale S., Schwenk H. et al. Beyond English-Centric Multilingual Machine Translation. Journal of Machine Learning Research. 2021. Vol. 22, No. 107. P. 1–48.",
    "Saerens M., Latinne P., Decaestecker C. Adjusting the Outputs of a Classifier to New a Priori Probabilities: A Simple Procedure. Neural Computation. 2002. Vol. 14, No. 1. P. 21–41. DOI: 10.1162/089976602753284446.",
    "Zhou X., Elfardy H., Christodoulopoulos C., Butler T., Bansal M. Hidden Biases in Unreliable News Detection Datasets. Proceedings of the 16th Conference of the European Chapter of the Association for Computational Linguistics: Main Volume. Online, 2021. P. 2482–2492. DOI: 10.18653/v1/2021.eacl-main.211.",
    "Cameron A. C., Gelbach J. B., Miller D. L. Bootstrap-Based Improvements for Inference with Clustered Errors. The Review of Economics and Statistics. 2008. Vol. 90, No. 3. P. 414–427. DOI: 10.1162/rest.90.3.414.",
    "Conneau A., Khandelwal K., Goyal N. et al. Unsupervised Cross-lingual Representation Learning at Scale. Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics. Online, 2020. P. 8440–8451. DOI: 10.18653/v1/2020.acl-main.747.",
    "Piaggio G., Elbourne D. R., Pocock S. J., Evans S. J. W., Altman D. G. Reporting of Noninferiority and Equivalence Randomized Trials: Extension of the CONSORT 2010 Statement. JAMA. 2012. Vol. 308, No. 24. P. 2594–2604. DOI: 10.1001/jama.2012.87802.",
    "Білий список ІМІ: за перше півріччя 2026 року увійшли 18 медіа / Інститут масової інформації. 19.06.2026. URL: https://imi.org.ua/monitorings/bilyj-spysok-imi-za-pershe-pivrichchya-2026-roku-uvijshly-18-media (accessed: 05.10.2026).",
    "Працюють на Кремль. СБУ опублікувала список 100 псевдоукраїнських Telegram-каналів. NV. 15.07.2022. URL: https://nv.ua/ukr/ukraine/events/prorosiyski-telegram-kanali-v-ukrajini-povniy-spisok-50256707.html (accessed: 05.10.2026).",
]
for i, r in enumerate(REFS, 1):
    par(f"{i}. {r}", WD_ALIGN_PARAGRAPH.JUSTIFY, indent=False)
doc.save(OUT)
print("ok", OUT)

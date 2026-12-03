"""Звіряє числа тез зі звітами: кожне значення рахується зі звіту, форматується й шукається в tezy_text.py.

Запуск з кореня репозиторію:  C:\\prizma\\.venv\\Scripts\\python.exe publications/pikt2026/src/check_numbers.py
Спершу мають бути пораховані detection_metrics.json і corpus_case.json (однойменні скрипти в цій теці).
Таблицю лідерів UNLP (0,494; 0,470; 0,455) звірено з [1], табл. 4; α моделі мішені й 1 136 постів — research/07_political_layer/README.md.
"""
import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tezy_text as T  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
REP = HERE.parents[3] / "reports"
NB = T.NB


def J(rel):
    return json.load(open(REP / rel, encoding="utf-8-sig"))


def f(v, nd=3, sign=False):
    q = Decimal(str(v)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)
    s = str(abs(q)).replace(".", ",")
    return ("−" if q < 0 else "+" if sign else "") + s


def ci(lo, hi, nd=3, sign=False):
    return f"[{f(lo, nd)}; {f(hi, nd, sign)}]"


def n(v):
    return f"{v:,}".replace(",", NB)


def pct(v, nd=1):
    return f"{f(v * 100, nd)}{NB}%"


parts = [T.ABSTRACT, T.INTRO, T.REVIEW, T.DESIGN_1, T.MATH_3, T.DATA, T.EVAL, T.CASE, T.CASE_2, T.CONCLUSIONS,
         " ".join(c for r in T.T_MOD for c in r)]
text = " ".join(parts)

det = json.load(open(HERE / "detection_metrics.json", encoding="utf-8"))
cas = json.load(open(HERE / "corpus_case.json", encoding="utf-8"))
main = det["models"]["Gemma 2-2B + LoRA + переклади"]
tf, xl = det["models"]["TF-IDF + LR"], det["models"]["XLM-R-large"]
uk = cas["by_lang_private"]["uk"]
g = cas["groups"]
imi, lst, unl = g["imi_white"], g["official_list"], g["unlabeled"]
h4 = J("m1_translation/h4_full_eval.json")
np_ = J("m1_translation/natural_pairs_v1/metrics.json")["by_threshold"]["0.93"]
nb, na = np_["gemma2_2b_lora_v1_fold0"], np_["gemma2_2b_lora_aug_v1_fold0"]
s0 = J("m3_sqi_e/sqi_e_v2_lang_balanced/metrics.json")
s1 = J("m3_sqi_e/sqi_e_v3_aug/metrics.json")
ev = J("m3_events/events_v2/stats.json")
sp = J("m1_spans/spans_metric_v1/metrics.json")
h1 = J("m3_sqi_e/h1_topic_v1/metrics.json")["models"]["gemma2_2b_lora_v1_fold0"]["post_level_war_effect_on_k1"]
src = pd.read_csv(REP / "m3_sqi_e/sqi_e_v3_aug/sources.csv")
lab = src[src.ref_label.notna()]
lo, hi = lab[lab.ref_label == "low"], lab[lab.ref_label == "high"]
bad_pairs = [(h.channel, l.channel) for h in hi.itertuples() for l in lo.itertuples() if h.SQI_E <= l.SQI_E]
worst = max({c for c, _ in bad_pairs}, key=lambda c: sum(p[0] == c for p in bad_pairs))
ru = src.assign(r=src.posts * src.share_ru).groupby("grp")[["r", "posts"]].sum()
ru = ru.r / ru.posts


def top(gr, k):
    return pct(gr["tech_share"][k])


expected = {
    "F1 наявності": f"F1 {f(main['binary_f1'])} {ci(*main['binary_f1_ci90'])}",
    "точність": f"точність {f(main['binary_precision'])}",
    "повнота": f"повнота {f(main['binary_recall'])}",
    "постійне так": f"F1 {f(det['always_yes_f1'])}",
    "закритий тест": n(det["n_private"]),
    "навчання uk": f"62{NB}% українських",
    "навчання ru": f"75{NB}% російських",
    "навчання": n(len(pd.read_parquet("C:/prizma/data/raw/unlp2025/techniques_classification/train.parquet"))),
    "F1 uk": f(uk["binary_f1"]),
    "macro TF-IDF": f(tf["macro_f1"]),
    "macro XLM-R": f(xl["macro_f1"]),
    "macro Gemma": f"{f(main['macro_f1'])} {ci(*main['macro_f1_ci90'])}",
    "навантажена лексика": f"проти {f(main['per_technique_f1']['loaded_language'], 2)}",
    "опудало": f"F1 {f(main['per_technique_f1']['straw_man'], 2)}",
    "ECE": f"з {f(main['ece_raw'])} до {f(main['ece_calibrated'])}",
    "char-F1": f"char-F1 {f(sp['models']['spans_xlmr_aug_v1']['private']['char']['micro'])}",
    "1-ше місце фрагменти": f"1-ше {f(sp['leaderboard_private']['1. GA'])}",
    "2-ге місце фрагменти": f"2-ге місце {f(sp['leaderboard_private']['2. CVisBetter_SEU'])}",
    "події": n(ev["events"]),
    "постів": n(s1["posts"]),
    "каналів": f"{s1['channels']} каналів",
    "вибірковість": f"{pct(lst['tech_share']['cherry_picking'])} проти {pct(imi['tech_share']['cherry_picking'])}",
    "AUC": f"AUC {f(s1['H2_auc_event_adjusted'])}",
    "пари AUC": f"{len(hi) * len(lo) - len(bad_pairs)} із {len(hi) * len(lo)} пар",
    "ефект групи": f"з {f(s0['H5_group_effect_raw']['coef'])} до {f(s1['H5_group_effect_adjusted']['coef'])} {ci(s1['H5_group_effect_adjusted']['lo'], s1['H5_group_effect_adjusted']['hi'])}",
    "ефект мови": f"з {f(s0['H5_language_effect_raw']['coef'])} до {f(s1['H5_language_effect_adjusted']['coef'])}",
    "AUC база → подія": f"AUC {f(s0['H2_auc_raw'])} → {f(s0['H2_auc_event_adjusted'])}".replace(" → ", " → "),
    "воєнна тематика": f"{f(h1['coef'])} {ci(h1['lo'], h1['hi'])}",
    "ECE у таблиці": f"ECE {f(main['ece_calibrated'])}",
    "хибні пари": "Три з чотирьох" if (len(bad_pairs), sum(p[0] == worst for p in bad_pairs)) == (4, 3) else "?!",
    "постів каналу": f"({int(src[src.channel == worst].posts.iloc[0])} постів)",
    "природні пари": f"з {f(nb['mean_k1_ru_minus_uk'], sign=True)}",
    "кількість пар": n(nb["n"]),
    "після донавчання": f"до {f(na['mean_k1_ru_minus_uk'], sign=True)}",
    "природні пари кількість у тексті": f"{n(nb['n'])} природних",
    "різниця macro-F1": f"{f(h4['private_diff_aug_minus_base']['mean'])} {ci(*h4['private_diff_aug_minus_base']['ci95'], sign=True)}",
}
for gr, name in ((imi, "ІМІ"), (unl, "без мітки"), (lst, "переліки")):
    expected[f"{name}: з технікою"] = pct(gr["share_any_mean"])
    expected[f"{name}: SQI-E"] = f(gr["sqi_e_median"], 1)
    expected[f"{name}: каналів"] = f"({gr['channels']}"

bad = {k: v for k, v in expected.items() if v not in text}
print(f"перевірено {len(expected)} значень; не знайдено: {len(bad)}")
for k, v in bad.items():
    print("  ✗", k, "→", v)
print("канал із хибними парами:", worst, "; uk binary F1 =", uk["binary_f1"])
sys.exit(1 if bad else 0)

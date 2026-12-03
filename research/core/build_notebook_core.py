"""Створює ноутбук notebooks/06_core_sqi_e.ipynb — ядро роботи: SQI-E з поправкою на подію та мову (H1–H5).

    python research/core/build_notebook_core.py
    jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=prizma notebooks/06_core_sqi_e.ipynb

Ноутбук нічого не навчає: він читає готові звіти з reports/ (CPU, ≈ 1 хв), показує таблиці й рисунки і пояснює логіку.
Якщо якогось звіту ще немає (крок не виконано), відповідний розділ так і пише.
"""
from pathlib import Path

import nbformat as nbf

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Ядро роботи. Оцінка надійності джерела з поправкою на подію та мову (SQI-E)

**Проблема.** Індекс SQI (ноутбук 03) розрізняє надійні й ненадійні канали, але змішує три різні речі:
1. **поведінку джерела** — те, що ми хочемо виміряти;
2. **тематику подій** — новини про обстріли закономірно «страшніші», ніж про субсидії;
3. **мову** — детектор технік оцінює російськомовні пости вище.

Якщо цього не розділити, канал «карається» за те, *про що* і *якою мовою* він пише, а не за те, *як*.

**Що робимо (і що перевіряємо).**
| Крок | Ідея | Гіпотеза |
|---|---|---|
| Події | групуємо пости різних каналів про ту саму новину | — |
| SQI-E | порівнюємо пост з іншими джерелами **на тій самій події** | H1, H2 |
| Тест перекладу | той самий текст іншою мовою має отримати ту саму оцінку | H3 |
| Донавчання на перекладах | показуємо моделі пост обома мовами з тими самими мітками | H4 |
| Залишок і абляції | чи зникає вплив мови, а розрізнення груп лишається | H5 |

Повний опис методу, літератури й гіпотез — `thesis/notes/05_core_contribution.md`; кроки й команди — `research/core/`.

**Структура:** 1. Підготовка · 2. Проблема на даних · 3. Події · 4. SQI-E (H1, H2) · 5. Тест перекладу (H3) ·
6. Механізм «тіні» мови · 7. Донавчання на перекладах (H4) · 8. Наслідки для індексу · 9. Залишок мови й абляції (H5) ·
10. Підсумок гіпотез
""")

md("## 1. Підготовка")
code(r"""
import json, warnings
from pathlib import Path
import numpy as np, pandas as pd
from IPython.display import display, Markdown, Image
warnings.filterwarnings("ignore")
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").exists())
REP, FIG = ROOT / "reports", ROOT / "_archive" / "thesis_figures_old" / "_old"

def load(*p):
    f = REP.joinpath(*p)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

def fig(name, width=900):
    f = FIG / name
    display(Image(filename=str(f), width=width) if f.exists() else Markdown(f"*Рисунка `{name}` ще немає — `python _archive/thesis_figures_old/_old/make_figs_ch3.py`.*"))

def missing(what):
    display(Markdown(f"> ⏳ **Ще не пораховано:** {what}"))

fmt = lambda v: f"{v:+.3f}".replace(".", ",") if isinstance(v, (int, float)) else v
print("Корінь:", ROOT)
""")

md(r"""
## 2. Проблема на даних: індекс «бачить» мову

Таблиця каналів зі звіту SQI-E: сирий індекс і частка російськомовних постів. Якщо індекс міряє лише поведінку
джерела, частка рос. мови не мала б пояснювати оцінку *всередині* однієї еталонної групи.
""")
code(r"""
src = REP / "m3_sqi_e" / "sqi_e_v2_lang_balanced" / "sources.csv"
t = pd.read_csv(src, encoding="utf-8-sig")
grp_uk = {"imi_white": "білий список ІМІ", "official_list": "переліки СБУ/РНБО", "unlabeled": "без мітки"}
t["група"] = t["grp"].map(grp_uk)
display(t[["channel", "група", "posts", "share_ru", "SQI", "SQI_E"]].sort_values("SQI").round(3).reset_index(drop=True))
imi = t[t.grp == "imi_white"]
display(Markdown(f"У межах білого списку ІМІ кореляція Спірмена SQI з часткою рос. постів: "
                 f"**{imi[['SQI','share_ru']].corr('spearman').iloc[0,1]:+.2f}** "
                 f"(напр., radiosvoboda — 100 % ru — має один з найнижчих SQI серед ІМІ)."))
""")

md(r"""
## 3. Події: пости різних каналів про ту саму новину

Ембедінги multilingual-e5 (текст очищено від посилань і підписів каналів) → онлайн-кластеризація з порогом
близькості 0,92 у вікні 48 год, подія триває не довше 72 год. Ембедінги багатомовні, тож у подію потрапляють
пости обома мовами.
""")
code(r"""
s = load("m3_events", "events_v2", "stats.json")
display(pd.Series({"постів": s["posts"], "подій": s["events"], "подій з ≥ 2 джерелами": s["events_multi_source"],
                   "подій з ≥ 5 джерелами": s["events_ge5_sources"],
                   "частка постів у багатоджерельних подіях": f'{100*s["posts_in_multi_source_events_share"]:.1f} %',
                   "поріг / вікно, год": f'{s["threshold"]} / {s["window_h"]}'}, name="events_v2").to_frame())
sample = (REP / "m3_events" / "events_v2" / "review_sample.md").read_text(encoding="utf-8").split("## ")[1]
display(Markdown("**Приклад події** (з вибірки для ручної перевірки):\n\n## " + sample))
""")

md(r"""
## 4. SQI-E: поправка на подію (H1, H2)

Для кожного поста — очікуваний рівень події μ* (середнє інших джерел на тій самій події, мовно-збалансоване:
окремо по uk і ru з рівними вагами, інакше канали з переліків порівнювались би з такими самими рос.-мовними) →
надлишок r = x − μ* → x_adj = m + r іде в ту саму модель SQI.

Валідація: **AUC** розрізнення білого списку ІМІ і переліків СБУ/РНБО за індексом каналу; **OLS на рівні постів**
з кластерним бутстрепом за каналами (90 % ДІ): ефект групи «переліки» і ефект рос. мови.
""")
code(r"""
rows = []
for run, name in [("sqi_e_v2_naive", "база, наївний μ"), ("sqi_e_v2_lang_balanced", "база, мовно-збаланс. μ"),
                  ("sqi_e_v3_aug", "+ переклади, мовно-збаланс. μ")]:
    m = load("m3_sqi_e", run, "metrics.json")
    if m is None: missing(run); continue
    rows.append({"запуск": name, "AUC сирий → SQI-E": f'{m["H2_auc_raw"]:.3f} → {m["H2_auc_event_adjusted"]:.3f}',
                 "ефект групи": f'{m["H5_group_effect_raw"]["coef"]:.3f} → {m["H5_group_effect_adjusted"]["coef"]:.3f}',
                 "ефект мови": f'{m["H5_language_effect_raw"]["coef"]:.3f} → {m["H5_language_effect_adjusted"]["coef"]:.3f}',
                 "Спірмен SQI vs експозиція": f'{m["H1_spearman_SQI_vs_exposure_raw"]:.2f} → {m["H1_spearman_SQI_vs_exposure_adjusted"]:.2f}'})
display(pd.DataFrame(rows))
""")
md(r"""
**Висновок.** Сама поправка на подію **не підвищує AUC** (H2 не підтверджено: 0,929 → 0,917), але зменшує ефект мови.
H1 поки не перевірено чесно: «експозиція» (вага тематики каналу) рахується з тих самих подій → потрібна незалежна міра
тематики. Головне відкриття цього кроку — мовний ефект великий і переживає поправку на подію → наступні кроки.
""")

md(r"""
## 5. Тест перекладу: чи реагує детектор на мову, а не на зміст (H3)

Пост перекладається на іншу мову звичайною моделлю перекладу (не генеративною LLM), обидві версії оцінює той самий
детектор. Зміст однаковий → оцінки мали б збігатися. Δk1 = k1(переклад) − k1(оригінал), 90 % ДІ.
Перевірено двома **незалежними перекладачами** (NLLB-200 і M2M-100), щоб виключити вплив конкретного перекладача.
""")
code(r"""
def tt(run):
    m = load("m1_translation", run, "metrics.json")
    if m is None: return None
    keys = ["telegram_uk_to_ru", "telegram_ru_to_uk", "unlp_uk_to_ru", "unlp_ru_to_uk"]
    return {k.replace("_to_", " → ").replace("telegram_", "Telegram ").replace("unlp_", "UNLP "):
            f'{fmt(m[k]["mean_delta_k1"])} [{fmt(m[k]["ci90"][0])}; {fmt(m[k]["ci90"][1])}]' for k in keys}
cols = {"NLLB": tt("translation_v1"), "M2M-100": tt("translation_m2m_base")}
display(pd.DataFrame({k: v for k, v in cols.items() if v}))
fig("fig3_1_translation_test.png")
""")
md(r"""
### Природні пари перекладів (без машинного перекладу)
Канали передруковують одне одного іншою мовою — той самий зміст, переклад зробив редактор. Пари: пости однієї події з
різних каналів, uk і ru, косинусна близькість ≥ поріг, взаємно найкращий збіг. Δ = k1(ru) − k1(uk).
""")
code(r"""
npm = load("m1_translation", "natural_pairs_v2", "metrics.json")
names = {"gemma2_2b_lora_v1_fold0": "Gemma база", "gemma2_2b_lora_aug_v1_fold0": "Gemma + переклади",
         "xlmr_large_v1_fold0": "XLM-R", "baseline_tfidf_fold0": "TF-IDF"}
if npm is None:
    missing("природні пари (research/core/C3_translation_test/natural_pairs.py)")
else:
    rows = {}
    for thr, o in npm["by_threshold"].items():
        r = {"пар": o["pairs"]}
        for m, n in names.items():
            if m in o:
                r[n] = f'{fmt(o[m]["mean_k1_ru_minus_uk"])} [{fmt(o[m]["ci90"][0])}; {fmt(o[m]["ci90"][1])}]'
        rows[f"поріг {thr}"] = r
    display(pd.DataFrame(rows).T)
    sp = pd.read_csv(REP / "m1_translation" / "natural_pairs_v2" / "pairs_sample.csv", encoding="utf-8-sig")
    display(Markdown("**Приклад пари:**")); display(sp[["ru_channel", "uk_channel", "sim", "ru_text", "uk_text"]].head(2))
fig("fig3_6_natural_pairs.png")
""")
md(r"""
**Висновок H3 ✅.** Переклад на російську **підвищує** оцінку, на українську — **знижує**, з обома перекладачами.
Протилежні знаки за напрямами виключають пояснення шумом перекладу (шум зміщував би обидва напрями однаково).
На **природних парах** (переклав редактор, не модель) рос. версія теж вища (+0,083 у бази) — ярлик реальний.
Знак визначає мова, а не група каналу.
""")

md(r"""
## 6. Механізм: «тінь» мови в навчальних даних

Ідея автора: у навчальному наборі UNLP маніпулятивних постів **62 % серед українських і 75 % серед російських** →
модель засвоює хибну кореляцію «рос. мова → маніпуляція» (shortcut learning). Перевірка — частка хибних спрацювань
на **нейтральних** постах тесту (без жодної техніки) окремо за мовою.
""")
code(r"""
h4 = load("m1_translation", "h4_full_eval.json")
b = h4["base"]["test_fpr_neutral"]
display(pd.DataFrame({"хибні спрацювання на нейтральних постах": {"українська": f'{100*b["uk"]:.1f} %', "російська": f'{100*b["ru"]:.1f} %'}}))
""")
md("Нейтральний російськомовний пост модель помилково звинувачує **вдвічі частіше** — це і є «тінь» мови.")

md(r"""
## 7. Донавчання на парах перекладів (H4)

Кожен навчальний пост UNLP перекладено на іншу мову (NLLB) і додано до навчання **з тими самими мітками**.
Мова перестає бути підказкою. Валідація й тест — лише оригінали. Модель: `gemma2_2b_lora_aug_v1` (5 фолдів).
""")
code(r"""
r = {}
for k, name in [("base", "база"), ("aug", "+ переклади")]:
    x = h4[k]
    r[name] = {"macro-F1 Private": f'{x["test_private_macro_f1"]:.3f} [{x["test_private_ci_lo"]:.3f}; {x["test_private_ci_hi"]:.3f}]',
               "uk / ru macro-F1": f'{x["test_uk_macro_f1"]:.3f} / {x["test_ru_macro_f1"]:.3f}',
               "FPR нейтральних uk / ru": f'{100*x["test_fpr_neutral"]["uk"]:.1f} % / {100*x["test_fpr_neutral"]["ru"]:.1f} %',
               "розрив FPR ru − uk": f'{100*x["test_fpr_gap_ru_minus_uk"]:.1f} п. п.'}
display(pd.DataFrame(r))
d = h4["private_diff_aug_minus_base"]
display(Markdown(f'Парна різниця Private (бутстреп): **{fmt(d["mean"])}** [{fmt(d["ci95"][0])}; {fmt(d["ci95"][1])}] — не значуща.'))
def mad(run):
    m = load("m1_translation", run, "metrics.json")
    return None if m is None else (abs(m["telegram_uk_to_ru"]["mean_delta_k1"]) + abs(m["telegram_ru_to_uk"]["mean_delta_k1"])) / 2
t2 = {"NLLB (бачила в навчанні)": [mad("translation_v1"), mad("translation_v1_aug")],
      "M2M-100 (не бачила)": [mad("translation_m2m_base"), mad("translation_m2m_aug")]}
display(pd.DataFrame({k: {"база": f"{v[0]:.3f}", "+ переклади": f"{v[1]:.3f}"} for k, v in t2.items() if None not in v}).T
        .rename_axis("середній |Δk1| Telegram"))
fig("fig3_2_fpr_quality.png"); fig("fig3_5_learning_curves.png")
""")
md(r"""
**Висновок H4 ✅.** Розрив хибних спрацювань між мовами зменшився втричі, мовний зсув у тесті перекладу — удвічі,
**в тому числі на перекладах M2M-100, яких модель не бачила** (тобто вона не просто звикла до стилю NLLB).
Якість без значущої зміни (формулювати «без значущої втрати якості»: нижня межа ДІ −0,017).
""")

md(r"""
## 8. Наслідки для індексу джерела

Усі ≈ 78 тис. постів перераховано новою моделлю, SQI-E — на тих самих подіях.
""")
code(r"""
fig("fig3_3_index_effects.png"); fig("fig3_4_channels_sqi_e.png", 700)
""")
md(r"""
Прибирання мовного ярлика **посилює** розрізнення джерел: AUC 0,929 → 0,952, ефект групи 0,215 → 0,238 (SQI-E), а
ефект мови 0,131 → 0,048. Найнаочніше — radiosvoboda (білий список ІМІ, 100 % ru): SQI-E 70 → 84.
""")

md(r"""
## 9. Залишок мови й абляції (H5)

**Абляції** — що дає кожен компонент; **ефект мови в межах каналу** — лише двомовні канали з фіксованими ефектами
каналу (той самий автор, різна мова). **Контрфактична перевірка** — пости двомовних каналів перекладено на одну мову:
розрив = зміст + мова.
""")
code(r"""
abl = REP / "m3_sqi_e" / "ablations" / "ablations_v1" / "table.csv"
a = pd.read_csv(abl, encoding="utf-8-sig")
a["model"] = a["model"].str.replace("_fold0", "").map({"gemma2_2b_lora_v1": "база", "gemma2_2b_lora_aug_v1": "+ переклади"}).fillna(a["model"])
display(a[["model", "config", "auc", "group", "lang", "lang_within", "lang_within_lo", "lang_within_hi", "kendall_vs_raw"]].round(3))
det = REP / "m3_sqi_e" / "ablations" / "ablations_detectors" / "table.csv"
if det.exists():
    display(Markdown("**Стійкість до детектора** (TF-IDF, XLM-R):"))
    display(pd.read_csv(det, encoding="utf-8-sig")[["model", "config", "auc", "group", "lang", "lang_within"]].round(3))
else:
    missing("абляції з детекторами TF-IDF і XLM-R (черга core_finish, крок 7)")
for run in ["gemma2_2b_lora_v1", "gemma2_2b_lora_aug_v1"]:
    h = load("m3_sqi_e", f"h5_within_channel_{run}_nllb.json")
    if h is None: missing(f"H5 у межах каналу для {run}"); continue
    display(Markdown(f"**{run}** — у межах двомовних каналів: розрив {fmt(h['gap_orig']['mean'])} = "
                     f"зміст {fmt(h['gap_content']['mean'])} {h['gap_content']['ci90']} + мова {fmt(h['gap_language']['mean'])} {h['gap_language']['ci90']}"))
    display(pd.DataFrame(h["channels"]).T)
""")

md("## 10. Підсумок гіпотез")
code(r"""
display(pd.DataFrame([
    ["H1", "сирий SQI штрафує «важку» тематику", "❌", "незалежна міра (словник + e5): воєнні пости k1 −0,014 [−0,029; 0,000]"],
    ["H2", "поправка на подію сама покращує AUC", "❌", "0,929 → 0,917"],
    ["H3", "детектор має мовний ярлик", "✅", "uk→ru +0,096 / ru→uk −0,070 (NLLB); +0,090 / −0,046 (M2M-100)"],
    ["H4", "донавчання на перекладах прибирає ярлик без втрати якості", "✅", "розрив FPR 24,4 → 7,4 п. п.; Private −0,004 (н. з.)"],
    ["H5", "ефект мови зникає, ефект групи лишається", "⏳", "між каналами 0,131 → 0,048; група 0,215 → 0,238; у межах каналу — див. розд. 9"],
    ["H6", "вибірковість (замовчування) — окремий сигнал", "❌", "після контролю мови AUC 0,929 → 0,631: артефакт мовного зміщення подій"],
], columns=["гіпотеза", "формулювання", "стан", "головна цифра"]))
""")

nb = nbf.v4.new_notebook(); nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "prizma", "display_name": "Python (prizma)", "language": "python"}
out = ROOT / "notebooks" / "06_core_sqi_e.ipynb"; nbf.write(nb, out); print("Створено", out)

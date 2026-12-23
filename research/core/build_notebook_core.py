"""Створює й виконує ноутбук notebooks/06_core_sqi_l.ipynb — ядро роботи: підсумковий індекс SQI-L.

    python research/core/build_notebook_core.py

Нічого не навчає: читає готові звіти з reports/ (CPU, ≈ 1 хв).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nbformat as nbf  # noqa: E402
from notebooks_kit import PRELUDE, code, execute, md, save  # noqa: E402

cells = [md(r"""
# Ядро роботи. Оцінка надійності джерела з корекцією мови (SQI-L)

**Проблема.** Простий індекс (SQI) змішує поведінку джерела з мовою: детектор технік вище оцінює російськомовний
пост навіть тоді, коли зміст той самий. Перевірялася і друга причина спотворення — склад подій, про які пише джерело.

**Підсумковий індекс — SQI-L** (language-adjusted): оцінки детектора, **донавченого на парах перекладів**, зведені
емпірико-баєсовою агрегацією з вагами давності й 90 % інтервалом. Поправку на подію перевірено й **не включено**.

**Зміст:** 1. Мовне зміщення детектора (H3) · 2. Донавчання на перекладах (H4) · 3. Варіанти індексу (H5) ·
4. Мова всередині двомовних каналів (H5′) · 5. Чому без поправки на подію · 6. Рейтинг каналів · 7. Стійкість ·
8. Підсумок гіпотез і обмеження
"""), code(PRELUDE),
    md(r"""
## 1. Мовне зміщення детектора (H3)
Той самий пост перекладається іншою мовою, і обидві версії оцінює той самий детектор. Оцінки мали б збігатися.
Δ = оцінка перекладу − оцінка оригіналу. Два незалежні перекладачі: NLLB-200 і M2M-100.
"""),
    code(r'''
rows = {}
for run, name in [("translation_v1", "базова модель, NLLB"), ("translation_m2m_base", "базова модель, M2M-100"),
                  ("translation_v1_aug", "донавчена, NLLB"), ("translation_m2m_aug", "донавчена, M2M-100")]:
    m = load(f"m1_translation/{run}/metrics.json")
    rows[name] = {k: ci(m[k]["mean_delta_k1"], m[k]["ci90"]) for k in ["telegram_uk_to_ru", "telegram_ru_to_uk"]}
display(pd.DataFrame(rows).T.rename(columns={"telegram_uk_to_ru": "Telegram uk → ru", "telegram_ru_to_uk": "Telegram ru → uk"}))
'''),
    code(r'''
back = load("m1_translation/review_dec_analysis_v1/metrics.json")["R10_back_translation"]["base"]
display(pd.DataFrame({d: {"шум перекладу (туди й назад)": back[d]["noise_k1"], "мовна частина": back[d]["language_k1"],
                          "разом": back[d]["total_k1"]} for d in ["uk_to_ru", "ru_to_uk"]}).T.round(3))
'''),
    md("Переклад на російську підвищує оцінку, на українську знижує, а шум самого перекладу малий: **H3 підтверджено**."),
    md(r"""
## 2. Донавчання на парах перекладів (H4)
Кожен навчальний пост UNLP перекладено іншою мовою й додано з тими самими мітками. Найпряміша перевірка — частка
хибних спрацювань на **тих самих нейтральних текстах** двома мовами.
"""),
    code(r'''
r = load("m1_translation/review_dec_analysis_v1/metrics.json")["R11_fpr_same_texts"]
h4 = load("m1_translation/h4_full_eval.json")
rows = {}
for k, name in [("base", "базова"), ("aug", "донавчена на перекладах")]:
    rows[name] = {"розрив на тих самих текстах, в. п.": round(100 * r[k]["same_text_gap"], 1),
                  "macro-F1, закритий тест UNLP": round(h4[k]["test_private_macro_f1"], 3),
                  "macro-F1 uk / ru": f'{h4[k]["test_uk_macro_f1"]:.3f} / {h4[k]["test_ru_macro_f1"]:.3f}'}
display(pd.DataFrame(rows).T)
d = h4["private_diff_aug_minus_base"]
display(Markdown(f'Різниця macro-F1: **{ci(d["mean"], d["ci95"])}** — не значуща. **H4 підтверджено частково.**'))
'''),
    md(r"""
## 3. Варіанти індексу (H5)
Один і той самий масив постів, п'ять способів зведення. **AUC** — розрізнення білого списку ІМІ й переліків СБУ/РНБО;
ефекти групи й мови — регресія на рівні постів, 90 % інтервали з бутстрепом за каналами.
"""),
    code(r'''
c = load("m3_sqi_e/review_dec_corpus_v2/metrics.json")
names = {"1_raw": "1. без поправок (SQI)", "3_lang": "3. SQI-L: лише корекція мови (підсумковий)",
         "4_both": "4. мова + подія (усі події)", "5_valid": "5. мова + подія (двомовні події)"}
v = pd.DataFrame({n: {"AUC": round(c["auc"][k], 3), "ефект групи": ci(c["effects"][k]["group"]["coef"], c["effects"][k]["group"]["ci90"]),
                      "ефект мови": ci(c["effects"][k]["language"]["coef"], c["effects"][k]["language"]["ci90"])}
                  for k, n in names.items()}).T
display(v)
fig, ax = plt.subplots(figsize=(9, 3.6))
for i, (k, n) in enumerate(names.items()):
    for j, (e, color) in enumerate([("group", "#1565c0"), ("language", "#ef6c00")]):
        x = c["effects"][k][e]
        ax.errorbar(x["coef"], i + j * 0.22, xerr=[[x["coef"] - x["ci90"][0]], [x["ci90"][1] - x["coef"]]], fmt="o", color=color,
                    label={"group": "ефект групи", "language": "ефект мови"}[e] if i == 0 else None)
ax.set_yticks(range(len(names)), list(names.values())); ax.invert_yaxis(); ax.axvline(0, color="black", lw=.8); ax.legend(frameon=False)
plt.show()
display(Markdown(f'AUC зростає з {c["auc"]["1_raw"]:.3f} до {c["auc"]["3_lang"]:.3f}, але приріст незначущий; сама частка '
                 f'російськомовних постів каналу дає AUC {c["auc_share_ru"]:.3f}, тому AUC не є достатнім доказом валідності. '
                 '**H5 підтверджено частково.**'))
'''),
    md(r"""
## 4. Мова всередині двомовних каналів (H5′)
П'ять каналів пишуть обома мовами. Пости перекладено на одну мову: розрив, що лишився, — зміст; решта — мова.
"""),
    code(r'''
h = load("m1_translation/review_dec_analysis_v1/metrics.json")["R13_H5prime"]
rows = {}
for k, n in [("base", "базова модель"), ("aug", "донавчена на перекладах")]:
    x = h[k]
    rows[n] = {"розрив ru − uk": round(x["gap_orig"], 3), "зміст": round(x["gap_content"], 3),
               "мова": ci(x["gap_language"], x["gap_language_ci90"]), "у межах ±0,02": "так" if x["equivalent_within_0.02"] else "ні"}
display(pd.DataFrame(rows).T)
'''),
    md(r"""
## 5. Чому без поправки на подію (H1, H2, H6)
Ідея була: порівнювати пост з іншими джерелами на тій самій події. Перевірки показали, що позірні подієві ефекти
зумовлювалися мовою: на подіях, де інші джерела пишуть лише мовою поста, поправка стирає і різницю між групами.
"""),
    code(r'''
rows = {}
for k, n in [("same", "інші джерела лише мовою поста"), ("both", "інші джерела обома мовами"), ("other", "лише іншою мовою")]:
    x = c["R1_decomposition"][k]
    rows[n] = {"частка постів": f'{100 * x["share_posts"]:.0f} %', "зміна ефекту мови": ci(x["language"]["diff"], x["language"]["ci90"]),
               "зміна ефекту групи": ci(x["group"]["diff"], x["group"]["ci90"])}
display(pd.DataFrame(rows).T)
d = c["effects_diff"]["5_valid-3_lang"]
display(Markdown(f'Понад корекцію мови подієва поправка додає лише: мова {ci(d["language"]["diff"], d["language"]["ci90"])}, '
                 f'група {ci(d["group"]["diff"], d["group"]["ci90"])}.'))
'''),
    md("## 6. Рейтинг каналів SQI-L\n90 % інтервал — ширший із двох: бета-інтервал і блоковий бутстреп за днями."),
    code(r'''
t = table("m3_sqi_e/sqil_channels_v2/channels.csv").sort_values("3_lang").reset_index(drop=True)
lo, hi = np.minimum(t.ci_lo, t.block_lo), np.maximum(t.ci_hi, t.block_hi)
fig, ax = plt.subplots(figsize=(9, 8))
for i, row in t.iterrows():
    ax.errorbar(row["3_lang"], i, xerr=[[row["3_lang"] - lo[i]], [hi[i] - row["3_lang"]]], fmt="o", color=COL[row.grp], capsize=2)
ax.set_yticks(range(len(t)), t.channel); ax.set_xlabel("SQI-L (0–100)")
ax.legend(handles=[plt.Line2D([], [], color=COL[g], marker="o", ls="", label=GRP[g]) for g in ["imi_white", "unlabeled", "official_list"]], frameon=False)
plt.tight_layout(); plt.show()
m = load("m3_sqi_e/sqil_channels_v2/metrics.json")
display(pd.Series({GRP[g]: x for g, x in m["median_by_group"].items()}, name="медіана SQI-L").to_frame())
'''),
    md("`textyorgua` (білий список) низький, бо цитує пропаганду, щоб її розібрати, а детектор не відрізняє цитату від мови автора."),
    md("## 7. Стійкість рейтингу"),
    code(r'''
display(pd.Series({
    "правильних пар «ІМІ вище за переліки»": m["pairs_correct"].replace("\ufffd", "з").replace("�", "з"),
    "τ Кендалла з рейтингом без поправок": m["kendall_vs_raw"],
    "напіврозпад ваги 15 / 60 діб, τ Кендалла з 30": f'{m["tau_days"]["15"]["kendall_vs_30"]} / {m["tau_days"]["60"]["kendall_vs_30"]}',
    "AUC без textyorgua": m["auc_without"]["textyorgua"]["3_lang"],
    "AUC без radiosvoboda": m["auc_without"]["radiosvoboda"]["3_lang"],
}, name="значення").to_frame())
'''),
    md(r"""
## 8. Підсумок гіпотез і обмеження

| Гіпотеза | Зміст | Вердикт |
|---|---|---|
| H1, H1′ | воєнна тематика / склад подій зміщують рейтинг | не підтверджено |
| H2, H2′ | поправка на подію покращує точність / зменшує залежність від подій | не підтверджено |
| H3 | детектор має мовне зміщення | **підтверджено** |
| H4 | донавчання на перекладах прибирає зміщення без втрати якості | підтверджено частково |
| H5 | скоригований рейтинг розрізняє групи, а не мови | підтверджено частково |
| H5′ | мовна частка всередині двомовних каналів у межах ±0,02 | **підтверджено** |
| H6 | замовчування подій — окремий сигнал | не підтверджено |

**Обмеження:** мова збігається з еталонною групою каналів; еталонна вибірка мала (20 каналів); розмітку перевіряв
лише автор; один часовий зріз 2026 р.

Історія перевірок (базова модель, перші форми поправки на подію, абляції) — `research/core/README.md` і git.
""")]

if __name__ == "__main__":
    nb = nbf.v4.new_notebook(cells=cells)
    execute(nb)
    print("Створено", save(nb.cells, "06_core_sqi_l.ipynb"))

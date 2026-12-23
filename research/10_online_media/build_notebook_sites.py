"""Створює й виконує ноутбук notebooks/08_sites_factcheck.ipynb — онлайн-видання та зіставлення зі спростуваннями.

    python research/10_online_media/build_notebook_sites.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nbformat as nbf  # noqa: E402
from notebooks_kit import PRELUDE, code, execute, md, save  # noqa: E402

cells = [md(r"""
# Онлайн-видання і фактчекінг

**Зміст:** 1. Архів статей · 2. Чому для статей окрема модель · 3. Індекс сайтів · 4. Спростування: архів, правило й модель збігів
"""), code(PRELUDE),
    md("## 1. Архів статей"),
    code(r'''
s = load("m10_online_media/web_archive_v1/collect_stats.json")
display(Markdown(f'Період {s["since"]} — {s["until"]}, не більше {s["per_day"]} статей на день на сайт. Зібрано **{s["total_saved"]:,}** статей '
                 f'і {s["total_alt"]:,} іншомовних версій.'.replace(",", " ")))
'''),
    md(r"""
## 2. Окрема модель для статей
Модель, навчена на постах, на абзацах статей хибно «тривожить»: журналістський текст для неї незвичний.
"""),
    code(r'''
a = load("m10_online_media/art_model_eval_v1/metrics.json")
display(pd.DataFrame({n: {"частка абзаців «з технікою»": f'{a[k]["articles"]["pred_any_share"]:.1%}',
                          "точність": round(a[k]["articles"]["any_precision"], 2), "повнота": round(a[k]["articles"]["any_recall"], 2)}
                      for k, n in [("base", "модель постів"), ("new", "модель статей")]}).T)
display(Markdown(f'Еталонна частка — {a["base"]["articles"]["gold_any_share"]:.1%} ({a["n_articles"]} абзаців, розмітка мовною моделлю).'))
'''),
    md("## 3. Індекс сайтів\nОдиниця — стаття (середнє за абзацами). Оцінка відносна: порівнює сайти між собою."),
    code(r'''
m = load("m10_online_media/sqi_sites_v1/metrics.json")
t = table("m10_online_media/sqi_sites_v1/sources.csv").sort_values("SQI")
fig, ax = plt.subplots(figsize=(9, 7))
for i, row in enumerate(t.itertuples()):
    ax.errorbar(row.SQI, i, xerr=[[row.SQI - row.SQI_ci_lo], [row.SQI_ci_hi - row.SQI]], fmt="o", color=COL[row.grp], capsize=2)
ax.set_yticks(range(len(t)), t.channel.str.replace("web:", "")); ax.set_xlabel("SQI сайту (0–100)")
ax.legend(handles=[plt.Line2D([], [], color=COL[g], marker="o", ls="", label=GRP[g]) for g in ["imi_white", "unlabeled", "sanctioned"]], frameon=False)
plt.tight_layout(); plt.show()
a = m["AUC_sanctioned_vs_imi"]
display(Markdown(f'AUC «санкційні проти білого списку»: **{a["raw"]:.3f}**, p = {a["exact_p_raw"]:.2f}. Санкційних сайтів лише {a["n_low"]}, '
                 'тому різниця **не є значущою**.'))
display(table("m10_online_media/sqi_sites_v1/lang_pairs_by_site.csv").rename(columns={"channel": "сайт", "pairs": "пар мовних версій"}))
'''),
    md("## 4. Фактчекінг"),
    code(r'''
f = load("m11_factcheck/factcheck_archive_v1/collect_stats.json")
x = load("m11_factcheck/claim_xenc_v1/metrics.json")
display(Markdown(f'Архів спростувань: {f["total_saved"]:,} матеріалів і {f["total_alt"]:,} іншомовних версій.'.replace(",", " ")))
rows = {n: {"точність": round(x[k]["precision"], 2), "повнота": round(x[k]["recall"], 2)}
        for k, n in [("rule", "правило (слова + e5)"), ("model_at_threshold", "власна модель"), ("rule_or_model", "правило або модель")]}
display(pd.DataFrame(rows).T)
display(Markdown(f'Пар для навчання — {x["n_pairs"]}, збігів серед них — {x["n_match"]}; оцінка на відкладених фолдах.'))
'''),
    code(r'''
g = load("m11_factcheck/author_agreement_v1/agreement.json")
s = load("m11_factcheck/claim_matches_v2/summary.json")
display(Markdown(f'Сліпа перевірка автора ({g["n"]} пар): α = {g["alpha_4"]:.2f}. Знайдено **{s["matches"]}** збігів: '
                 f'{s["by_stance"]["spread"]} «повторює», {s["by_stance"]["debunk"]} «спростовує».'))
''')]

if __name__ == "__main__":
    nb = nbf.v4.new_notebook(cells=cells)
    execute(nb)
    print("Створено", save(nb.cells, "08_sites_factcheck.ipynb"))

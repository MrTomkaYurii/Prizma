"""Підсумкові розділи ноутбуків 01–05: що зрештою увійшло в систему.

Основна частина цих ноутбуків — хід дослідження (зокрема пілоти). Тут — фінальний результат, прочитаний зі звітів.
Генератори build_notebook_m*.py додають ці клітинки самі (final_cells). Щоб оновити вже виконані ноутбуки без
повторення важких розрахунків (виконуються лише нові клітинки, старі виходи зберігаються):

    python research/notebooks_final.py
"""
import nbformat as nbf

from notebooks_kit import PRELUDE, ROOT, TAG, code, execute, md

NOTEBOOKS = {"01": "01_text_techniques.ipynb", "02": "02_telegram_collection.ipynb", "03": "03_source_index.ipynb",
             "04": "04_images.ipynb", "05": "05_narratives.ipynb"}

BANNER = ("> **Як читати.** Розділи нижче показують хід дослідження (зокрема пілотні перевірки). "
          "**Підсумковий результат — в останньому розділі «Підсумок: що увійшло в систему».**")

SECTIONS = {
    "01": [
        md(r"""
## Підсумок: що увійшло в систему
Основний детектор постів — **Gemma 2-2B + LoRA, донавчена на парах перекладів** (`gemma2_2b_lora_aug_v1`): якість
та сама, а мовне зміщення майже прибране (ноутбук 06). Для статей онлайн-видань — окрема модель `gemma2_2b_lora_art_v1`.
"""),
        code(r'''
h4 = load("m1_translation/h4_full_eval.json")
t = {n: {"macro-F1 (закритий тест UNLP)": round(h4[k]["test_private_macro_f1"], 3),
         "F1 uk / ru": f'{h4[k]["test_uk_macro_f1"]:.3f} / {h4[k]["test_ru_macro_f1"]:.3f}',
         "хибні спрацювання uk / ru": f'{100*h4[k]["test_fpr_neutral"]["uk"]:.1f} % / {100*h4[k]["test_fpr_neutral"]["ru"]:.1f} %',
         "ECE після калібрування": round(h4[k]["test_ece_calibrated"], 3)}
     for k, n in [("base", "Gemma базова"), ("aug", "Gemma + переклади (основна)")]}
display(pd.DataFrame(t).T)
a = load("m10_online_media/art_model_eval_v1/metrics.json")
s = {n: {"частка «є техніка» (еталон / модель)": f'{a[k]["articles"]["gold_any_share"]:.1%} / {a[k]["articles"]["pred_any_share"]:.1%}',
         "точність": round(a[k]["articles"]["any_precision"], 2), "повнота": round(a[k]["articles"]["any_recall"], 2)}
     for k, n in [("base", "модель постів"), ("new", "модель статей (art_v1)")]}
display(Markdown("**Абзаци статей** (еталон — розмітка мовною моделлю):")); display(pd.DataFrame(s).T)
'''),
    ],
    "02": [
        md("## Підсумок: що увійшло в систему\nПовний збір за реєстром `configs/sources/channels_seed.csv` (замість пробної вибірки)."),
        code(r'''
con = db("telegram/posts.sqlite")
if con:
    q = pd.read_sql("""select c.grp, count(distinct p.channel) as channels, count(*) as posts, min(p.date) as first, max(p.date) as last,
                              sum(p.has_photo) as with_photo
                       from posts p join channels c on c.handle = p.channel group by c.grp""", con)
    q["grp"] = q.grp.map(GRP)
    display(q.rename(columns={"grp": "група", "channels": "каналів", "posts": "повідомлень у базі", "first": "перше", "last": "останнє", "with_photo": "з фото"}))
r = load("m3_sqi_e/review_dec_corpus_v2/metrics.json")
display(Markdown(f'База поповнюється живим конвеєром. **Зафіксований масив дослідження:** {r["posts"]:,} постів із {r["channels"]} каналів.'.replace(",", " ")))
'''),
    ],
    "03": [
        md(r"""
## Підсумок: що увійшло в систему
Підсумковий індекс — **SQI-L**: та сама емпірико-баєсова агрегація, що вище, але на оцінках детектора, донавченого на
перекладах. Детально — ноутбук 06.
"""),
        code(r'''
t = table("m3_sqi_e/sqil_channels_v2/channels.csv").sort_values("3_lang", ascending=False).reset_index(drop=True)
t["група"] = t.grp.map(GRP)
display(t[["channel", "група", "posts", "3_lang", "block_lo", "block_hi", "raw", "share_ru"]]
        .rename(columns={"channel": "канал", "posts": "постів", "3_lang": "SQI-L", "block_lo": "інтервал від", "block_hi": "до",
                         "raw": "SQI без корекції", "share_ru": "частка рос."}).round(2))
m = load("m3_sqi_e/sqil_channels_v2/metrics.json")
display(Markdown(f'AUC (білий список ІМІ проти переліків) **{m["auc"]:.3f}**; медіани: ' +
                 ", ".join(f'{GRP[g]} — {x}' for g, x in m["median_by_group"].items())))
'''),
    ],
    "04": [
        md(r"""
## Підсумок: що увійшло в систему
Повний архів фото (замість пілоту): відбиток **PDQ** для пошуку повторів і **OCR** тексту на зображенні. У застосунку
фото показується окремим блоком і лише за ознак маніпуляції. Zero-shot відповідність «фото — підпис» (SigLIP 2) як
сигнал **не включено**.
"""),
        code(r'''
con = db("telegram/posts.sqlite")
if con:
    q = pd.read_sql("""select c.grp, count(*) as photos, avg(case when i.pdq is not null then 1.0 else 0 end) as pdq,
                              sum(i.ocr_chars is not null) as ocr_done,
                              avg(case when i.ocr_chars >= 10 then 1.0 when i.ocr_chars is not null then 0 end) as with_text
                       from images i join channels c on c.handle = i.channel group by c.grp""", con)
    q["grp"] = q.grp.map(GRP)
    display(q.rename(columns={"grp": "група", "photos": "фото в базі", "pdq": "з відбитком PDQ", "ocr_done": "пройшли OCR", "with_text": "з текстом (≥ 10 символів) серед них"}).round(2))
'''),
    ],
    "05": [
        md(r"""
## Підсумок: що увійшло в систему
Пілот на 308 постах виріс у **політичний шар**: модель `targets_xlmr_claude_aug_v2_ens` (XLM-R-large, ансамбль 5 фолдів)
визначає політичність, наратив, мішень і тон. Розмітку робила мовна модель, автор — сліпа вибіркова перевірка.
Політичну орієнтацію джерела не класифікуємо.
"""),
        code(r'''
m = load("m7_political/targets_xlmr_claude_aug_v2/metrics.json")
al = m["author_ensemble"]["alpha_vs_author"]
names = {"relevant": "політичність", "any_narrative": "є наратив", "target_tone_all_actors": "мішень і тон"}
display(pd.DataFrame({names.get(k, k): {"α з розміткою автора": round(v["alpha"], 3), "згода": f'{v["agree"]:.1%}'}
                      for k, v in al.items() if isinstance(v, dict) and "alpha" in v and k in names}).T)
display(Markdown(f'Навчальний пул — {m["n_pool"]} постів, перевірка автора — {m["n_author"]}.'))
'''),
        code(r'''
a = load("m7_political/asymmetry_aug_v2/metrics.json")
s = pd.Series(a["corpus_neg_share"]).sort_values()
ax = s.plot.barh(color="#1565c0", figsize=(8, 3.8)); ax.set_xlabel("частка негативного тону щодо мішені в політичних постах")
plt.tight_layout(); plt.show()
n = lambda x: f"{x:,}".replace(",", " ")
display(Markdown(f'Політичних постів: {n(a["political_posts"])} із {n(a["posts"])}. Асиметрія тону `k3_sd` розрізняє групи з AUC '
                 f'{a["variants"]["k3_sd"]["auc"]:.2f}. Коди мішеней A1–A10 — `configs/codebooks/codebook_v2.md`.'))
'''),
    ],
}


def final_cells(key: str):
    """Клітинки підсумкового розділу: вступний рядок, преамбула і висновки."""
    head, *rest = SECTIONS[key]
    return [head, code(PRELUDE), *rest]


def banner():
    return md(BANNER)


def add_final(cells: list, key: str) -> list:
    """Додає (або замінює) банер і підсумковий розділ у списку клітинок ноутбука."""
    body = [c for c in cells if TAG not in c.metadata.get("tags", [])]
    return [body[0], banner(), *body[1:], *final_cells(key)]


if __name__ == "__main__":
    for key, name in NOTEBOOKS.items():
        path = ROOT / "notebooks" / name
        nb = nbf.read(path, as_version=4)
        new = final_cells(key)
        run = execute(nbf.v4.new_notebook(cells=[nbf.from_dict(c) for c in new], metadata=nb.metadata))
        cells = add_final(nb.cells, key)
        cells[-len(new):] = run.cells
        nb.cells = cells
        if nb.nbformat_minor < 5:
            for c in nb.cells:
                c.pop("id", None)
        nbf.write(nb, path)
        print("Оновлено", name)

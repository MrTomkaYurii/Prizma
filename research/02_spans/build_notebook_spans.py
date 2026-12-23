"""Створює й виконує ноутбук notebooks/07_spans.ipynb — підсвітка маніпулятивних фрагментів (зі звітів reports/m1_spans/).

    python research/02_spans/build_notebook_spans.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nbformat as nbf  # noqa: E402
from notebooks_kit import PRELUDE, code, execute, md, save  # noqa: E402

cells = [md(r"""
# Підсвітка маніпулятивних фрагментів

Детектор технік каже, *що* є в пості. Модель фрагментів показує, *де саме*: кожному символу вона дає ймовірність
належати до маніпулятивного фрагмента (XLM-R-large). Набір — UNLP 2025; метрика — F1 за символами.

**Зміст:** 1. Якість проти лідерів UNLP · 2. Мовне зміщення · 3. Перенесення розмітки на переклади
"""), code(PRELUDE),
    md("## 1. Якість на закритому тесті (Private)"),
    code(r'''
m = load("m1_spans/spans_metric_v1/metrics.json")
rows = {k: v for k, v in m["leaderboard_private"].items()}
for k, n in [("spans_xlmr_v1", "наша базова"), ("spans_xlmr_aug_v1", "наша з перекладами (основна)")]:
    x = m["models"].get(k)
    rows[n] = x["private"]["char"]["micro"] if x else load(f"m1_spans/{k}/metrics.json")["test_private_char_f1_micro"]
s = pd.Series(rows).sort_values()
ax = s.plot.barh(figsize=(8, 4), color=["#ffb300" if i.startswith("наша") else "#90a4ae" for i in s.index])
ax.set_xlim(0.55, 0.66); ax.set_xlabel("char-F1, Private")
for i, v in enumerate(s): ax.text(v + 0.001, i, f"{v:.3f}", va="center")
plt.tight_layout(); plt.show()
display(Markdown("Код офіційної метрики не опубліковано, тому порівняння з лідерами орієнтовне."))
'''),
    md("## 2. Мовне зміщення фрагментів\nПриродні пари: та сама новина українською й російською в різних каналах. Різниця частки підсвічених символів ru − uk."),
    code(r'''
rows = {}
for run, n in [("spans_lang_v1", "базова"), ("spans_lang_aug_v1", "з перекладами")]:
    m = load(f"m1_spans/{run}/metrics.json")
    keys = {"natural_pairs_0.93": ("природні пари", "mean_share_ru_minus_uk"),
            "translation_telegram_uk_to_ru": ("Telegram uk → ru", "mean_delta_share"),
            "translation_telegram_ru_to_uk": ("Telegram ru → uk", "mean_delta_share")}
    rows[n] = {title: ci(m[k][f], m[k]["ci90"], 4) for k, (title, f) in keys.items()}
display(pd.DataFrame(rows))
'''),
    md("## 3. Як донавчали на перекладах\nМітки-фрагменти перенесено на переклад вирівнюванням слів."),
    code(r'''
p = load("m1_spans/projection_v1.json")
display(pd.Series({"постів": p["posts"], "постів із фрагментами": p["posts_with_gold_spans"],
                   "перенесено фрагментів": f'{p["spans_projected_share"]:.1%}', "середнє покриття слів": f'{p["mean_word_cover"]:.1%}'},
                  name="перенесення").to_frame())
a, b = (load(f"m1_spans/{r}/metrics.json")["test_private_char_f1_micro"] for r in ("spans_xlmr_v1", "spans_xlmr_aug_v1"))
display(Markdown(f"**Висновок.** Якість майже не змінюється ({a:.3f} → {b:.3f}), мовний ярлик у природних парах зменшується в кілька разів, "
                 "тому в системі працює `spans_xlmr_aug_v1`."))
''')]

if __name__ == "__main__":
    nb = nbf.v4.new_notebook(cells=cells)
    execute(nb)
    print("Створено", save(nb.cells, "07_spans.ipynb"))

"""Створює ноутбук notebooks/02_telegram_collection.ipynb (модуль 2) з поясненнями українською."""
from pathlib import Path

import nbformat as nbf

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Модуль 2. Збір постів з Telegram і перший погляд на канали

**Що робить цей модуль.** Збирає пости з публічних Telegram-каналів реєстру в базу даних і готує їх до аналізу.
Наприкінці ми застосовуємо модель з модуля 1 до свіжих постів і вперше дивимося, чи відрізняються канали
за маніпулятивністю — це «попередній перегляд» ітерації 3 (індекс якості джерела).

**Місце в системі.** Еталон якості джерел, вимога R1 (потоковий збір).

**Структура**
1. Підготовка середовища
2. Етичні правила збору
3. Реєстр каналів
4. Як зібрати дані через Telegram API (інструкція)
5. Огляд зібраних даних
6. Мовний склад каналів
7. Мережа пересилань
8. Перший погляд на маніпулятивність каналів
9. Перевірка: чи не реагує модель на мову замість маніпуляцій?
10. Висновки й наступні кроки
""")

md(r"""
## 1. Підготовка середовища
""")
code(r"""
import sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src")); warnings.filterwarnings("ignore")

from prizma.config import REPORTS_DIR, ensure_dirs
from prizma.collect import store
from prizma.collect.registry import load_registry, GROUP_UK
from prizma.data.unlp import TECHNIQUES, TECH_UK, guess_lang
from prizma import viz, viz_sources as vs
ensure_dirs(); viz.setup_style()
FIG = REPORTS_DIR / "m2_collection" / "figures"; FIG.mkdir(parents=True, exist_ok=True)
print("База постів:", store.DB_PATH, "| існує:", store.DB_PATH.exists())
""")

md(r"""
## 2. Етичні правила збору

* Збираються лише **публічні** канали, доступні будь-кому без підписки.
* Зберігаються лише пости самих каналів — **без коментарів і без даних користувачів**.
* Частота запитів помірна: між каналами — пауза, а якщо Telegram просить сповільнитися, збирач чекає.
* Дані використовуються лише для некомерційного дослідження; сама база не публікується (вона поза git).
* Висновки системи — це **ознаки маніпулятивності**, а не вердикт про канал і не оцінка його політичної позиції.
""")

md(r"""
## 3. Реєстр каналів

Реєстр (`configs/sources/channels_seed.csv`) містить три групи:
* **Білий список ІМІ** — офіційні канали медіа, які Інститут масової інформації визнав такими, що дотримуються
  професійних стандартів (≥ 95 %); у ролі еталона **високої якості**;
* **Переліки СБУ / РНБО** — канали, які державні органи публічно назвали пов'язаними з російськими
  спецслужбами або такими, що поширюють проросійську дезінформацію; у ролі еталона **низької якості**;
* **Без мітки** — популярні канали без зовнішньої оцінки; це не еталон, а **об'єкт аналізу**.

Кожен канал перевірено: він існує, публічний і активний (дата останнього поста).
""")
code(r"""
reg = load_registry()
display(reg.groupby("group").size().rename(index=GROUP_UK).rename("каналів").to_frame())
df_all = store.load_posts()
ch = (df_all.drop_duplicates("channel")[["channel", "title", "grp"]]
      .merge(pd.read_sql("SELECT handle AS channel, subscribers FROM channels", __import__("sqlite3").connect(store.DB_PATH)), on="channel"))
vs.subscribers(ch.dropna(subset=["subscribers"]), FIG / "subscribers.png"); plt.show()
""")
md(r"""
**Що видно.** Найбільшу аудиторію мають не медіа з білого списку, а анонімні канали: «Труха», «Николаевский Ванёк»,
«Insider UA» мають по 2–3 млн підписників, «Легитимный» і «Резидент» — близько 1 млн, тоді як офіційний канал
Суспільного — 262 тис. Тобто саме канали, якість яких ніхто не оцінював, формують інформаційний порядок денний
мільйонів людей — це і є практичне обґрунтування потреби в автоматичній оцінці джерел.
""")

md(r"""
## 4. Як зібрати дані через Telegram API

Зараз у базі — **пробна вибірка**: останні ≈ 50 постів кожного каналу з публічної веб-сторінки `t.me/s/...`
(без ключів). Для повноцінного аналізу потрібен збір через офіційний API: глибина 90 днів, кількість пересилань,
альбоми, фото. Порядок дій (один раз):

1. Отримайте ключі на https://my.telegram.org → *API development tools* (назва застосунку довільна).
2. Скопіюйте `.env.example` у `.env` і впишіть `TG_API_ID` і `TG_API_HASH`. **Нікому не передавайте ці значення.**
3. У терміналі (з активованим середовищем `C:\prizma\.venv`):

```
python research/03_collection/collect_telegram.py --login              # номер телефону й код з Telegram — вводите ви
python research/03_collection/collect_telegram.py --days 90 --media    # повний збір (≈ 20–60 хв)
```

Повторний запуск додає лише нові пости, тому збір можна запускати щодня.
""")

md(r"""
## 5. Огляд зібраних даних
""")
code(r"""
df = df_all[df_all["text"].str.len() >= 30].copy()
df["lang"] = df["text"].apply(guess_lang)
src = df_all["source"].value_counts().to_dict()
print(f"Постів у базі: {len(df_all)} (джерело: {src}); з текстом ≥ 30 символів: {len(df)}")
summ = df.groupby("grp").agg(каналів=("channel", "nunique"), постів=("text", "size"),
                             частка_з_фото=("has_photo", "mean"), частка_пересланих=("fwd_from", lambda s: s.notna().mean()))
display(summ.rename(index=GROUP_UK).round(3))
span = df.groupby("channel")["date"].agg(lambda s: (s.max() - s.min()).total_seconds() / 86400)
rate = (df.groupby("channel").size() / span.clip(lower=0.1)).rename("постів на добу")
display(rate.describe().round(1).to_frame().T)
""")
md(r"""
**Як читати.** Канали публікують дуже по-різному: від кількох постів на тиждень до десятків на добу, тому
останні ≈ 50 постів покривають від кількох годин до кількох тижнів. Для порівняння каналів у ітерації 3
потрібно вирівняти **часове вікно** (саме це забезпечує збір через API за однаковий період).
""")

md(r"""
## 6. Мовний склад каналів
""")
code(r"""
vs.language_share(df.assign(title=df["title"]), FIG / "language_share.png"); plt.show()
""")
md(r"""
**Що видно.** Майже всі медіа з білого списку пишуть українською (виняток — російськомовна редакція Радіо Свобода),
а канали з переліків СБУ / РНБО — майже повністю російською. Мова й група джерела **структурно пов'язані**,
і російськомовних редакцій у медіа з білого списку після 2022 року фактично немає. Це важливо для чесного
оцінювання (розділ 9).
""")

md(r"""
## 7. Мережа пересилань

Пересилання показують, які канали поширюють контент інших. Стрілка «A → B» означає, що канал B переслав пост з A.
У пробній вибірці пересилань небагато; повна картина з'явиться після збору через API.
""")
code(r"""
titles = df.drop_duplicates("channel").set_index("channel")["title"].to_dict()
vs.forward_graph(df, titles, FIG / "forward_graph.png"); plt.show()
print("Частка пересланих постів:", round(df["fwd_from"].notna().mean() * 100, 1), "%")
""")

md(r"""
## 8. Перший погляд на маніпулятивність каналів

Застосуємо до свіжих постів модель модуля 1 (поки базову TF-IDF + LR; після навчання — XLM-R).
Для кожного поста беремо $k_1$ — найбільшу калібровану ймовірність серед 10 технік (сигнал $k_1$ індексу SQI,
поки без ваг шкідливості), а також позначаємо, чи знайдено хоч одну техніку з урахуванням порогів.

> **Застереження.** Модель навчено на постах UNLP 2025 (2022–2024 рр.), а тут — пости 2026 р.: теми й лексика змінилися.
> Тому це попередній, описовий аналіз, а не остаточна оцінка каналів.
""")
code(r"""
from prizma.text.predictor import load_or_build
pred = load_or_build()
P = pred.predict_proba(df["text"].tolist()); Yh = pred.predict(df["text"].tolist())
df["k1"] = P.max(1); df["any"] = Yh.sum(1) > 0
for j, t in enumerate(TECHNIQUES): df[t] = Yh[:, j]
vs.score_by_group(df, "k1", FIG / "k1_by_group.png"); plt.show()
c = df.groupby(["channel", "title", "grp"]).agg(k1=("k1", "mean"), any=("any", "mean"),
                                                ru=("lang", lambda s: (s == "ru").mean())).reset_index()
vs.channel_ranking(c, FIG / "channel_ranking.png"); plt.show()
""")
code(r"""
from sklearn.metrics import roc_auc_score
cc = c[c.grp.isin(["imi_white", "official_list"])]
auc_ch = roc_auc_score((cc.grp == "official_list").astype(int), cc["k1"])
display(Markdown(f"**AUC на рівні каналів** (наскільки середнє $k_1$ відокремлює канали з переліків від каналів білого списку): "
                 f"**{auc_ch:.3f}** (n = {len(cc)} каналів; 1,0 — ідеальне розділення, 0,5 — випадкове)."))
prof = df.groupby("title")[TECHNIQUES].mean()
vs.technique_profile(prof, df.drop_duplicates("title").set_index("title")["grp"], FIG / "technique_profile.png"); plt.show()
""")
md(r"""
**Що видно.** Канали з переліків СБУ / РНБО мають помітно вищий середній $k_1$, і на рівні каналів розділення
майже ідеальне. У профілі технік у них домінують емоційна лексика, вибіркові факти та «страх, невизначеність,
сумнів». Але перш ніж радіти, потрібна перевірка: чи не «підглядає» модель за мовою?
""")

md(r"""
## 9. Перевірка: чи не реагує модель на мову замість маніпуляцій?

Канали з переліків пишуть російською, а в навчальних даних UNLP російськомовні пости частіше маніпулятивні.
Модель могла засвоїти правило «російська мова → маніпуляція». Перевіримо двома способами:
1. **На навчальних даних:** який $k_1$ модель дає **неманіпулятивним** постам різними мовами (в ідеалі — однаковий).
2. **На нових постах:** порівняємо групи **в межах однієї мови**.
""")
code(r"""
from prizma.data import unlp
from prizma.text import postprocess as pp
d = unlp.load(); z = np.load(REPORTS_DIR / "m1_text" / "baseline_tfidf" / "logits.npz")
tr = d.train.assign(k1=pp.apply_platt(z["oof"], pred.calib).max(1))
bias = tr.groupby(["lang", "manipulative"])["k1"].mean().unstack()
bias.columns = ["без маніпуляцій", "маніпулятивні"]; display(bias.round(3))
delta = bias.loc["ru", "без маніпуляцій"] - bias.loc["uk", "без маніпуляцій"]
display(Markdown(f"**Мовний зсув** (різниця $k_1$ неманіпулятивних постів, рос. − укр.): **{delta:+.3f}**"))
tab = df.groupby(["lang", "grp"])["k1"].mean().unstack().reindex(["uk", "ru"])
vs.language_confound(tab, FIG / "language_confound.png"); plt.show()
ru = df[df.lang == "ru"]; ru = ru[ru.grp.isin(["imi_white", "official_list"])]
auc_ru = roc_auc_score((ru.grp == "official_list").astype(int), ru["k1"])
allp = df[df.grp.isin(["imi_white", "official_list"])]
auc_all = roc_auc_score((allp.grp == "official_list").astype(int), allp["k1"])
display(Markdown(f"**AUC на рівні постів:** усі мови — {auc_all:.3f}; **лише російськомовні пости — {auc_ru:.3f}** "
                 f"(білий список: {sum(ru.grp=='imi_white')} постів, переліки: {sum(ru.grp=='official_list')})."))
""")
md(r"""
**Висновок перевірки.** Модель справді має **мовний зсув**: навіть неманіпулятивні російськомовні пости отримують
вищий $k_1$, ніж українськомовні. Калібрування окремо за мовами цього не усуває — ймовірності в кожній мові
вже калібровані, просто в навчальних даних російськомовні тексти частіше маніпулятивні. Водночас **в межах
російської мови** канали з переліків усе одно отримують вищі оцінки, тобто сигнал маніпулятивності не зводиться
лише до мови, хоча частина розділення в загальному AUC пояснюється саме мовою.

**Наслідки для методу (ітерація 3):**
1. порівняння та валідацію індексу проводити **з контролем мови** (окремо за мовами або з поправкою на частку мов);
2. «мовний зсув» стає окремою метрикою якості моделі — перевіримо, чи зменшить його XLM-R (експеримент E3);
3. у звітах системи показувати мовний склад каналу поруч з індексом.
""")

md(r"""
## 10. Висновки й наступні кроки
""")
code(r"""
out = REPORTS_DIR / "m2_collection"; out.mkdir(parents=True, exist_ok=True)
c.round(4).to_csv(out / "channels_k1_sample.csv", index=False, encoding="utf-8-sig")
g = df.groupby("grp")["k1"].mean()
display(Markdown(f'''
1. Реєстр: {reg.shape[0]} перевірених каналів (білий список ІМІ — {sum(reg.group=="imi_white")}, переліки СБУ / РНБО —
   {sum(reg.group=="official_list")}, без мітки — {sum(reg.group=="unlabeled")}); пробна вибірка — {len(df)} постів.
2. Середній $k_1$: білий список {g.get("imi_white", float("nan")):.2f}, без мітки {g.get("unlabeled", float("nan")):.2f},
   переліки {g.get("official_list", float("nan")):.2f}; AUC на рівні каналів — {auc_ch:.3f}.
3. Виявлено мовний зсув моделі ({delta:+.3f}); у межах російськомовних постів AUC = {auc_ru:.3f} — сигнал зберігається,
   але порівняння джерел потребує контролю мови.
4. **Наступний крок:** збір через Telegram API за 90 днів → ітерація 3: індекс SQI з контролем мови.
'''))
""")

# підсумковий розділ (research/notebooks_final.py)
import sys
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "research"))
from notebooks_final import add_final  # noqa: E402
cells = add_final(cells, "02")

nb = nbf.v4.new_notebook(); nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"name": "prizma", "display_name": "Python (prizma)", "language": "python"},
                  "language_info": {"name": "python"}}
out = ROOT / "notebooks" / "02_telegram_collection.ipynb"; nbf.write(nb, out); print("Створено", out)

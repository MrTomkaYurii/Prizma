"""Створює ноутбук notebooks/01_text_techniques.ipynb (модуль 1) з поясненнями українською.

Запуск: python research/01_techniques/build_notebook_m1.py
Ноутбук можна потім виконати в Jupyter або командою:
    jupyter nbconvert --to notebook --execute --inplace notebooks/01_text_techniques.ipynb
"""
from pathlib import Path

import nbformat as nbf

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

# =====================================================================================
md(r"""
# Модуль 1. Виявлення технік маніпуляції в тексті

**Що робить цей модуль.** Отримує на вхід текст поста з Telegram-каналу і для кожної з 10 технік маніпуляції
(емоційна лексика, страх, «а у вас...» тощо) повертає ймовірність того, що техніка в пості є.
Ці ймовірності стають сигналом $k_1$ в інтегральному індексі якості джерела.

**Місце в системі.** Сигнал $k_1$ індексу SQI;
експерименти E1–E3 плану досліджень.

**Структура ноутбука**
1. Підготовка середовища
2. Дані UNLP 2025
3. Розвідувальний аналіз даних
4. Схема експерименту
5. Базова модель: TF-IDF + логістична регресія
6. Підбір порогів рішення
7. Калібрування ймовірностей
8. Результати на офіційній тестовій вибірці
9. Основна модель: XLM-RoBERTa (навчання на GPU)
10. Аналіз помилок
11. Збереження результатів і висновки

> **Як працювати.** Клітинки виконуються по черзі комбінацією **Shift + Enter**. Ядро (kernel) — `prizma`.
> Усі графіки автоматично зберігаються в папку `reports/m1_text/figures/`.
""")

# ===================================================================================== 1
md(r"""
## 1. Підготовка середовища

Підключаємо бібліотеки та код проєкту з папки `src/prizma`. Важкі файли (дані, ваги моделей) лежать
у папці `C:\prizma` поза OneDrive — шлях задається у файлі `.env` (змінна `PRIZMA_HOME`).
Також перевіряємо, чи є відеокарта: без неї працюватиме все, крім навчання XLM-RoBERTa (розділ 9).
""")
code(r"""
import sys, json, warnings
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")

from prizma.config import PRIZMA_HOME, REPORTS_DIR, ensure_dirs, set_seed
from prizma.data import unlp
from prizma.text import baseline, evaluate as E, metrics as M, postprocess as pp
from prizma import viz

ensure_dirs(); set_seed(2026); viz.setup_style()
FIG = REPORTS_DIR / "m1_text" / "figures"; FIG.mkdir(parents=True, exist_ok=True)
pd.set_option("display.max_colwidth", 120)

try:
    import torch
    gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "немає (навчання XLM-R недоступне)"
    print("PyTorch:", torch.__version__, "| GPU:", gpu)
except ImportError:
    print("PyTorch не встановлено — розділ 9 буде пропущено")
print("Дані та моделі:", PRIZMA_HOME)
""")

# ===================================================================================== 2
md(r"""
## 2. Дані UNLP 2025

Набір створено для змагання UNLP 2025 Shared Task. Це пости з українських новинних і політичних
Telegram-каналів (українською та російською мовами), які **медіаексперти Texty.org.ua** розмітили за 10
техніками маніпуляції. Ліцензія CC BY-NC-SA 4.0 — лише некомерційне використання з посиланням на джерело.

* **Навчальна вибірка** (`train`) — 3 822 пости з мітками.
* **Тестова вибірка** (`test`) — 5 735 постів. Після змагання організатори опублікували правильні відповіді,
  тож ми оцінюємо модель на тих самих даних і тією самою метрикою, що й учасників. Тест поділено на
  **Public** (1 911) і **Private** (3 824); остаточний рейтинг змагання — за Private.

Поля: `content` — текст, `lang` — мова, `manipulative` — чи є маніпуляція, `techniques` — список технік.
""")
code(r"""
d = unlp.load()
print(f"Навчальна вибірка: {len(d.train)} постів; тестова: {len(d.test)} постів "
      f"(Public {sum(d.test.usage=='Public')}, Private {sum(d.test.usage=='Private')})")
ex = d.train.sample(3, random_state=7)[["lang", "techniques", "content"]].copy()
ex["techniques"] = ex["techniques"].apply(lambda t: ", ".join(unlp.TECH_UK[x] for x in t) or "—")
ex["content"] = ex["content"].str.slice(0, 260) + "…"
display(ex.rename(columns={"lang": "мова", "techniques": "техніки", "content": "текст (початок)"}))
""")

# ===================================================================================== 3
md(r"""
## 3. Розвідувальний аналіз даних

Перш ніж навчати моделі, з'ясуємо, як влаштовані дані: які техніки поширені, чи відрізняються мови,
скільки технік буває в одному пості, які техніки трапляються разом.
""")
code(r"""
print("Частка маніпулятивних постів за мовою:")
display((d.train.groupby("lang")["manipulative"].mean() * 100).round(1).rename("% маніпулятивних").to_frame())
viz.techniques_by_lang(d.train, d.y_train, FIG / "eda_techniques_by_lang.png"); plt.show()
""")
md(r"""
**Що видно.** Російськомовні пости в наборі частіше маніпулятивні (≈ 75 % проти ≈ 62 % для українськомовних),
і профіль технік різний:
* у російськомовних значно частіше **вибіркові факти** (≈ 23 % проти 6 %), **страх, невизначеність, сумнів**
  (≈ 16 % проти 5 %) та **апеляція до страху** — техніки деморалізації й підриву довіри;
* в українськомовних частіше **блискучі узагальнення** (≈ 18 % проти 6 %) та **ейфорія** — техніки
  мобілізаційної, «підбадьорливої» риторики.

Це важливо і для моделі (мова пов'язана з технікою — модель може «зачепитися» за мову замість змісту;
тому якість перевіряємо окремо за мовами), і для політичного аналізу: техніки маніпуляції в різних
сегментах виконують різні функції.
""")
code(r"""
viz.n_techniques_hist(d.y_train, FIG / "eda_n_techniques.png"); plt.show()
""")
md(r"""
**Що видно.** Близько третини постів (32 %) не містять жодної техніки, більшість маніпулятивних мають одну–дві,
але трапляються пости з 5–7 техніками. Отже, задача **багатоміткова**: модель має окремо вирішувати для
кожної техніки, є вона чи ні, а не обирати одну.
""")
code(r"""
viz.cooccurrence(d.y_train, FIG / "eda_cooccurrence.png"); plt.show()
""")
md(r"""
**Як читати.** Клітинка (рядок A, стовпець B) — частка постів з технікою A, у яких є й техніка B.
**Емоційна лексика** — «супутник» майже всіх технік: її містять ≈ 80 % постів з «а у вас...», солом'яним
опудалом чи FUD. Тобто мітки корельовані, і найчастіша техніка «підсвічує» решту. Для системи це означає,
що сама лише емоційна лексика — слабкий сигнал політичної маніпуляції (саме тому в індексі SQI введено
ваги шкідливості технік).
""")
code(r"""
viz.length_hist(d.train, FIG / "eda_length.png"); plt.show()
L = d.train["content"].str.len()
print(f"Медіана довжини: маніпулятивні {L[d.train.manipulative].median():.0f}, без маніпуляцій "
      f"{L[~d.train.manipulative].median():.0f} символів; постів довших за 2000 символів: {100*(L>2000).mean():.1f} %")
""")
md(r"""
**Що видно.** Довжина постів однакова для маніпулятивних і неманіпулятивних (медіана ≈ 415 символів),
тож довжина не є ознакою маніпуляції. Лише кілька відсотків постів довші за ≈ 2000 символів
(≈ 512 токенів XLM-R), тому обрізання тексту до 512 токенів майже не втрачає інформації.
""")

# ===================================================================================== 4
md(r"""
## 4. Схема експерименту

* **Крос-валідація на навчальній вибірці (5 фолдів).** Навчальні пости ділимо на 5 частин зі збереженням
  часток усіх технік (багатоміткова стратифікація). Модель 5 разів навчається на 4 частинах і прогнозує
  п'яту. Так кожен пост отримує **OOF-прогноз** (out-of-fold) — прогноз моделі, яка його не бачила.
  На OOF-прогнозах підбираємо пороги та калібрування, **не торкаючись тесту**.
* **Офіційний тест.** Готові налаштування застосовуємо до тестової вибірки та рахуємо **macro-F1** —
  офіційну метрику змагання (F1 окремо для кожної техніки, потім середнє; рідкісні техніки важать
  так само, як часті). Порівнюємо з таблицею лідерів UNLP 2025 (Private).
* **Мова тестових постів** у наборі не вказана, тому визначаємо її евристикою за літерами
  (і, ї, є, ґ — українська; ы, э, ъ, ё — російська). Перевіримо її точність на навчальній вибірці:
""")
code(r"""
acc = (d.train["content"].apply(unlp.guess_lang) == d.train["lang"]).mean()
print(f"Точність визначення мови евристикою: {100*acc:.1f} %")
print("Розподіл мов у тесті:", d.test["lang"].value_counts().to_dict())
""")
md(r"""
> **Обмеження набору.** У UNLP 2025 немає назв каналів і дат публікації, тому перевірити модель «на нових
> каналах» (експеримент E9) на цих даних неможливо — її буде виконано на власних зібраних постах (ітерація 2–3).
""")

# ===================================================================================== 5
md(r"""
## 5. Базова модель: TF-IDF + логістична регресія

**Простими словами.** Текст розбивається на короткі фрагменти — послідовності з 2–5 символів і окремі слова
та пари слів. Для кожного фрагмента рахується вага **TF-IDF**: вона висока, якщо фрагмент часто трапляється
в цьому пості, але рідко в інших. Потім для кожної техніки навчається **логістична регресія** — лінійна
модель, яка зважує фрагменти й видає ймовірність техніки.

**Навіщо вона, якщо буде нейромережа.** У науковій роботі складний метод має порівнюватися з простим,
інакше незрозуміло, чи виправдана складність (експеримент E1). До того ж ця модель навчається за ≈ 1–2 хв
без відеокарти. Результат кешується: повторне виконання клітинки лише зчитує файл.
""")
code(r"""
BASE_DIR = REPORTS_DIR / "m1_text" / "baseline_tfidf"; BASE_DIR.mkdir(parents=True, exist_ok=True)
cache = BASE_DIR / "logits.npz"
if cache.exists():
    z = np.load(cache); base_oof, base_test, folds = z["oof"], z["test"], z["folds"]
    print("Завантажено збережені прогнози базової моделі")
else:
    r = baseline.run(d.train["content"], d.y_train, d.test["content"])
    base_oof, base_test, folds = r.oof_logits, r.test_logits, r.folds
    np.savez_compressed(cache, oof=base_oof, test=base_test, folds=folds)
    print("Базову модель навчено, прогнози збережено")
res_base = E.evaluate("TF-IDF + LR", base_oof, base_test, d.y_train, d.y_test, d.test["usage"], d.test["lang"])
display(pd.Series(res_base.summary).round(4).to_frame("TF-IDF + LR"))
""")

# ===================================================================================== 6
md(r"""
## 6. Підбір порогів рішення

Модель видає ймовірність, а для рішення «техніка є / немає» потрібен поріг. Стандартний поріг 0,5 погано
працює для рідкісних технік: модель рідко «наважується» перевищити 0,5, і такі техніки майже не знаходяться.
Тому для **кожної техніки окремо** підбираємо поріг, що дає найбільший F1 на OOF-прогнозах.
Помаранчева лінія — обраний поріг, сіра пунктирна — 0,5.
""")
code(r"""
curves = pp.threshold_curves(d.y_train, res_base.oof_probs)
viz.threshold_curves(curves, pp.GRID, res_base.thresholds, FIG / "thresholds_baseline.png"); plt.show()
s = res_base.summary
print(f"OOF macro-F1: з порогом 0,5 = {s['oof_macro_f1@0.5']:.3f}; з підібраними порогами = {s['oof_macro_f1_tuned']:.3f} "
      f"(+{s['oof_macro_f1_tuned']-s['oof_macro_f1@0.5']:.3f})")
""")
md(r"""
**Що видно.** Для рідкісних технік (солом'яне опудало, «а у вас...», ефект натовпу) оптимальний поріг значно
нижчий за 0,5 (≈ 0,1–0,15), а для емоційної лексики — близький до 0,5. Підбір порогів дає приріст macro-F1
приблизно на 0,08 — більше, ніж різниця між багатьма командами в таблиці лідерів. Це підтверджує висновокогляду літератури: налаштування порогів — окремий ключовий компонент системи.
""")

# ===================================================================================== 7
md(r"""
## 7. Калібрування ймовірностей

Щоб ймовірності можна було **складати й усереднювати** в індексі джерела, вони мають бути
каліброваними: серед постів, яким модель дала ймовірність 0,3, техніка має бути приблизно у 30 %.
Порівнюємо два методи, параметри яких підбираються на OOF-прогнозах окремо для кожної техніки:
* **температурне масштабування** $\sigma(z/T)$ — один параметр, лише «розтягує» або «стискає» ймовірності;
* **масштабування Платта** $\sigma(a\,z + b)$ — масштаб і **зсув**; температурне є його частковим випадком ($a = 1/T$, $b = 0$).

На діаграмі надійності ідеальна модель лежить на діагоналі; **ECE** — середнє відхилення від неї.
""")
code(r"""
mask = ~np.isnan(base_oof).any(1)
yo = d.y_train[mask]
raw = pp.sigmoid(base_oof[mask])
tmp = pp.apply_temperature(base_oof[mask], res_base.temps)
cal = res_base.oof_probs[mask]
viz.reliability([("без калібрування", M.reliability_curve(raw, yo), M.ece(raw, yo)),
                 ("температурне", M.reliability_curve(tmp, yo), M.ece(tmp, yo)),
                 ("Платта", M.reliability_curve(cal, yo), M.ece(cal, yo))], FIG / "reliability_baseline.png"); plt.show()
display(pd.DataFrame(res_base.calib, columns=["a (масштаб)", "b (зсув)"],
                     index=[unlp.TECH_UK[t] for t in unlp.TECHNIQUES]).round(2))
s = res_base.summary
print(f"ECE на тесті: без калібрування {s['test_ece_raw']:.4f}, після калібрування Платта {s['test_ece_calibrated']:.4f}")
""")
md(r"""
**Що видно.** Без калібрування крива лежить **нижче** діагоналі: модель систематично завищує ймовірності.
Причина — зважування класів під час навчання: щоб модель не ігнорувала рідкісні техніки, їхні приклади
отримують більшу вагу, і ймовірності «зсуваються» вгору. Температурне масштабування такий зсув виправити
не може (ECE зменшується лише вдвічі), а масштабування Платта з від'ємним зсувом $b \approx -0{,}9$
зменшує ECE приблизно **в 9 разів**, і це підтверджується на тестовій вибірці. Порядок прогнозів не змінюється,
тому якість класифікації (F1) залишається тією самою.

> **Наслідок для методу.** Для моделей, навчених зі зважуванням класів, як метод
> калібрування сигналів обрано масштабування Платта; температурне масштабування — його частковий випадок.
""")

# ===================================================================================== 8
md(r"""
## 8. Результати на офіційній тестовій вибірці

Тепер застосовуємо налаштовану модель до тестової вибірки, якої вона не бачила. Інтервал у дужках —
**90 % бутстреп-інтервал**: якби тестова вибірка була іншою (але такою ж за природою), значення macro-F1
з імовірністю 90 % лежало б у цих межах.
""")
code(r"""
s = res_base.summary
display(Markdown(f"**TF-IDF + LR:** macro-F1 (Private) = **{s['test_private_macro_f1']:.3f}** "
                 f"[{s['test_private_ci_lo']:.3f}; {s['test_private_ci_hi']:.3f}], Public = {s['test_public_macro_f1']:.3f}"))
display(res_base.per_class.round(3))
viz.per_class_f1({"TF-IDF + LR": res_base.per_class}, FIG / "per_class_baseline.png"); plt.show()
""")
md(r"""
**Як читати.** Найкраще знаходиться емоційна лексика (найчастіша техніка), найгірше — рідкісні техніки,
де навчальних прикладів лише 100–160. Саме вони «тягнуть» macro-F1 донизу.
""")
code(r"""
ours = {"TF-IDF + LR (наша)": res_base.summary["test_private_macro_f1"]}
viz.leaderboard(ours, FIG / "leaderboard_baseline.png"); plt.show()
viz.lang_compare({"TF-IDF + LR": res_base.summary}, FIG / "lang_baseline.png"); plt.show()
""")
md(r"""
**Що видно.** Навіть класична модель потрапляє в десятку найкращих результатів змагання. Звідси два висновки:
(1) задача складна — найкращі нейромережі виграють у класичної моделі лише ≈ 0,09 macro-F1;
(2) значна частина якості досягається правильним протоколом (стратифікація, пороги, калібрування),
а не лише архітектурою моделі.
""")

# ===================================================================================== 9
md(r"""
## 9. Основна модель: XLM-RoBERTa

**Простими словами.** XLM-RoBERTa — велика нейромережа-трансформер, яку заздалегідь навчили «розуміти» тексти
100 мов на 2,5 ТБ даних. Ми додаємо до неї 10 виходів (по одному на техніку) і **донавчаємо** на UNLP 2025.
На відміну від TF-IDF, вона враховує контекст і зміст фраз, а не лише набір фрагментів тексту.

**Як запустити навчання (на десктопі з RTX 5070).** Навчання 5 фолдів × 4 епохи XLM-R-large триває ≈ 50 хв
(≈ 2 хв на епоху; виміряно 09.10.2026).
Зручніше запускати з командного рядка (вікно можна закрити — результат збережеться):

```
python research/01_techniques/train_text_techniques.py --model xlm-roberta-large --run xlmr_large_v1
```

Після завершення просто перезапустіть цей розділ: клітинка нижче знайде результати й проведе ту саму
оцінку, що й для базової моделі, плюс статистичне порівняння двох моделей.
""")
code(r"""
RUN = "xlmr_large_v1"
xp = REPORTS_DIR / "m1_text" / RUN / "logits.npz"
res_x = None
if xp.exists():
    z = np.load(xp)
    res_x = E.evaluate("XLM-R-large", z["oof"], z["test"], d.y_train, d.y_test, d.test["usage"], d.test["lang"])
    display(pd.DataFrame({"TF-IDF + LR": res_base.summary, "XLM-R-large": res_x.summary}).round(4))
    meta = json.loads((REPORTS_DIR / "m1_text" / RUN / "run.json").read_text(encoding="utf-8"))
    viz.training_curves(meta["histories"], FIG / f"training_{RUN}.png"); plt.show()
else:
    print(f"Результатів XLM-R ще немає ({xp}).\nЗапустіть навчання на ПК з GPU (команда вище) і повторіть цей розділ.")
""")
code(r"""
if res_x is not None:
    priv = (d.test["usage"] == "Private").to_numpy()
    cmp = M.paired_bootstrap(d.y_test[priv], res_base.test_pred[priv], res_x.test_pred[priv])
    display(Markdown(f"**Парний бутстреп (Private):** різниця macro-F1 XLM-R − TF-IDF = **{cmp['diff']:+.3f}** "
                     f"[{cmp['lo']:+.3f}; {cmp['hi']:+.3f}], p ≈ {cmp['p']:.3f}"))
    viz.per_class_f1({"TF-IDF + LR": res_base.per_class, "XLM-R-large": res_x.per_class}, FIG / "per_class_compare.png"); plt.show()
    viz.leaderboard({"TF-IDF + LR (наша)": res_base.summary["test_private_macro_f1"],
                     "XLM-R-large (наша)": res_x.summary["test_private_macro_f1"]}, FIG / "leaderboard_compare.png"); plt.show()
    viz.lang_compare({"TF-IDF + LR": res_base.summary, "XLM-R-large": res_x.summary}, FIG / "lang_compare.png"); plt.show()
    items = [(r.name, r.summary["test_private_macro_f1"], r.summary["test_private_ci_lo"], r.summary["test_private_ci_hi"]) for r in (res_base, res_x)]
    viz.ci_forest(items, FIG / "ci_compare.png"); plt.show()
""")

# ===================================================================================== 9б
md(r"""
## 9б. Ансамбль: Gemma 2-2B + XLM-R + TF-IDF

**Простими словами.** Моделі помиляються по-різному: TF-IDF «бачить» лише слова, XLM-R — контекст,
Gemma 2-2B (мовна модель, донавчена з LoRA — [інструкція 10](../docs/training/10_train_gemma_lora.md)) — ще й
«знання про світ». Якщо усереднити їхні відкалібровані ймовірності, випадкові помилки однієї частково гасяться
правильними відповідями інших. Ваги (сума 1, крок 0,1) обираємо за OOF macro-F1 — **тестові мітки не
використовуються**. Суміш оцінюється тим самим протоколом (Платт → пороги → тест), що й окремі моделі.
Gemma додається автоматично, коли навчено всі 5 її фолдів.
""")
code(r"""
res_e = res_g = None
ENS_W = {}
if res_x is not None:
    zx, zt = np.load(xp), np.load(REPORTS_DIR / "m1_text" / "baseline_tfidf" / "logits.npz")
    parts = {"XLM-R": (zx["oof"], zx["test"]), "TF-IDF": (zt["oof"], zt["test"])}
    gp = REPORTS_DIR / "m1_text" / "gemma2_2b_lora_v1" / "logits.npz"
    if gp.exists() and not np.isnan(np.load(gp)["oof"]).any():   # лише коли навчено всі 5 фолдів
        zg = np.load(gp)
        res_g = E.evaluate("Gemma 2-2B + LoRA", zg["oof"], zg["test"], d.y_train, d.y_test, d.test["usage"], d.test["lang"])
        parts = {"Gemma": (zg["oof"], zg["test"]), **parts}
    oof_e, test_e, w, wt = E.blend(list(parts.values()), d.y_train)
    ENS_W = dict(zip(parts, w))
    res_e = E.evaluate("Ансамбль", oof_e, test_e, d.y_train, d.y_test, d.test["usage"], d.test["lang"])
    best_single = res_g if res_g is not None else res_x
    display(wt.rename(columns={f"w{i + 1}": n for i, n in enumerate(parts)})
              .sort_values("oof_macro_f1_tuned", ascending=False).head(8).round(4))
    display(Markdown("**Обрані ваги:** " + ", ".join(f"{n} — {v:.1f}" for n, v in ENS_W.items())))
    display(pd.DataFrame({r.name: r.summary for r in (res_base, res_x, res_g, res_e) if r is not None}).round(4))
    for other in [r for r in (res_x, res_g) if r is not None]:
        cmp = M.paired_bootstrap(d.y_test[priv], other.test_pred[priv], res_e.test_pred[priv])
        display(Markdown(f"**Парний бутстреп (Private):** ансамбль − {other.name} = **{cmp['diff']:+.3f}** "
                         f"[{cmp['lo']:+.3f}; {cmp['hi']:+.3f}], p ≈ {cmp['p']:.3f}"))
    ours = {f"{r.name} (наша)": r.summary["test_private_macro_f1"] for r in (res_base, res_x, res_g, res_e) if r is not None}
    viz.leaderboard(ours, FIG / "leaderboard_ensemble.png"); plt.show()
""")
md(r"""
**Як читати.** Таблиця вгорі — найкращі набори ваг за OOF macro-F1 (вага 1 в одному стовпці = окрема модель);
якщо найкращий набір змішаний — суміш краща за кожну модель. Вага, близька до 0, означає, що модель майже нічого
не додає до решти. Парний бутстреп показує, чи приріст ансамблю над окремими моделями статистично стійкий
(інтервал не містить нуля).
""")

# ===================================================================================== 10
md(r"""
## 10. Аналіз помилок

Цифри не показують, **чому** модель помиляється. Переглянемо приклади для однієї з політично важливих технік:
пости, де техніка є, але модель її пропустила (хибно негативні), і пости, де моделі «здалося» (хибно позитивні).
Змініть `TECH`, щоб подивитися іншу техніку.
""")
code(r"""
TECH = "fud"   # варіанти: straw_man, appeal_to_fear, fud, bandwagon, whataboutism, loaded_language, ...
best = res_e if res_e is not None else (res_x if res_x is not None else res_base)
j = unlp.TECHNIQUES.index(TECH)
df = d.test.assign(p=best.test_probs[:, j], y=d.y_test[:, j], pred=best.test_pred[:, j])
fn = df[(df.y == 1) & (df.pred == 0)].sort_values("p").head(4)
fp = df[(df.y == 0) & (df.pred == 1)].sort_values("p", ascending=False).head(4)
print(f"Модель: {best.name}; техніка: {unlp.TECH_UK[TECH]}; поріг {best.thresholds[j]:.2f}")
for title, part in (("ПРОПУЩЕНО (хибно негативні)", fn), ("ЗАЙВЕ (хибно позитивні)", fp)):
    display(Markdown(f"**{title}**"))
    display(part[["lang", "p", "content"]].assign(content=part["content"].str.slice(0, 300) + "…").round(3))
""")

# ===================================================================================== 11
md(r"""
## 11. Збереження результатів і висновки

Зберігаємо параметри калібрування та пороги — їх використовуватиме система під час обробки нових постів
(модуль M2 → сигнал $k_1$), а також зведену таблицю метрик.
""")
code(r"""
out = REPORTS_DIR / "m1_text"
rows = {}
for r in [res_base] + [x for x in (res_x, res_g, res_e) if x is not None]:
    rows[r.name] = r.summary
    extra = {"ensemble": {"weights": ENS_W, "mix": "sum(w_i * Platt-prob_i), then Platt again"}} if r is res_e else {}
    (out / f"postprocess_{r.name.replace(' ', '_').replace('+', 'plus')}.json").write_text(json.dumps(
        {"techniques": unlp.TECHNIQUES, "calibration": "platt: p = sigmoid(a*z + b)", "platt_a": r.calib[:, 0].round(4).tolist(), "platt_b": r.calib[:, 1].round(4).tolist(),
         "thresholds": r.thresholds.round(3).tolist(), **extra}, ensure_ascii=False, indent=2), encoding="utf-8")
summary = pd.DataFrame(rows).round(4); summary.to_csv(out / "summary.csv", encoding="utf-8-sig")
display(summary)
best = res_e if res_e is not None else (res_x if res_x is not None else res_base)
s = best.summary
display(Markdown(f'''
### Висновки (оновлюються автоматично)
1. Найкраща наявна модель — **{best.name}**: macro-F1 на закритій тестовій вибірці **{s['test_private_macro_f1']:.3f}**
   (90 % інтервал {s['test_private_ci_lo']:.3f}–{s['test_private_ci_hi']:.3f}); найкращий результат змагання — 0,494.
2. Підбір порогів для кожної техніки підвищує OOF macro-F1 з {s['oof_macro_f1@0.5']:.3f} до {s['oof_macro_f1_tuned']:.3f};
   калібрування Платта знижує ECE з {s['ece_raw']:.3f} до {s['ece_calibrated']:.3f} (температурне — лише до {s['ece_temperature']:.3f}).
3. Якість за мовами: українська {s['test_uk_macro_f1']:.3f}, російська {s['test_ru_macro_f1']:.3f}.
4. Рідкісні техніки («а у вас...», солом'яне опудало, ефект натовпу) розпізнаються найгірше — головний резерв покращення.
'''))
""")

# підсумковий розділ (research/notebooks_final.py)
import sys
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "research"))
from notebooks_final import add_final  # noqa: E402
cells = add_final(cells, "01")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"name": "prizma", "display_name": "Python (prizma)", "language": "python"},
                  "language_info": {"name": "python"}}
out = ROOT / "notebooks" / "01_text_techniques.ipynb"
nbf.write(nb, out)
print("Створено", out)

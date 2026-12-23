"""Створює ноутбук notebooks/03_source_index.ipynb (ітерація 3: індекс якості джерела SQI)."""
from pathlib import Path

import nbformat as nbf

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Ітерація 3. Інтегральний індекс якості джерела (SQI)

**Що робимо.** Вперше перевіряємо головну ідею методу: за постами каналу система обчислює **індекс якості
джерела SQI** (0 — найгірше, 100 — найкраще) з довірчим інтервалом. Метод — формальна модель
(`src/prizma/index/sqi.py`). Поки використовується лише текстовий сигнал $k_1$ (техніки маніпуляції з модуля 1);
сигнали зображень, підтвердження подій і спростувань додаватимуться в наступних ітераціях.

**Що перевіряємо.**
1. Чи розрізняє індекс канали з білого списку ІМІ та з офіційних переліків СБУ / РНБО — **з контролем мови**.
2. Чи справді байєсівське згладжування допомагає оцінювати канали з малою кількістю постів (на реальних даних).
3. Наскільки результат стійкий до параметрів методу.

> **Дані.** Зараз — пробна вибірка (≈ 50 останніх постів на канал). Після повного збору через Telegram API
> ноутбук перевиконується без змін, і цифри стануть остаточними.

**Структура:** 1. Підготовка · 2. Сигнал $k_1$ для постів · 3. Параметри методу · 4. Індекс SQI каналів ·
5. Довірчі інтервали · 6. Згладжування на реальних даних · 7. Валідація з контролем мови · 8. Чутливість до параметрів ·
9. Чому канал отримав свою оцінку · 10. Висновки
""")

md("## 1. Підготовка")
code(r"""
import sys, json, warnings
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src")); warnings.filterwarnings("ignore")
from prizma.config import REPORTS_DIR, ensure_dirs
from prizma.collect.store import load_posts
from prizma.collect.registry import load_registry, GROUP_UK
from prizma.data.unlp import TECHNIQUES, TECH_UK, guess_lang
from prizma.text.predictor import load_or_build
from prizma.index import sqi, validate as V
from prizma import viz, viz_index as vi
ensure_dirs(); viz.setup_style()
OUT = REPORTS_DIR / "m3_index"; FIG = OUT / "figures"; FIG.mkdir(parents=True, exist_ok=True)
""")

md(r"""
## 2. Сигнал $k_1$ для кожного поста

Модель модуля 1 дає для поста калібровані ймовірності 10 технік $\tilde p_j(p)$. Сигнал
$k_1(p) = \max_j v_j \cdot \tilde p_j(p)$ — найбільша з них з урахуванням ваг шкідливості $v_j$.
Ваги шкідливості ще не визначено (процедура — у кодовій книзі), тому поки $v_j = 1$ для всіх технік.
""")
code(r"""
reg = load_registry().set_index("handle")
posts = load_posts(); posts = posts[posts["text"].str.len() >= 30].copy()
pred = load_or_build()
P = pred.predict_proba(posts["text"].tolist())
posts["k1"] = sqi.signal_k1(P)
for j, t in enumerate(TECHNIQUES): posts[f"p_{t}"] = P[:, j]
posts["lang"] = posts["text"].apply(guess_lang)
posts["title"] = posts["channel"].map(reg["title"]); posts["grp"] = posts["channel"].map(reg["group"])
posts["ref_label"] = posts["channel"].map(reg["ref_label"]).replace("", np.nan)
print(f"Постів: {len(posts)}, каналів: {posts.channel.nunique()}, джерело даних: {posts.source.value_counts().to_dict()}")
""")

md(r"""
## 3. Параметри методу

| Параметр | Значення | Зміст |
|---|---|---|
| $\tau$ | 30 діб | період напіврозпаду: пост місячної давності важить удвічі менше за свіжий |
| $n_{\min}$ | 20 | мінімальна «ефективна кількість свіжих постів» $W$, щоб канал брав участь у рейтингу |
| $\alpha, \beta$ | метод моментів | апріорний розподіл ризику, оцінений за всіма каналами (емпіричний Баєс) |
| $n_0 = \alpha + \beta$ | $\sigma^2_w / \tau^2$ | сила згладжування: дисперсія сигналу **всередині** каналів, поділена на дисперсію **між** каналами |

$W = \sum_i \omega_i$ — сума ваг постів. Оскільки кожна вага не більша за 1, $W$ можна читати як «скільки свіжих
постів реально є в каналі». Апріорні $\alpha + \beta = n_0$ — «скільки псевдопостів» додає згладжування.
""")
code(r"""
params = sqi.SQIParams()
sq, prior = sqi.source_scores(posts, "k1", params)
sq["title"] = sq.channel.map(reg["title"]); sq["grp"] = sq.channel.map(reg["group"])
sq["ref_label"] = sq.channel.map(reg["ref_label"]).replace("", np.nan)
_, prior_bern = sqi.source_scores(posts, "k1", params, prior_method="bernoulli", bootstrap=False)
display(Markdown(f"Апріорне середнє ризику $m$ = **{prior['m']:.3f}**; сила згладжування $n_0$ = **{prior['n0']:.2f}** "
                 f"(для порівняння: бінарна формула дала б $n_0$ = {prior_bern['n0']:.1f})"))
""")

md(r"""
## 4. Індекс SQI каналів
""")
code(r"""
cols = ["title", "grp", "posts", "W", "naive_r", "r_hat", "SQI", "SQI_ci_lo", "SQI_ci_hi", "enough_data"]
display(sq[cols].assign(grp=sq.grp.map(GROUP_UK)).round(2).rename(columns={
    "title": "канал", "grp": "група", "posts": "постів", "W": "W (свіжих)", "naive_r": "наївний ризик",
    "r_hat": "згладжений ризик", "SQI_ci_lo": "SQI ниж.", "SQI_ci_hi": "SQI верх.", "enough_data": "достатньо даних"}))
vi.sqi_forest(sq, FIG / "sqi_forest.png"); plt.show()
""")
md(r"""
**Як читати.** Точка — значення індексу, лінія — 90 % інтервал. Синім позначено білий список ІМІ, помаранчевим —
офіційні переліки, сірим — канали без мітки. Порожня точка — у каналу замало свіжих постів, тому він
не бере участі в рейтингових порівняннях (оцінка близька до середньої, інтервал широкий).
""")

md(r"""
## 5. Довірчі інтервали

Порівнюємо три способи побудови 90 % інтервалу:
* **бета-інтервал для бінарного сигналу** — у початковій формі;
* **узгоджений бета-інтервал** — бета-розподіл із середнім $\hat r$ і дисперсією $\sigma^2_w / (n_0 + W)$, де $\sigma^2_w$ —
  реальний розкид сигналу всередині каналів;
* **бутстреп** — повторні вибірки постів каналу (еталон для активних каналів).
""")
code(r"""
vi.ci_methods(sq, FIG / "ci_methods.png"); plt.show()
ok = sq[sq.enough_data]
ratio_bern = ((ok.SQI_hi_beta - ok.SQI_lo_beta) / (ok.SQI_hi - ok.SQI_lo)).median()
ratio = ((ok.SQI_ci_hi - ok.SQI_ci_lo) / (ok.SQI_hi - ok.SQI_lo)).median()
display(Markdown(f"Медіанне відношення ширини до бутстрепу: бінарний бета — **{ratio_bern:.1f}×**, узгоджений бета — **{ratio:.2f}×**"))
""")
md(r"""
**Що видно і що це означає для методу.**
* Бета-інтервал «для бінарного сигналу» у кілька разів ширший за бутстреп: він виходить з дисперсії $r(1-r)$,
  а $k_1$ — неперервна величина з меншим розкидом.
* Узгоджений бета-інтервал для активних каналів практично збігається з бутстрепом, а для каналу з малою кількістю
  свіжих постів (Frontliner, $W \approx 0{,}06$) **сам розширюється** до розкиду рівнів ризику між каналами —
  тобто чесно показує, що про канал майже нічого не відомо. Бутстреп у такій ситуації дає хибно вузький
  інтервал навколо апріорного середнього.
* Тому основним обрано **узгоджений бета-інтервал**: він швидкий (не потребує повторних вибірок), коректний і для
  активних, і для малоактивних каналів. Це уточнення методу, отримане експериментально.
""")

md(r"""
## 6. Чи допомагає згладжування? Перевірка на реальних каналах

Раніше згладжування перевірено на синтетичних даних. Тепер — на реальних: для кожного каналу
з ≥ 40 постами випадково беремо лише $n$ постів, оцінюємо ризик і порівнюємо з оцінкою за всіма постами каналу
(300 повторень для кожного $n$). Порівнюємо наївне середнє і згладжування з двома значеннями $n_0$:
за бінарною формулою і за загальною $n_0 = \sigma^2_w / \tau^2$.
""")
code(r"""
rng = np.random.default_rng(2026)
m = prior["m"]
variants = {f"згладжування, бінарна формула (n₀ = {prior_bern['n0']:.1f})": prior_bern["n0"],
            f"згладжування, n₀ = σ²(всередині) / τ²(між) = {prior['n0']:.2f}": prior["n0"]}
big = [d["k1"].to_numpy() for _, d in posts.groupby("channel") if len(d) >= 40]
rows = []
for n in [3, 5, 10, 20]:
    errs = {"naive": []} | {k: [] for k in variants}
    for x in big:
        truth = x.mean()
        for _ in range(300):
            s_ = rng.choice(x, n, replace=False)
            errs["naive"].append(s_.mean() - truth)
            for k, n0 in variants.items():
                errs[k].append((m * n0 + s_.sum()) / (n0 + n) - truth)
    rows.append({"n": n, "rmse_naive": np.sqrt(np.mean(np.square(errs["naive"])))} |
                {f"rmse_{k}": np.sqrt(np.mean(np.square(errs[k]))) for k in variants})
shr = pd.DataFrame(rows); display(shr.round(4))
vi.shrinkage_real(shr, FIG / "shrinkage_real.png"); plt.show()
k_var, k_bern = [c for c in shr.columns if "σ²(всередині)" in c][0], [c for c in shr.columns if "бінарна" in c][0]
g3 = shr.set_index("n").loc[3]
gain_var = 100 * (1 - g3[k_var] / g3["rmse_naive"]); gain_bern = 100 * (1 - g3[k_bern] / g3["rmse_naive"])
display(Markdown(f"За 3 постів: згладжування з $n_0 = \\sigma^2_w / \\tau^2$ змінює похибку на **{-gain_var:+.0f} %**, "
                 f"з бінарною формулою — на **{-gain_bern:+.0f} %** (від'ємне значення — покращення)."))
""")
md(r"""
**Що видно.** Бінарна формула дає надто сильне згладжування ($n_0 \approx 7$): для неперервного сигналу
вона не враховує, що розкид усередині каналу малий, а канали сильно відрізняються між собою. У результаті оцінки
надмірно «тягнуться» до середнього, і похибка **зростає**. Загальна формула $n_0 = \sigma^2_w / \tau^2$ дає
слабке згладжування ($n_0 < 1$), яке **зменшує** похибку для малих вибірок і не шкодить для великих.

> **Наслідок для методу.** Апріорні параметри для неперервних сигналів оцінюються за формулою
> $n_0 = \sigma^2_w / \tau^2$; формула для бінарних сигналів є її частковим випадком. Розбіжність між синтетичним
> експериментом і реальними даними пояснюється тим, що в синтетиці дисперсія сигналу всередині каналу
> була великою, а різниця між каналами — не моделювалася.
""")

md(r"""
## 7. Валідація з контролем мови

Три перевірки:
1. **AUC** — наскільки індекс відділяє канали з переліків від каналів білого списку.
2. **Ефект групи за однакової мови** — лінійна модель на рівні постів:
   $k_1 = b_0 + b_1 \cdot [\text{переліки}] + b_2 \cdot [\text{без мітки}] + b_3 \cdot [\text{рос. мова}]$.
   Коефіцієнт $b_1$ — наскільки маніпулятивніші пости каналів з переліків **порівняно з білим списком тією самою мовою**.
   Інтервал — бутстреп за каналами (пости одного каналу не є незалежними).
3. **Індекс з поправкою на мовний зсув моделі** (з модуля 2: +0,13 для російськомовних постів) — чи збережеться розділення.
""")
code(r"""
auc = V.auc_reference(sq)
ge = V.group_effect_language_controlled(posts, "k1")
tab = pd.DataFrame({k: v for k, v in ge.items() if k != "n_boot_ok"}).T.round(3)
tab.index = ["константа (білий список, укр.)", "переліки СБУ / РНБО", "без мітки", "російська мова"]
display(tab.rename(columns={"coef": "коефіцієнт", "lo": "90 % ниж.", "hi": "90 % верх."}))
# поправка на мовний зсув, виміряний на неманіпулятивних постах UNLP (модуль 2)
from prizma.data import unlp
from prizma.text import postprocess as pp
d_unlp = unlp.load(); z = np.load(REPORTS_DIR / "m1_text" / "baseline_tfidf" / "logits.npz")
k_unlp = pp.apply_platt(z["oof"], pred.calib).max(1); tr = d_unlp.train
delta = k_unlp[(tr.lang == "ru") & ~tr.manipulative].mean() - k_unlp[(tr.lang == "uk") & ~tr.manipulative].mean()
posts["k1_adj"] = np.clip(posts["k1"] - delta * (posts["lang"] == "ru"), 0, 1)
sq_adj, _ = sqi.source_scores(posts, "k1_adj", params)
sq_adj["ref_label"] = sq_adj.channel.map(reg["ref_label"]).replace("", np.nan)
auc_adj = V.auc_reference(sq_adj)
b1 = ge["official_list"]
display(Markdown(f'''
* **AUC індексу:** {auc:.3f}; **з поправкою на мовний зсув ({delta:+.3f}):** {auc_adj:.3f}.
* **Ефект групи за однакової мови:** пости каналів з переліків мають $k_1$ вищий на **{b1["coef"]:+.3f}**
  (90 % інтервал {b1["lo"]:+.3f}…{b1["hi"]:+.3f}); інтервал {"не містить нуля — ефект статистично значущий" if b1["lo"] > 0 else "містить нуль — ефект не доведено"}.
'''))
""")
md(r"""
**Висновок.** Розділення каналів не пояснюється лише мовою: за однакової мови пости каналів з офіційних переліків
мають вищий сигнал маніпулятивності, а поправка на мовний зсув моделі лише частково знижує AUC.
Водночас мова має власний внесок, порівнянний за величиною, тому в звітах системи мовний склад каналу
показується поруч з індексом, а валідація на повних даних проводиться з контролем мови.
""")

md(r"""
## 8. Чутливість до параметрів

Чи не залежить результат від «вдалого» вибору параметрів? Перерахуємо індекс для різних періодів напіврозпаду $\tau$
і різної сили згладжування $n_0$ і подивимось на AUC та на стійкість рейтингу (коефіцієнт Кендалла $\tau_K$
між рейтингом за базовими і за зміненими параметрами; 1 — рейтинг не змінився).
""")
code(r"""
base = sq.set_index("channel")["SQI"]
taus = {"3 доби": 3, "7 діб": 7, "30 діб": 30, "90 діб": 90, "без згасання": 1e6}
n0s = {"0,5": 0.5, "3": 3, "n₀ (оцін.)": prior["n0"], "20": 20, "50": 50}
A = pd.DataFrame(index=pd.Index(list(taus), name="період напіврозпаду τ"), columns=pd.Index(list(n0s), name="сила згладжування n₀"), dtype=float)
K = A.copy()
m = prior["m"]
for tn, tv in taus.items():
    for nn, nv in n0s.items():
        s2, _ = sqi.source_scores(posts, "k1", sqi.SQIParams(tau_days=tv), prior=(m * nv, (1 - m) * nv), bootstrap=False)
        s2["ref_label"] = s2.channel.map(reg["ref_label"]).replace("", np.nan)
        A.loc[tn, nn] = V.auc_reference(s2); K.loc[tn, nn] = V.ranking_stability(base, s2.set_index("channel")["SQI"])
vi.sensitivity_heatmap(A, "AUC (переліки vs білий список)", FIG / "sensitivity_auc.png"); plt.show()
vi.sensitivity_heatmap(K, "Стійкість рейтингу (Кендалл τ відносно базових параметрів)", FIG / "sensitivity_rank.png"); plt.show()
""")
md(r"""
**Що видно.** Якщо AUC і рейтинг майже не змінюються в широкому діапазоні параметрів, висновки не є наслідком
їх «підгонки». Короткий період напіврозпаду (3–7 діб) сильніше змінює рейтинг: тоді індекс фактично
описує лише останні дні. На пробній вибірці (≈ 50 постів) ефект $\tau$ обмежений; на повних 90-денних даних
його буде видно краще.
""")

md(r"""
## 9. Чому канал отримав свою оцінку

Для пояснюваності (вимога R7) розкладемо «втрату» індексу за техніками: для кожного каналу — згладжена
частка кожної техніки, поділена на 10 (рівні ваги технік). Сума внесків — наскільки канал «втрачає» бали
через маніпулятивні техніки.
""")
code(r"""
pcols = [f"p_{t}" for t in TECHNIQUES]
dec = sqi.technique_decomposition(posts, pcols); dec.columns = TECHNIQUES
vi.decomposition(dec, reg["title"].to_dict(), TECH_UK, FIG / "decomposition.png"); plt.show()
""")
md(r"""
**Аналіз помилки: канал «Тексти».** Тексти — медіа з білого списку ІМІ, але індекс у нього низький. Подивимось
на пости з найвищим $k_1$:
""")
code(r"""
tx = posts[posts.channel == "textyorgua"].sort_values("k1", ascending=False).head(3)
for _, r in tx.iterrows():
    top = sorted(((r[f"p_{t}"], TECH_UK[t]) for t in TECHNIQUES), reverse=True)[:2]
    display(Markdown(f"**k1 = {r.k1:.2f}** ({', '.join(f'{n}: {p:.2f}' for p, n in top)})\n\n> {r.text[:400]}…"))
""")
md(r"""
**Пояснення.** Тексти — аналітичне медіа, яке **досліджує** пропаганду й часто цитує маніпулятивні фрагменти.
Модель на рівні тексту не відрізняє *використання* маніпуляції від її *аналізу чи цитування*. Це відоме обмеження
методів класифікації технік, і для системи це означає: (1) індекс — це **ознаки**, а не вердикт; (2) потрібна
ознака «цитування / мета-дискурс» — кандидат на розширення (наприклад, через LLM-пояснення в модулі M10).
""")

md("## 10. Збереження й висновки")
code(r"""
sq.round(4).to_csv(OUT / "sqi_channels.csv", index=False, encoding="utf-8-sig")
(OUT / "summary.json").write_text(json.dumps({"auc": auc, "auc_language_adjusted": auc_adj, "language_shift": float(delta),
    "group_effect_official": ge["official_list"], "group_effect_ru": ge["ru"], "prior": prior,
    "ci_width_ratio_matched_to_bootstrap": float(ratio), "ci_width_ratio_bernoulli_to_bootstrap": float(ratio_bern),
    "prior_bernoulli_n0": prior_bern["n0"], "shrinkage_rmse": shr.to_dict("records"),
    "n_posts": int(len(posts)), "data_source": posts.source.value_counts().to_dict()}, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
display(Markdown(f'''
### Висновки ітерації 3 (оновлюються автоматично)
1. Метод SQI реалізовано: індекс 0–100 з інтервалом, ознакою достатності даних і розкладом за техніками.
2. **Валідація:** AUC = {auc:.3f}; з поправкою на мовний зсув — {auc_adj:.3f}. За однакової мови пости каналів з переліків
   мають $k_1$ вищий на {b1["coef"]:+.3f} ({b1["lo"]:+.3f}…{b1["hi"]:+.3f}) — сигнал не зводиться до мови.
3. **Згладжування на реальних каналах:** з $n_0 = \\sigma^2_w / \\tau^2$ ({prior["n0"]:.2f}) похибка для 3 постів змінюється на {-gain_var:+.0f} %;
   з бінарною формулою ($n_0$ = {prior_bern["n0"]:.1f}) — на {-gain_bern:+.0f} %.
4. **Уточнення методу (три експериментальні поправки):** (а) $n_0 = \\sigma^2_w / \\tau^2$ для неперервних сигналів;
   (б) узгоджений бета-інтервал (ширина ≈ {ratio:.2f} бутстрепу проти {ratio_bern:.1f} у бінарного); (в) достатність даних — за $W$
   (ефективна кількість свіжих постів), а не за обсягом Кіша.
5. **Обмеження:** пробна вибірка (≈ 50 постів на канал), модель навчено на постах 2022–2024 рр., індекс не відрізняє аналіз
   пропаганди від її використання (канал «Тексти»).
'''))
""")

# підсумковий розділ (research/notebooks_final.py)
import sys
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "research"))
from notebooks_final import add_final  # noqa: E402
cells = add_final(cells, "03")

nb = nbf.v4.new_notebook(); nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"name": "prizma", "display_name": "Python (prizma)", "language": "python"},
                  "language_info": {"name": "python"}}
out = ROOT / "notebooks" / "03_source_index.ipynb"; nbf.write(nb, out); print("Створено", out)

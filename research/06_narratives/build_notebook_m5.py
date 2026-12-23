"""Створює ноутбук notebooks/05_narratives.ipynb (ітерація 5: політична релевантність і наративи)."""
from pathlib import Path

import nbformat as nbf

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Ітерація 5. Політична релевантність і наративи

**Навіщо.** Модель технік (ітерація 1) відповідає на питання «*як* написано» — чи є в тексті емоційна лексика,
ярлики, апеляція до страху. Але техніки трапляються і в неполітичних постах (реклама, спорт), а маніпуляція,
яку досліджує робота, — політична. Тому потрібні ще два сигнали:

1. **Політична релевантність** — чи стосується пост влади, війни, безпеки, міжнародних відносин. Це фільтр:
   індекс джерела рахується на політичних постах, а частка неполітичного контенту описує профіль каналу.
2. **Наративи N1–N10** — *що* стверджується: дискредитація України, «людолови», безнадійність опору,
   «Росія — жертва» тощо (таксономія — `configs/codebooks/codebook_v1.md`).

**Хто розмічає.** Людей-розмітників у проєкті немає, тому розмітку виконує **панель мовних моделей**, а автор
перевіряє її вибірково:

| Розмітник | Модель | Де запускається | Статус |
|---|---|---|---|
| `claude` | Claude Opus 5.5 (`claude-opus-5-5`) | сесія розробки, 2026-10-06 | ✅ пілот 308 постів |
| `qwen3` | Qwen3 (локально, Ollama) | ПК з RTX 5070, `research/06_narratives/annotate_llm.py` | ⏭ |
| `mamaylm` | MamayLM 2.0 (локально) | ПК з RTX 5070 | ⏭ |
| `author` | автор роботи, сліпа перевірка 200 постів | форма Excel | ⏭ |

> **Чесне обмеження пілоту.** Поки розмітник один, тож усі числа нижче — *описові* оцінки однієї моделі.
> Узгодженість (α Кріппендорфа) і точність відносно автора з'являться після запуску решти панелі. Класифікатор
> наративів навчатимемо лише після масштабування до 1 500–2 000 постів зі згодою панелі α ≥ 0,667.
""")

md("## 1. Підготовка")
code(r"""
import sys, json, warnings
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
from scipy.stats import spearmanr, mannwhitneyu
from sklearn.metrics import roc_auc_score
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src")); warnings.filterwarnings("ignore")
from prizma.config import REPORTS_DIR, ensure_dirs
from prizma.collect.store import load_posts
from prizma.collect.registry import load_registry, GROUP_UK
from prizma.annotate import core
from prizma.data.unlp import guess_lang, TECHNIQUES, TECH_UK
from prizma.text.predictor import load_or_build
from prizma.index import sqi
from prizma import viz, viz_narratives as vn
from prizma.viz_sources import GROUP_COLOR
ensure_dirs(); viz.setup_style()
OUT = REPORTS_DIR / "m5_narratives"; FIG = OUT / "figures"; FIG.mkdir(parents=True, exist_ok=True)
reg = load_registry().set_index("handle"); TITLE = reg["title"].to_dict(); GRP = reg["group"].to_dict()
""")

md(r"""
## 2. Кодова книга

Кодова книга — це одночасно інструкція для автора і промпт для моделей: однакові визначення для всіх розмітників
є передумовою, щоб узгодженість мала сенс. Ключові правила: (1) наратив присвоюється, лише якщо пост його
**просуває**, а не цитує з дистанцією чи спростовує; (2) у сумнівних випадках — не присвоювати.
Версія `v1` зберігається з кожною міткою, тому після уточнення визначень старі й нові мітки не змішуються.
""")
code(r"""
display(Markdown(core.codebook_text()))
""")

md(r"""
## 3. Вибірка

Стратифікована вибірка: **11 постів з кожного з 28 каналів** (усі групи представлені однаково, фіксоване зерно 2026).
Виключено пересилання (їхній автор — інший канал), дублікати й короткі пости (< 80 символів), бо в них немає
що розмічати. Склад вибірки збережено в `reports/m5_narratives/sample_ids.csv` (стовпець `idx` фіксує порядок).
""")
code(r"""
ids = pd.read_csv(OUT / "sample_ids.csv")
S = ids.sort_values("idx").merge(load_posts(), on=["channel", "msg_id"], how="left")
S["grp"] = S.channel.map(GRP); S["lang"] = S.text.apply(guess_lang)
comp = S.groupby("grp").agg(каналів=("channel", "nunique"), постів=("msg_id", "size"),
                            **{"частка ru, %": ("lang", lambda s: round(100 * (s == "ru").mean()))})
display(comp.rename(index=GROUP_UK))
""")

md(r"""
## 4. Пілотна розмітка (розмітник `claude`)

**Протокол.** Модель отримала кодову книгу `v1` і текст кожного поста (до 700 символів, без зображень) і поставила
мітки `relevant` та список наративів з короткою підставою. Мітки збережено у файлі
`configs/labels/labels_claude_pilot_v1.py` (його можна переглянути вручну) і завантажено в таблицю `annotations` бази
`posts.sqlite` з полями: розмітник, версія моделі, версія кодової книги, дата.

**Що могло вплинути на мітки.** Назви каналів моделі не показувались, але тексти часто містять підписи
(«Підпишись на Укрінформ»), а модель знала про існування еталонних груп. Тому пілотні мітки не можна
вважати повністю сліпими, і для валідації використовуємо незалежних розмітників і автора.
""")
code(r"""
L = core.load_labels()
C = L[L.annotator == "claude"].merge(S[["channel", "msg_id", "idx", "text", "grp", "lang"]], on=["channel", "msg_id"])
C["has_narr"] = C.narratives.str.len() > 0
print(f"Розмічено постів: {len(C)}; модель: {C.model_version.iloc[0]}; кодова книга: {C.codebook.iloc[0]}")
print(f"Політично релевантних: {C.relevant.sum()} ({100 * C.relevant.mean():.0f} %); з наративом: {C.has_narr.sum()}")
""")

md(r"""
## 5. Політична релевантність

Стовпці показують частку політичних постів у групі, «вуса» — 90 % довірчий інтервал Вілсона
(він коректний і для малих вибірок, на відміну від «±2 стандартні похибки»).
""")
code(r"""
vn.share_by_group(C, "relevant", "Частка політично релевантних постів, %", FIG / "relevance_by_group.png"); plt.show()
nr = C[C.relevant == 0]
print("Неполітичні пости за групами:", nr.grp.map(GROUP_UK).value_counts().to_dict())
display(nr.groupby("grp").text.apply(lambda s: " | ".join(t[:60] for t in s.head(4))).rename(index=GROUP_UK).to_frame("приклади"))
""")
md(r"""
**Як читати.** Канали з офіційних переліків майже повністю політичні, а медіа з білого списку мають помітну частку
неполітичного контенту: культуру, спорт, науку, сервісні новини, рекламні матеріали. Це очікувано для
повноцінних редакцій. Висновок для індексу: **якщо рахувати сигнал маніпулятивності на всіх постах**, неполітичний
контент «розбавляє» його в медіа і штучно покращує їхній індекс. Тому фільтр релевантності має стояти **перед** обчисленням SQI
(формула зважування $\pi_i$).
""")

md("## 6. Наративи")
code(r"""
vn.narrative_heatmap(C, FIG / "narratives_heatmap.png"); plt.show()
pol = C[C.relevant == 1]
cnt = pd.DataFrame({"постів": pol[core.NARRATIVES].sum(),
                    **{GROUP_UK[g]: pol[pol.grp == g][core.NARRATIVES].sum() for g in GROUP_COLOR}})
cnt.index = [f"{c} {core.NARR_UK[c]}" for c in cnt.index]
display(cnt)
""")
md(r"""
**Як читати.** Наративи зосереджені майже виключно в каналах з офіційних переліків. Найчастіші — дискредитація
української влади (N1) і посилення страхів (N3), далі — «Росія — жертва» (N6) і мобілізація/ТЦК (N2). Звеличення Росії (N7) майже не трапляється: ці канали подають себе як українські й працюють
переважно через внутрішній розкол і страх, а не через пряму прокремлівську риторику. Це відповідає
опублікованим дослідженням про «українізовану» подачу наративів.
У медіа з білого списку пілотна розмітка наративів не виявила: вони пишуть про ті самі події
(удари по мостах, мобілізацію, «мирний план»), але подають їх як факти з джерелами або з дистанцією.
""")
code(r"""
ch = pol.groupby("channel").agg(n_pol=("relevant", "size"), n_narr=("has_narr", "sum")).reset_index()
ch["title"] = ch.channel.map(TITLE); ch["grp"] = ch.channel.map(GRP)
vn.channel_share(ch, FIG / "narrative_share_channels.png"); plt.show()
""")
md(r"""
**Як читати.** На рівні окремих каналів інтервали широкі (≈ 10 політичних постів на канал), тому для індексу
частку наративу треба оцінювати з тим самим емпіричним байєсівським стисканням, що й $k_1$ (ітерація 3).
Серед каналів без мітки наративи епізодичні (окремі пости з ярликами «людолови» або «рудий товариш путіна»).
""")

md(r"""
### Приклади

Приклади з підставами розмітника. Для кожного наративу показано по одному посту (текст скорочено).
""")
code(r"""
ex = pol[pol.has_narr].explode("narratives").drop_duplicates("narratives").reset_index(drop=True)
ex = ex.assign(текст=ex.text.str.slice(0, 220) + "…", канал=ex.channel.map(TITLE))
display(ex[["narratives", "канал", "текст", "rationale"]].rename(columns={"narratives": "наратив", "rationale": "підстава"})
        .sort_values("наратив", key=lambda s: s.str[1:].astype(int)).style.hide(axis="index")
        .set_properties(**{"text-align": "left", "white-space": "normal"}))
""")

md(r"""
## 7. Зв'язок із моделлю технік

Чи «бачить» наративи модель технік (ітерація 1)? Якщо $k_1$ і так високий у постах з наративом, наративи
не додають нової інформації. Якщо ні — це окремий вимір, який індекс має враховувати. Окремо дивимося
українсько- й російськомовні пости, бо в ітерації 3 знайдено мовний зсув моделі.
""")
code(r"""
pred = load_or_build()
P = pred.predict_proba(C.text.tolist()); C["k1"] = sqi.signal_k1(P)
vn.k1_by_narrative(C, FIG / "k1_by_narrative.png"); plt.show()
pol = C[C.relevant == 1]
rows = []
for lang in ["uk", "ru", "усі"]:
    d = pol if lang == "усі" else pol[pol.lang == lang]
    if d.has_narr.nunique() == 2:
        rows.append({"мова": lang, "з наративом": int(d.has_narr.sum()), "без": int((~d.has_narr).sum()),
                     "AUC(k1 → наратив)": roc_auc_score(d.has_narr, d.k1),
                     "p (Манна — Вітні)": mannwhitneyu(d.k1[d.has_narr], d.k1[~d.has_narr]).pvalue})
auc_tab = pd.DataFrame(rows); display(auc_tab.round(3))
""")
code(r"""
Pp = pd.DataFrame(P, columns=TECHNIQUES, index=C.index)[C.relevant == 1]
lift = pd.DataFrame({"без наративу": Pp[~pol.has_narr].mean(), "з наративом": Pp[pol.has_narr].mean()})
lift.index = [TECH_UK[t] for t in lift.index]
vn.technique_lift(lift, FIG / "technique_lift.png"); plt.show()
""")
md(r"""
**Як читати.** Головна проблема пілоту видна в таблиці: **41 з 42 постів з наративом — російськомовні**, а в ітерації 3
ми встановили, що модель технік завищує $k_1$ для російськомовних текстів. Тому загальний AUC змішує наратив з мовою, і
коректне порівняння — **всередині російськомовних постів**: там AUC ≈ 0,76. Тобто модель технік частково вловлює наративи,
але далеко не повністю. З другого графіка видно, *які* техніки супроводжують наративи: страх, невизначеність і сумнів,
апеляція до страху, вибіркові факти, солом'яне опудало й емоційна лексика. «Ейфорія» та «блискучі узагальнення» навпаки нижчі:
це техніки «позитивної» пропаганди, яка в наративах N1–N9 майже не трапляється.
Частина наративних постів написана «рівним» стилем інсайду («наше джерело в ОП повідомляє…»), і модель технік їх пропускає.
Висновок: наративи — **окремий вимір** сигналу, а не дубль $k_1$. Він попередній, бо ґрунтується на одному розмітнику, а
наративні пости зосереджені в 5 каналах однієї мови.
""")

md(r"""
## 8. Наративи на рівні джерел

Перевіряємо, чи частка постів з наративом розрізняє еталонні групи краще, ніж індекс на основі технік (SQI з ітерації 3).
""")
code(r"""
sq = pd.read_csv(REPORTS_DIR / "m3_index" / "sqi_channels.csv").set_index("channel")
ch = ch.set_index("channel"); ch["narr_share"] = ch.n_narr / ch.n_pol; ch["SQI"] = sq.SQI
ch["ref"] = ch.index.map(reg["ref_label"])
ref = ch[ch.ref.isin(["low", "high"])]
auc_narr = roc_auc_score(ref.ref == "low", ref.narr_share); auc_sqi = roc_auc_score(ref.ref == "low", -ref.SQI)
rho, p_rho = spearmanr(ch.narr_share, ch.SQI, nan_policy="omit")
fig, ax = plt.subplots(figsize=(6.5, 4.2))
for g, d in ch.groupby("grp"):
    ax.scatter(d.SQI, 100 * d.narr_share, color=GROUP_COLOR[g], s=45, label=GROUP_UK[g], edgecolor="white")
ax.set_xlabel("SQI (ітерація 3, лише сигнал технік)"); ax.set_ylabel("Частка політичних постів з наративом, %")
ax.legend(frameon=False); viz._grid(ax, "y"); fig.savefig(FIG / "narr_vs_sqi.png", dpi=200, bbox_inches="tight"); plt.show()
display(pd.DataFrame({"показник": ["AUC: частка наративів", "AUC: SQI (техніки)", "ρ Спірмена (наративи ~ SQI)"],
                      "значення": [auc_narr, auc_sqi, rho]}).round(3))
""")
md(r"""
**Як читати.** На пілотних даних частка наративів розділяє еталонні групи так само добре, як SQI на техніках
(AUC ≈ 0,92 проти ≈ 0,93). Єдиний «пропуск» — канал «Наблюдатель» з переліку СБУ: це стрічка повітряних тривог
(«летить у напрямку…»), у якій немає ні наративів, ні технік. Тобто частина каналів з переліків впливає не текстом,
а аудиторією та роллю в мережі пересилань; це аргумент на користь мережевого сигналу $k_7$.
**Цей результат не можна подавати як незалежну валідацію**: пілотні мітки поставив розмітник, що знав про еталонні групи,
а еталон «низької якості» складають саме канали, відомі поширенням наративів. Це *перевірка узгодженості*,
а не доказ. Незалежна перевірка виглядатиме так: (1) мітки сліпої панелі моделей і автора; (2) класифікатор
наративів, навчений на одних каналах і перевірений на інших (сценарій E9 — нові канали).
""")

md(r"""
## 9. Узгодженість розмітників

Метрика — **α Кріппендорфа** (номінальна шкала) окремо для релевантності й кожного наративу. На відміну від
частки збігів вона враховує випадкову згоду, а на відміну від κ Коена працює для будь-якої кількості розмітників
і пропусків. Поріг прийнятності — α ≥ 0,667 (Krippendorff, 2004); мітки з нижчою згодою переглядаються в кодовій книзі.

Реалізацію перевірено на класичному прикладі з підручника Кріппендорфа (4 розмітники, 12 одиниць, пропуски):
очікуване значення 0,743.
""")
code(r"""
demo = np.array([[1, 2, 3, 3, 2, 1, 4, 1, 2, np.nan, np.nan, np.nan],
                 [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, np.nan, 3],
                 [np.nan, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, np.nan],
                 [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, np.nan]])
print(f"α (приклад Кріппендорфа) = {core.krippendorff_alpha_nominal(demo):.3f}  (очікується 0.743)")
ann = sorted(L.annotator.unique())
print("Розмітники в базі:", ann)
if len(ann) >= 2:
    display(core.agreement_table(L, ann).round(3))
else:
    print("Поки один розмітник — α обчислюється після запуску research/06_narratives/annotate_llm.py на ПК з GPU і форми автора.")
""")

md("## 10. Висновки й рішення")
code(r"""
summary = {"sample": int(len(C)), "annotator": "claude", "model_version": C.model_version.iloc[0],
           "codebook": C.codebook.iloc[0], "relevant_share_by_group": C.groupby("grp").relevant.mean().round(4).to_dict(),
           "narr_share_political_by_group": pol.groupby("grp").has_narr.mean().round(4).to_dict(),
           "narr_counts": {k: int(v) for k, v in pol[core.NARRATIVES].sum().items()},
           "auc_k1_to_narr": auc_tab.set_index("мова")["AUC(k1 → наратив)"].round(4).to_dict(),
           "auc_reference_narr_share": round(auc_narr, 4), "auc_reference_sqi": round(auc_sqi, 4),
           "spearman_narr_sqi": round(float(rho), 4)}
(OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
rg = summary["relevant_share_by_group"]
display(Markdown(f'''
| Питання | Відповідь пілоту | Рішення для системи |
|---|---|---|
| Чи потрібен фільтр релевантності? | так: політичних постів у медіа {100 * rg["imi_white"]:.0f} %, у каналах з переліків {100 * rg["official_list"]:.0f} % | SQI рахувати на політичних постах; класифікатор релевантності — перший у конвеєрі |
| Чи дублюють наративи модель технік? | частково: AUC $k_1$ → наратив у ru-постах = {summary["auc_k1_to_narr"].get("ru", float("nan")):.2f} | наративи — окремий сигнал індексу $k_2$ |
| Чи можна відділити наратив від мови? | ні на пілоті: 41 з 42 наративних постів — ru | цілеспрямовано добрати україномовні пости з наративами (пошук за ключовими словами, канали без мітки) |
| Які наративи домінують? | N1 дискредитація влади, N3 страхи, N2 ТЦК | пріоритет класів для навчання й перевірки |
| Чи розрізняє наратив групи? | AUC {auc_narr:.2f} (SQI: {auc_sqi:.2f}) — **не незалежна оцінка** | підтвердити сліпою панеллю й автором |
| Що далі | масштабувати розмітку до 1 500–2 000 постів (панель з 3 моделей), α ≥ 0,667 | потім — донавчання XLM-R на наративах (multi-label) |
'''))
""")

# підсумковий розділ (research/notebooks_final.py)
import sys
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "research"))
from notebooks_final import add_final  # noqa: E402
cells = add_final(cells, "05")

nb = nbf.v4.new_notebook(); nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"name": "prizma", "display_name": "Python (prizma)", "language": "python"},
                  "language_info": {"name": "python"}}
out = ROOT / "notebooks" / "05_narratives.ipynb"; nbf.write(nb, out); print("Створено", out)

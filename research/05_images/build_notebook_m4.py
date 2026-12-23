"""Створює ноутбук notebooks/04_images.ipynb (ітерація 4: зображення)."""
from pathlib import Path

import nbformat as nbf

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Ітерація 4. Зображення: повторне використання, текст на зображеннях, відповідність підпису

**Навіщо.** Пости Telegram часто складаються з тексту й зображення, і частина маніпуляцій реалізується саме через
зображення: старе фото під новим підписом, скріншот із маніпулятивним текстом, ілюстрація, що не стосується
події. У методі це сигнали $k_3$–$k_5$.

**Принцип ітерації.** Спершу — дешеві кроки, які не потребують розмітки; важкі моделі — лише якщо виправдано.

| Крок | Метод | Що дає |
|---|---|---|
| 1 | завантаження зображень | частка постів з фото за групами |
| 2 | перцептивні хеші **PDQ** | ті самі зображення в різних каналах і хто опублікував першим |
| 3 | розпізнавання тексту **EasyOCR** | текст на скріншотах та інфографіці → додатковий вхід для моделі технік |
| 4 | **SigLIP 2** без донавчання | наскільки зображення відповідає підпису (розвідувальний аналіз) |

> **Обмеження даних.** Пробна вибірка охоплює лише останні дні, тому «старі фото під новим підписом»
> поки не виявити: для цього потрібен індекс зображень, накопичений за тижні збору.
""")

md("## 1. Підготовка")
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
from prizma.collect.store import load_posts
from prizma.collect.registry import load_registry, GROUP_UK
from prizma.images import pipeline as ip
from prizma.text.predictor import load_or_build
from prizma.index import sqi, validate as V
from prizma import viz, viz_images as vim
ensure_dirs(); viz.setup_style()
OUT = REPORTS_DIR / "m4_images"; FIG = OUT / "figures"; FIG.mkdir(parents=True, exist_ok=True)
reg = load_registry().set_index("handle"); TITLE = reg["title"].to_dict(); GRP = reg["group"].to_dict()

def show_images(rows, captions, ncol=4, w=3.2):
    # показує зображення з підписами в сітці
    n = len(rows); nrow = int(np.ceil(n / ncol))
    fig, axs = plt.subplots(nrow, ncol, figsize=(w * ncol, w * nrow * 1.05))
    for ax in np.ravel(axs): ax.axis("off")
    for ax, (_, r), cap in zip(np.ravel(axs), rows.iterrows(), captions):
        ax.imshow(plt.imread(store.TG_DIR / r["path"])); ax.set_title(cap, fontsize=10)
    plt.tight_layout(); plt.show()
""")

md(r"""
## 2. Скільки постів містять зображення

Конвеєр завантажує зображення (у веб-режимі — перше фото поста) у `C:\prizma\data\telegram\media\`.
Повторний запуск обробляє лише нові файли.
""")
code(r"""
con = ip.connect()
print("Завантажено нових:", ip.download(con), "| захешовано нових:", ip.compute_hashes(con))
posts = load_posts(); posts["grp"] = posts["channel"].map(GRP)
img = ip.load_images()
vim.share_by_group(posts.assign(photo=posts.has_photo.astype(float)), "photo", "Частка постів із зображенням, %", FIG / "photo_share.png"); plt.show()
print(f"Постів: {len(posts)}, із зображенням: {posts.has_photo.sum()}, оброблено зображень: {len(img)}")
""")
md(r"""
**Що видно.** Зображення є приблизно в кожному третьому–другому пості, тобто аналіз лише тексту пропускає
значну частину контенту. Частка постів з фото різниться між групами, але не радикально.
""")

md(r"""
## 3. Ті самі зображення в різних каналах (перцептивні хеші PDQ)

**Простими словами.** Перцептивний хеш — це «відбиток» зображення з 256 бітів. Схожі зображення мають схожі відбитки,
навіть якщо картинку стиснули, змінили розмір чи трохи обрізали. Кількість бітів, якими відрізняються два відбитки,
— **відстань PDQ**. За рекомендацією розробників (Meta), відстань ≤ 31 означає «те саме зображення».

Для кожної пари однакових зображень визначаємо, **хто опублікував першим** і **через скільки годин** зображення повторили.
""")
code(r"""
nd = ip.near_duplicates(img)
cross = nd[nd.ch_first != nd.ch_second]
display(Markdown(f"Пар однакових зображень: **{len(nd)}**, з них між різними каналами: **{len(cross)}**, "
                 f"у межах одного каналу: **{len(nd) - len(cross)}**."))
vim.lag_hist(nd, FIG / "dup_lag.png"); plt.show()
vim.borrowing_matrix(nd, GRP, FIG / "borrowing_matrix.png"); plt.show()
""")
code(r"""
# Приклад: одне зображення, опубліковане кількома каналами (найбільша група дублікатів)
import networkx as nx
G = nx.Graph(); G.add_edges_from(((r.ch_first, r.msg_first), (r.ch_second, r.msg_second)) for r in nd.itertuples())
comp = max(nx.connected_components(G), key=len)
ex = img.set_index(["channel", "msg_id"]).loc[list(comp)].reset_index().sort_values("date")
show_images(ex.head(8), [f"{TITLE.get(r.channel, r.channel)}\n{r.date:%d.%m %H:%M}" for r in ex.head(8).itertuples()])
""")
code(r"""
# Частка «запозичених» зображень: зображення, яке раніше вже опублікував ІНШИЙ канал
borrowed = set(zip(cross.ch_second, cross.msg_second))
img["borrowed"] = [(c, m) in borrowed for c, m in zip(img.channel, img.msg_id)]
vim.share_by_group(img, "borrowed", "Частка зображень, раніше опублікованих іншим каналом, %", FIG / "borrowed_share.png"); plt.show()
bc = img.groupby("channel")["borrowed"].mean().sort_values(ascending=False).head(8)
display(bc.rename(index=TITLE).mul(100).round(1).rename("% запозичених").to_frame())
# «Оригінальність»: у скількох міжканальних парах група була першоджерелом, а у скількох — повторювала
g1 = cross.ch_first.map(GRP).value_counts(); g2 = cross.ch_second.map(GRP).value_counts()
orig = pd.DataFrame({"першими": g1, "повторювали": g2}).fillna(0).astype(int)
orig["частка першими, %"] = (100 * orig["першими"] / (orig["першими"] + orig["повторювали"])).round(0)
display(orig.rename(index=GROUP_UK))
""")
md(r"""
**Як читати.** Майже всі повтори — між різними каналами з затримкою від хвилин до кількох годин: це звичайне
поширення новинних фото (офіційні фото, фото агенцій). Два спостереження:
* **Запозичення як таке не є ознакою низької якості.** Найбільшу частку чужих зображень мають не канали з переліків,
  а анонімні канали без мітки; медіа з білого списку теж повторюють фото одне одного.
* **Відрізняється роль у поширенні:** канали з офіційних переліків майже ніколи не є першоджерелом зображення,
  а переважно повторюють контент інших (зокрема медіа з білого списку), подаючи його вже зі своїм текстом.
  Саме поєднання «чуже фото + власний підпис» — ситуація, де можлива маніпуляція контекстом.

Кількість пар у пробній вибірці мала, тому це **описові** результати: як окремий сигнал індексу запозичення
не включаємо, а використовуємо як **тригер** перевірки «фото — підпис» і як вхід для аналізу координації ($k_7$)
на повних даних.
""")

md(r"""
## 4. Текст на зображеннях (OCR)

Скріншоти, інфографіка, «цитатні» картинки містять текст, якого модель технік не бачить. Розпізнаємо його
(EasyOCR: українська, російська, англійська) і перевіримо, чи змінюється сигнал маніпулятивності $k_1$,
якщо модель отримує текст поста **разом** з текстом на зображенні.
""")
code(r"""
img = ip.load_images()
img["has_ocr_text"] = img["ocr_chars"].fillna(0) >= 20
vim.share_by_group(img, "has_ocr_text", "Частка зображень із текстом (≥ 20 символів), %", FIG / "ocr_share.png"); plt.show()
pred = load_or_build()
t_only = img["text"].fillna("").tolist()
t_ocr = [(a + " " + (b or "")).strip() for a, b in zip(img["text"].fillna(""), img["ocr_text"].fillna(""))]
img["k1"] = sqi.signal_k1(pred.predict_proba(t_only)); img["k1_ocr"] = sqi.signal_k1(pred.predict_proba(t_ocr))
vim.k1_ocr_shift(img, FIG / "k1_ocr_shift.png"); plt.show()
d = img[img.has_ocr_text]
display(d.groupby("grp")[["k1", "k1_ocr"]].mean().rename(index=GROUP_UK).round(3).assign(зміна=lambda x: x.k1_ocr - x.k1))
""")
code(r"""
# Приклади зображень з текстом, де текст на зображенні найсильніше підвищив k1
top = d.assign(delta=d.k1_ocr - d.k1).sort_values("delta", ascending=False).head(4)
show_images(top, [f"{TITLE.get(r.channel, r.channel)}: k1 {r.k1:.2f} → {r.k1_ocr:.2f}" for r in top.itertuples()], ncol=4)
for r in top.itertuples():
    display(Markdown(f"**{TITLE.get(r.channel, r.channel)}** — текст на зображенні: «{(r.ocr_text or '')[:200]}»"))
""")
code(r"""
# Чи покращує врахування тексту на зображеннях індекс джерела?
P = load_posts(); P = P[P.text.str.len() >= 30].copy()
P["k1"] = sqi.signal_k1(pred.predict_proba(P.text.tolist()))
m = img.set_index(["channel", "msg_id"])["k1_ocr"]
P["k1_ocr"] = [max(k, m.get((c, i), k)) if (c, i) in m.index else k for c, i, k in zip(P.channel, P.msg_id, P.k1)]
res = {}
for col in ["k1", "k1_ocr"]:
    s, _ = sqi.source_scores(P, col, bootstrap=False); s["ref_label"] = s.channel.map(reg["ref_label"]).replace("", np.nan)
    res[col] = V.auc_reference(s)
display(Markdown(f"AUC індексу SQI: лише текст поста — **{res['k1']:.3f}**; з текстом на зображеннях — **{res['k1_ocr']:.3f}**"))
""")
md(r"""
**Що видно.** Текст є приблизно на половині зображень, а в каналах з офіційних переліків — частіше (≈ 64 % проти ≈ 50 %
у білому списку): там поширені картинки-цитати та скріншоти. Для окремих постів текст на зображенні суттєво змінює
оцінку маніпулятивності в обидва боки — додавання нейтрального тексту зі скріншота може «розбавити» емоційний підпис.
На рівні джерел приріст AUC невеликий (зміна позиції одного каналу) і на пробній вибірці не є значущим.
Оскільки OCR дешевий і не потребує розмітки, текст на зображеннях **включається у вхід моделі технік**, а його
внесок оцінюється на повних даних.
""")

md(r"""
## 5. Відповідність «зображення — підпис» (SigLIP 2, без донавчання)

SigLIP 2 перетворює зображення і текст на вектори в спільному просторі; косинусна подібність показує, наскільки
вони «про одне». Модель багатомовна (109 мов), тож підписи українською й російською не треба перекладати.

> **Важливо.** Низька подібність ≠ маніпуляція. Новини часто ілюструють загальними фото (прапор, будівля, портрет),
> які слабко пов'язані з текстом. Виявлення саме **підміни контексту** потребує донавченої моделі (
> набір NewsCLIPpings) і українського тестового набору — тут лише розвідувальний аналіз.
""")
code(r"""
img = ip.load_images()
if img["clip_sim"].notna().sum() == 0:
    print("Подібність ще не обчислено. Запустіть: ip.run_clip(ip.connect())")
else:
    vim.clip_by_group(img, FIG / "clip_by_group.png"); plt.show()
    low = img.dropna(subset=["clip_sim"]).sort_values("clip_sim").head(4)
    show_images(low, [f"{TITLE.get(r.channel, r.channel)}: {r.clip_sim:.3f}" for r in low.itertuples()], ncol=4)
    for r in low.itertuples():
        display(Markdown(f"**{TITLE.get(r.channel, r.channel)}** ({r.clip_sim:.3f}): {(r.text or '')[:220]}…"))
""")
md(r"""
**Як читати.** Абсолютні значення подібності SigLIP 2 малі (≈ 0,08) — це особливість моделей, навчених із сигмоїдною
функцією втрат; має значення лише порівняння. Розподіли в групах практично однакові, а найменш схожі пари —
пости, проілюстровані загальними фото (портрет, пейзаж, архівне фото), що не суперечить тексту. Це підтверджує висновок огляду
([Papadopoulos et al., 2025]): проста подібність вимірює «схожість», а не фактичну узгодженість.
""")

md("## 6. Висновки: які сигнали зображень брати в систему")
code(r"""
img = ip.load_images()
img["has_ocr_text"] = img["ocr_chars"].fillna(0) >= 20
borrowed = set(zip(cross.ch_second, cross.msg_second))
img["borrowed"] = [(c, m) in borrowed for c, m in zip(img.channel, img.msg_id)]
summary = {"images": int(len(img)), "dup_pairs": int(len(nd)), "cross_channel_pairs": int(len(cross)),
           "ocr_text_share": float(img.has_ocr_text.mean()), "borrowed_share_by_group": img.groupby("grp")["borrowed"].mean().round(4).to_dict(),
           "auc_k1": res["k1"], "auc_k1_with_ocr": res["k1_ocr"]}
import json; (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
display(Markdown(f'''
| Сигнал | Рішення | Обґрунтування |
|---|---|---|
| Текст на зображеннях (OCR) | **включити** у вхід моделі технік | у {100 * summary["ocr_text_share"]:.0f} % зображень є текст; дешево, без розмітки; AUC {res["k1"]:.3f} → {res["k1_ocr"]:.3f} |
| Запозичення зображень між каналами (PDQ) | **тригер** перевірки підпису й вхід для $k_7$; як окремий сигнал — ні | {len(cross)} міжканальних пар; запозичують усі групи (7–15 %), але канали з переліків рідко є першоджерелом |
| Старі фото під новим підписом ($k_4$) | **відкласти** до накопичення індексу | у пробній вибірці (кілька днів) не виявити; потрібен архів за тижні |
| Подібність «фото — підпис» без навчання ($k_3$) | **не включати** як сигнал | низька подібність ≠ маніпуляція; потрібна донавчена модель і UA-тест |
| Синтетичні зображення ($k_5$) | **наступний крок** | детектор на ознаках CLIP |
'''))
""")

# підсумковий розділ (research/notebooks_final.py)
import sys
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "research"))
from notebooks_final import add_final  # noqa: E402
cells = add_final(cells, "04")

nb = nbf.v4.new_notebook(); nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"name": "prizma", "display_name": "Python (prizma)", "language": "python"},
                  "language_info": {"name": "python"}}
out = ROOT / "notebooks" / "04_images.ipynb"; nbf.write(nb, out); print("Створено", out)

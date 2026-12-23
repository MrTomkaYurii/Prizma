"""Титульний аркуш і бланк завдання (з календарним планом) із шаблону кафедри zrazok_kafedry.docx.
Заповнюються дані з diploma/src/meta.yaml; невідоме — жовтим. Результат: diploma/src/build/_tmp/_title_task.docx.
"""
import argparse, re, sys
from pathlib import Path
import yaml
import docx
from docx.enum.text import WD_COLOR_INDEX
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[3]
ap = argparse.ArgumentParser()
ap.add_argument("--template", default=str(ROOT / "diploma/src/tools/zrazok_kafedry.docx"))
a = ap.parse_args()
meta = yaml.safe_load((ROOT / "diploma/src/meta.yaml").read_text(encoding="utf-8"))
slides_md = (ROOT / "diploma/src/presentation/slides_list.md").read_text(encoding="utf-8").splitlines()
SLIDES_TEXT = next((l.strip().replace("—", "–") for l in slides_md if l.strip().startswith("1 Титульний")), "")
# стислий перелік (групами слайдів), щоб завдання вмістилося на одному аркуші з двох боків
SLIDES_TEXT = meta.get("slides_task") or SLIDES_TEXT

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
d = docx.Document(a.template)
body = d.element.body
els = list(body.iterchildren())
cut = next(i for i, el in enumerate(els) if "".join(t.text or "" for t in el.iter(W + "t")).strip().startswith("Анотація"))
for el in els[cut:]:
    if el.tag != W + "sectPr":
        body.remove(el)

paras, seen = [], []
for el in list(body.iterchildren()):
    for p in el.iter(W + "p"):
        if any(p is q for q in seen):
            continue
        seen.append(p)
        paras.append(docx.text.paragraph.Paragraph(p, d))


def put(p, text, yellow=False):
    runs = p.runs
    if not runs:
        r = p.add_run(text)
    else:
        r = runs[0]
        r.text = text
        for x in runs[1:]:
            x._r.getparent().remove(x._r)
    r.font.highlight_color = WD_COLOR_INDEX.YELLOW if yellow else None


topic = meta.get("topic") or ""
TOPIC = topic or "[[тема за наказом: meta.yaml]]"
st, sv = meta["student"], meta["supervisor"]
short_names = [st["short"], sv["short"], meta.get("normcontrol") or "________________", meta.get("reviewer") or "________________", st["short"], sv["short"]]
short_yellow = [False, False, not meta.get("normcontrol"), not meta.get("reviewer"), False, False]  # невідоме — жовтим пропуском
k_short = 0
done_topic_title = done_topic_task = False
mode = None

def drop(p):
    """Прибирає зайвий рядок-заготовку бланка (якщо в комірці є інші абзаци), інакше лише очищає."""
    par = p._p.getparent()
    if par is not None and len(par.findall(W + "p")) > 1:
        par.remove(p._p)
    else:
        put(p, "", yellow=False)


for p in paras:
    t = p.text.strip()
    if t.startswith("1. Тема роботи"):
        mode = "task_topic"
    elif t == "Тема" and mode == "task_topic":
        put(p, TOPIC, yellow=False); mode = None; done_topic_task = True
    elif t == "Тема" and not done_topic_title:
        put(p, TOPIC, yellow=False); done_topic_title = True
    elif t == "Тема":
        put(p, "", yellow=False)
    elif t == "VI":
        put(p, str(st.get("course") or "VI"), yellow=False)
    elif t.replace(" ", "") in ("СНнм-61",):
        put(p, st.get("group") or "СНмд-61", yellow=False)
    elif t == "Прізвище І.П." and k_short < len(short_names):
        put(p, short_names[k_short], yellow=short_yellow[k_short]); k_short += 1
    elif t == "Прізвище Ім’я По Батькові":
        put(p, st["full"], yellow=False)
    elif t.startswith("Прізвище Ім’я По Батькові,"):
        put(p, sv["line"], yellow=False)
    elif t.startswith("«") and "2026 р." in t:
        put(p, "«16» листопада 2026 р.", yellow=False)
    elif re.fullmatch(r"\d+ \w+ 2026 р\.?", t):
        put(p, t, yellow=False)
    elif t.startswith("Наукові публікації") or t.startswith("збору та аналізу"):
        put(p, "Набір даних UNLP 2025 з розміткою маніпулятивних технік; корпус 28 каналів Telegram і 22 онлайн-видань; "
               "архів спростувань фактчекерів; наукові публікації з виявлення маніпулятивних технік і оцінювання надійності джерел."
             if t.startswith("Наукові") else "", yellow=False)
    elif t.startswith("Вступ. 1 Аналіз"):
        # перелік розділів — кожен з нового рядка з дефісом, без номерів (правка автора 10.12.2026 у Word)
        put(p, "\n".join("- " + s for s in (
            "Вступ.", "Аналіз проблеми оцінювання надійності новинних джерел за ознаками маніпуляцій.",
            "Індекс надійності джерела з поправками і гібридний нейромережевий конвеєр.",
            "Навчання моделей, перевірка гіпотез і програмна система.",
            "Охорона праці та безпека в надзвичайних ситуаціях.", "Висновки.")), yellow=False)
        mode = "content"
    elif t == "Згідно календар-ного плану":   # консультанти: дати й підписи ставлять вручну (правка автора 10.12.2026)
        put(p, "", yellow=False)
    elif t == "завдання видав":                # заголовок колонки — у два рядки, як у Word автора
        put(p, "завдання\nвидав", yellow=False)
    elif mode == "content" and (t in ("....", "...", "3 ...") or t.startswith("4 Охорона")):
        drop(p)
    elif t.startswith("1 Титульна сторінка"):
        put(p, SLIDES_TEXT, yellow=False); mode = "slides"
    elif mode == "slides" and (t.startswith("4 Актуальність") or t.startswith("7 ...") or t == "..." or t.startswith("... 16")):
        drop(p)
    elif t.startswith("Сенчишин"):
        put(p, "Гурик О.Я., доцент каф. МТ", yellow=False)
    elif t.startswith("Теслюк"):  # у наказі двоє консультантів з БНС — до уточнення пропуск
        bns = ((meta.get("consultants") or {}).get("bns") or {}).get("name")
        put(p, bns or "________________", yellow=not bns)
    elif t == "25.05.2026":
        put(p, meta.get("defense") or "__.12.2026", yellow=not meta.get("defense"))

# Fill item 2 deadline in Table 4
for tbl in d.tables:
    for row in tbl.rows:
        if row.cells and "2. Термін подання" in row.cells[0].text:
            put(row.cells[-1].paragraphs[0], meta.get("deadline") or "16 грудня 2026 року", yellow=False)

for p in paras:
    t = p.text
    for old, new in (("«Назва першого розділу", "«Аналіз проблеми оцінювання надійності новинних джерел за ознаками маніпуляцій»"),
                     ("«Назва другого розділу", "«Індекс надійності джерела з поправками і гібридний нейромережевий конвеєр»"),
                     ("«Назва третього розділу", "«Навчання моделей, перевірка гіпотез і програмна система»")):
        if old in t:
            put(p, t.split(old)[0] + new, yellow=False)
    if p.text.strip() in ("...", "...»", "....", "... ...", "…"):
        drop(p)

# календарний план: «Виконано» курсивом в усіх етапах, крім захисту (як у зразку кафедри) — та сама функція,
# що й у збиранні записки
sys.path.insert(0, str(ROOT / "diploma/src/build/word_versions"))
from fix_text import mark_calendar_done, fix_task_details
for p in paras:
    if p.text.strip() == "Виконано":
        put(p, "", yellow=False)
fix_task_details(body)
mark_calendar_done(body)

for p in paras:
    t = p.text.strip()
    if t == "122 Комп’ютерні науки":
        put(p, meta["specialty"].replace("'", "’"), yellow=False)
    elif t.startswith("Затверджені наказом") and meta["order"].get("number"):
        put(p, "Затверджені наказом ректора від «13» листопада 2026 року № " + meta["order"]["number"], yellow=False)

for p in paras:
    if "(Потрібно перекопіпастити" in p.text:
        put(p, p.text.split("(Потрібно")[0].rstrip(), yellow=False)
    for r in p.runs:
        if r.font.highlight_color in (WD_COLOR_INDEX.RED, WD_COLOR_INDEX.BRIGHT_GREEN):
            r.font.highlight_color = None

# Tighten top-level empty paragraphs before "Тернопіль" on Title Sheet so Title Sheet fits strictly on 1 page
top_ps = [el for el in list(body.iterchildren()) if el.tag == W + "p"]
removed = 0
for el in top_ps[:15]:
    txt = "".join(t.text or "" for t in el.iter(W + "t")).strip()
    if not txt and el.find(".//" + W + "sectPr") is None and removed < 5:
        body.remove(el)
        removed += 1
# Also remove 1 empty spacer row in Table 2 on Title Sheet so "Тернопіль 2026" never spills onto page 2
if len(d.tables) > 2 and len(d.tables[2].rows) > 6:
    r3 = d.tables[2].rows[3]._tr
    if not "".join(t.text or "" for t in r3.iter(W + "t")).strip():
        r3.getparent().remove(r3)

for sec in d.sections:
    for hf in (sec.header, sec.footer, sec.first_page_header, sec.even_page_header):
        hf.is_linked_to_previous = False
        for q in hf.paragraphs:
            for ch in list(q._p):
                if ch.tag != W + "pPr":
                    q._p.remove(ch)

out = ROOT / "diploma/src/build/_tmp/_title_task.docx"
out.parent.mkdir(parents=True, exist_ok=True)
d.save(out)
print("ok", out)

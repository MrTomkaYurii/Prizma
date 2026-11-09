r"""Титульний аркуш і бланк завдання (з календарним планом) записки v2 — із шаблону кафедри
Mag_2026_SNnm_61_Prizvyshche_I_P.docx: беруться перші сторінки шаблону до «Анотації», заповнюються дані з
thesis/v2/meta.yaml; невідоме — жовтим. Результат: thesis/docx/v2/_title_task.docx (потім build_docx.py склеює).
Запуск:  C:\prizma\.venv\Scripts\python.exe thesis/v2/tools/title_task.py [--template шлях]
"""
import argparse, copy, re
from pathlib import Path
import yaml
import docx
from docx.enum.text import WD_COLOR_INDEX

ROOT = Path(__file__).resolve().parents[3]
ap = argparse.ArgumentParser()
ap.add_argument("--template", default=r"C:\Users\SADGORA-PC\AppData\Local\Temp\Mag_2026_SNnm_61_Prizvyshche_I_P.docx")
a = ap.parse_args()
meta = yaml.safe_load((ROOT / "thesis/v2/meta.yaml").read_text(encoding="utf-8"))
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
d = docx.Document(a.template)
body = d.element.body
els = list(body.iterchildren())
# зріз до «Анотація»
cut = next(i for i, el in enumerate(els) if "".join(t.text or "" for t in el.iter(W + "t")).strip().startswith("Анотація"))
for el in els[cut:]:
    if el.tag != W + "sectPr":
        body.remove(el)
# останній абзац перед зрізом часто містить розрив розділу — лишаємо як є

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
    if yellow:
        r.font.highlight_color = WD_COLOR_INDEX.YELLOW


topic = meta.get("topic") or ""
TOPIC = topic or "Розроблення гібридного нейромережевого конвеєра для оцінювання надійності новинних джерел за ознаками політичних маніпуляцій"
st, sv = meta["student"], meta["supervisor"]
short_names = [st["short"], sv["short"], meta["normcontrol"], meta.get("reviewer") or "________________", st["short"], sv["short"]]
short_yellow = [False, False, False, not meta.get("reviewer"), False, False]
k_short = 0
done_topic_title = done_topic_task = False
mode = None
for p in paras:
    t = p.text.strip()
    if t.startswith("1. Тема роботи"):
        mode = "task_topic"
    elif t == "Тема" and mode == "task_topic":
        put(p, TOPIC, yellow=not topic); mode = None; done_topic_task = True
    elif t == "Тема" and not done_topic_title:
        put(p, TOPIC, yellow=not topic); done_topic_title = True
    elif t == "Тема":
        put(p, "")  # дубль рядка теми в шаблоні
    elif t == "VI":
        put(p, st.get("course") or "VI", yellow=True)
    elif t.replace(" ", "") in ("СНнм-61",):
        put(p, st.get("group") or "СНнм-6_", yellow=not st.get("group"))
    elif t == "Прізвище І.П." and k_short < len(short_names):
        put(p, short_names[k_short], yellow=short_yellow[k_short]); k_short += 1
    elif t == "Прізвище Ім’я По Батькові":
        put(p, st["full"])
    elif t.startswith("Прізвище Ім’я По Батькові,"):
        put(p, sv["line"])
    elif t.startswith("«") and "2026 р." in t:
        put(p, t, yellow=True)
    elif t.startswith("Затверджені наказом"):
        put(p, t, yellow=not meta["order"].get("number"))
    elif re.fullmatch(r"\d+ \w+ 2026 р\.?", t):
        put(p, t, yellow=True)
    elif t.startswith("Наукові публікації") or t.startswith("збору та аналізу"):
        put(p, "Набір даних UNLP 2025 з розміткою маніпулятивних технік; корпус 28 каналів Telegram і 22 онлайн-видань; "
               "архів спростувань фактчекерів; наукові публікації з виявлення маніпулятивних технік і оцінювання надійності джерел."
             if t.startswith("Наукові") else "")
    elif t.startswith("Вступ. 1 Аналіз"):
        put(p, "Вступ. 1 Аналіз проблеми маніпулятивного впливу в новинах і методів його виявлення. 2 Математична модель "
               "оцінки надійності джерела і гібридний нейромережевий конвеєр. 3 Навчання моделей, експериментальна перевірка і "
               "програмна система. 4 Охорона праці та безпека в надзвичайних ситуаціях. Висновки. Додатки.")
        mode = "content"
    elif mode == "content" and (t in ("....", "...", "3 ...") or t.startswith("4 Охорона")):
        put(p, "")
    elif t.startswith("1 Титульна сторінка"):
        put(p, "Перелік слайдів – після підготовки презентації", yellow=True); mode = "slides"
    elif mode == "slides" and (t.startswith("4 Актуальність") or t.startswith("7 ...") or t == "..." or t.startswith("... 16")):
        put(p, "")
    elif t.startswith("Сенчишин") or t.startswith("Теслюк"):
        put(p, t, yellow=True)
    elif re.search(r"\d\d\.\d\d\.2026", t):
        put(p, t, yellow=True)
    elif "Назва першого розділу" in t or t.startswith("Оформлення розділу «Назва"):
        pass
for p in paras:  # назви розділів у календарному плані
    t = p.text
    for old, new in (("«Назва першого розділу", "«Аналіз проблеми маніпулятивного впливу в новинах і методів його виявлення»"),
                     ("«Назва другого розділу", "«Математична модель оцінки надійності джерела і гібридний нейромережевий конвеєр»"),
                     ("«Назва третього розділу", "«Навчання моделей, експериментальна перевірка і програмна система»")):
        if old in t:
            put(p, t.split(old)[0] + new)
    if p.text.strip() in ("...", "...»", "....", "... ...", "…"):
        put(p, "")
for p in paras:  # «Виконано» в календарному плані вписують від руки (МВ, п. 3.4)
    if p.text.strip() == "Виконано":
        put(p, "")
for sec in d.sections:  # на титулі й завданні номер сторінки не друкується
    for hf in (sec.header, sec.footer, sec.first_page_header, sec.even_page_header):
        hf.is_linked_to_previous = False
        for q in hf.paragraphs:  # прибрати все, крім властивостей абзацу (зокрема поля PAGE у fldSimple)
            for ch in list(q._p):
                if ch.tag != W + "pPr":
                    q._p.remove(ch)
out = ROOT / "thesis/docx/v2/_title_task.docx"
out.parent.mkdir(parents=True, exist_ok=True)
d.save(out)
print("ok", out)

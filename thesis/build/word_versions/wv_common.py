"""Спільні функції для правок Word-файлу записки (python-docx + lxml)."""
import re
from docx.oxml.ns import qn

W = lambda t: qn("w:" + t)


def ptext(p):
    """Текст абзацу (лише w:t, тобто вигляд після прийняття правок)."""
    return "".join(t.text or "" for t in p.iter(W("t")))


def pstyle(p):
    ppr = p.find(W("pPr"))
    if ppr is None or ppr.find(W("pStyle")) is None:
        return ""
    return ppr.find(W("pStyle")).get(W("val"))


# Ідентифікатори стилів, на які спираються скрипти, — як їх зберігає Word. LibreOffice зберігає ті самі стилі
# під іншими ідентифікаторами (heading 1 → «Heading1», «Заголовок структурний» → «Style14», а «1» в нього —
# символьний стиль «Заголовок 1 Знак»), тож після збереження записки в LibreOffice скрипти не знаходили
# заголовків. normalize_style_ids() повертає Word-ідентифікатори за назвами стилів.
WORD_STYLE_IDS = {"heading 1": "1", "heading 2": "2", "heading 3": "3", "Заголовок структурний": "af1",
                  "Позначення додатка": "af2", "Підпис рисунка": "af5", "Пояснення формули": "afd"}
_REF_TAGS = ("pStyle", "rStyle", "tblStyle", "basedOn", "next", "link")


def normalize_style_ids(doc):
    """Перейменувати ідентифікатори стилів у Word-вигляд (WORD_STYLE_IDS) з усіма посиланнями на них.
    Ідемпотентно; повертає список перейменувань «старий → новий»."""
    styles = doc.styles.element
    by_id = {s.get(W("styleId")): s for s in styles.iter(W("style"))}
    name_of = {sid: (s.find(W("name")).get(W("val")) if s.find(W("name")) is not None else "") for sid, s in by_id.items()}
    plan = {}
    for name, tgt in WORD_STYLE_IDS.items():
        cur = next((sid for sid, n in name_of.items() if n == name), None)
        if cur is None or cur == tgt:
            continue
        plan[cur] = tgt
        if tgt in by_id and name_of[tgt] != name and tgt not in plan:   # чужий стиль з потрібним id — відсунути
            plan[tgt] = tgt + "_lo"
    if not plan:
        return []
    tmp = {old: f"__tmp{k}" for k, old in enumerate(plan)}
    parts = [p for p in doc.part.package.iter_parts() if hasattr(p, "_element")]
    for step in (tmp, {tmp[o]: n for o, n in plan.items()}):
        for part in parts:
            for el in part._element.iter():
                if not isinstance(el.tag, str):
                    continue
                local = el.tag.split("}")[-1]
                if local == "style" and el.get(W("styleId")) in step:
                    el.set(W("styleId"), step[el.get(W("styleId"))])
                elif local in _REF_TAGS and el.get(W("val")) in step:
                    el.set(W("val"), step[el.get(W("val"))])
    return [f"{o} → {n}" for o, n in plan.items()]


def body_paragraphs(doc):
    """Абзаци тіла документа в порядку появи, разом з абзацами в таблицях."""
    return list(doc.element.body.iter(W("p")))


def regex_sub_in_paragraph(p, pattern, repl):
    """Замінити збіги регулярного виразу в абзаці, навіть якщо збіг розбито між кількома w:t.

    repl — функція(match) -> str. Текст заміни кладеться в перший w:t збігу, решта символів збігу
    вилучається з наступних w:t. Повертає кількість замін."""
    ts = list(p.iter(W("t")))
    if not ts:
        return 0
    full = "".join(t.text or "" for t in ts)
    ms = list(re.finditer(pattern, full))
    if not ms:
        return 0
    # межі кожного w:t у суцільному тексті
    bounds, pos = [], 0
    for t in ts:
        n = len(t.text or "")
        bounds.append((pos, pos + n))
        pos += n
    for m in reversed(ms):
        new = repl(m)
        if new == m.group(0):
            continue
        s, e = m.start(), m.end()
        first = True
        for t, (a, b) in zip(ts, bounds):
            if b <= s or a >= e:
                continue
            txt = t.text or ""
            ls, le = max(s, a) - a, min(e, b) - a
            if first:
                t.text = txt[:ls] + new + txt[le:]
                first = False
            else:
                t.text = txt[:ls] + txt[le:]
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    return len(ms)


def set_paragraph_text(p, text):
    """Залишити в абзаці один w:r з текстом (властивості беруться з першого w:r)."""
    runs = p.findall(W("r"))
    rpr = runs[0].find(W("rPr")) if runs else None
    for child in list(p):
        if child.tag != W("pPr"):
            p.remove(child)
    r = p.makeelement(W("r"), {})
    if rpr is not None:
        import copy
        r.append(copy.deepcopy(rpr))
    t = r.makeelement(W("t"), {})
    t.text = text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    p.append(r)

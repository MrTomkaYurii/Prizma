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

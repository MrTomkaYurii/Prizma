"""Обсяг роботи в анотаціях і вступі — за фактичним документом і його PDF.

Рахує: сторінки (номер останньої сторінки; основний текст — від «ВСТУП» до кінця «ВИСНОВКИ»), рисунки й таблиці
(за підписами «Рисунок X.Y –», «Таблиця X.Y –»; «Продовження таблиці» не рахується), додатки, джерела
й слайди презентації. Записує їх в анотацію («С. …, рис. – …»), ANNOTATION («P. …, fig. – …») і абзац
«Структура й обсяг» вступу за формою зразка кафедри.

    python counts.py документ.docx документ.pdf презентація.pptx [--write цільовий.docx]
"""
import copy
import re
import sys
import docx
import pymupdf
from wv_common import W, ptext, pstyle, regex_sub_in_paragraph, set_paragraph_text


def plural(n, one, few, many):
    n10, n100 = n % 10, n % 100
    if n10 == 1 and n100 != 11:
        return one
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
        return few
    return many


def page_numbers(pdf):
    """Друкований номер кожної сторінки PDF (None — без номера)."""
    out = []
    for p in pdf:
        num = None
        for b in p.get_text("blocks"):
            if b[3] < 60 and b[4].strip().isdigit():
                num = int(b[4].strip())
        out.append(num)
    return out


def find_page(pdf, nums, heading, start=0):
    for i in range(start, len(pdf)):
        lines = [l.strip() for l in pdf[i].get_text().splitlines() if l.strip()]
        if heading in lines[:3]:
            return i
    raise SystemExit(f"у PDF не знайдено сторінку з «{heading}»")


def collect(docpath, pdfpath, pptxpath):
    d = docx.Document(docpath)
    ps = list(d.element.body.iter(W("p")))
    caps_f = [ptext(p) for p in ps if re.match(r"Рисунок [А-Я0-9]+\.\d+ –", ptext(p))]
    caps_t = [ptext(p) for p in ps if re.match(r"Таблиця [А-Я0-9]+\.\d+ –", ptext(p))]
    main = lambda caps: sum(1 for c in caps if re.match(r"\S+ \d+\.", c))
    apps = [p for p in ps if pstyle(p) == "af2" and ptext(p).startswith("Додаток")]
    body = list(d.element.body.iterchildren())
    i_bib = next(i for i, p in enumerate(body) if p.tag == W("p") and pstyle(p) == "1" and ptext(p).strip() == "ПЕРЕЛІК ДЖЕРЕЛ")
    i_app = next(i for i, p in enumerate(body) if p.tag == W("p") and pstyle(p) == "1" and ptext(p).strip() == "ДОДАТКИ")
    refs = [p for p in body[i_bib + 1:i_app] if p.tag == W("p") and re.match(r"\d+\.?\s", ptext(p).replace("\xa0", " "))]
    pdf = pymupdf.open(pdfpath)
    nums = page_numbers(pdf)
    i_intro = find_page(pdf, nums, "ВСТУП", 6)
    i_bibp = find_page(pdf, nums, "ПЕРЕЛІК ДЖЕРЕЛ", i_intro)
    slides = None
    if pptxpath:
        import zipfile
        slides = sum(1 for n in zipfile.ZipFile(pptxpath).namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n))
    return d, dict(
        pages=max(n for n in nums if n), main_pages=nums[i_bibp - 1] - nums[i_intro] + 1,
        fig=len(caps_f), tab=len(caps_t), fig_main=main(caps_f), tab_main=main(caps_t),
        apps=len(apps), refs=len(refs), slides=slides)


def write(d, c, dst):
    log = []
    for p in d.element.body.iter(W("p")):
        t = ptext(p)
        if re.search(r"С\.\s\d+,\sрис\.\s–\s\d+", t):
            n = regex_sub_in_paragraph(p, r"С\.\s\d+,\sрис\.\s–\s\d+,\sтабл\.\s–\s\d+,\sкресл\.\s–\s\d+,\sдодат\.\s–\s\d+,\sбібліогр\.\s–\s\d+",
                                       lambda m: f"С. {c['pages']}, рис. – {c['fig']}, табл. – {c['tab']}, кресл. – "
                                                 f"{c['slides']}, додат. – {c['apps']}, бібліогр. – {c['refs']}")
            log.append(f"анотація: {n}")
        if re.search(r"P\.\s\d+,\sfig\.\s–\s\d+", t):
            n = regex_sub_in_paragraph(p, r"P\.\s\d+,\sfig\.\s–\s\d+,\stables\s–\s\d+,\sposters\s–\s\d+,\sannexes\s–\s\d+,\sref\.\s–\s\d+",
                                       lambda m: f"P. {c['pages']}, fig. – {c['fig']}, tables – {c['tab']}, posters – "
                                                 f"{c['slides']}, annexes – {c['apps']}, ref. – {c['refs']}")
            log.append(f"annotation: {n}")
        if t.startswith("Структура й обсяг кваліфікаційної роботи."):
            new = ("Структура й обсяг кваліфікаційної роботи. Кваліфікаційна робота складається зі вступу, чотирьох "
                   f"розділів, висновків, переліку джерел з {c['refs']} "
                   f"{plural(c['refs'], 'найменування', 'найменувань', 'найменувань')} та {c['apps']} "
                   f"{plural(c['apps'], 'додатка', 'додатків', 'додатків')}. Загальний обсяг кваліфікаційної роботи "
                   f"складає {c['pages']} {plural(c['pages'], 'сторінку', 'сторінки', 'сторінок')}, з них "
                   f"{c['main_pages']} {plural(c['main_pages'], 'сторінка', 'сторінки', 'сторінок')} основного тексту, "
                   f"який містить {c['fig_main']} {plural(c['fig_main'], 'рисунок', 'рисунки', 'рисунків')} та "
                   f"{c['tab_main']} {plural(c['tab_main'], 'таблицю', 'таблиці', 'таблиць')}.")
            if t != new:
                # вступне словосполучення лишається напівжирним (як «Актуальність теми.»), решта — звичайним
                lead = "Структура й обсяг кваліфікаційної роботи."
                set_paragraph_text(p, new[len(lead):])
                r0 = p.find(W("r"))
                rb = copy.deepcopy(r0)
                rpr = rb.find(W("rPr"))
                if rpr is None:
                    rpr = rb.makeelement(W("rPr"), {}); rb.insert(0, rpr)
                if rpr.find(W("b")) is None:
                    rpr.append(rpr.makeelement(W("b"), {}))
                rb.find(W("t")).text = lead
                r0.addprevious(rb)
                rpr0 = r0.find(W("rPr"))
                if rpr0 is not None and rpr0.find(W("b")) is not None:
                    rpr0.remove(rpr0.find(W("b")))
                log.append("вступ: «Структура й обсяг» оновлено")
    d.save(dst)
    return log


if __name__ == "__main__":
    doc, pdf, pptx = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else None
    d, c = collect(doc, pdf, pptx)
    print(c)
    if "--write" in sys.argv:
        target = sys.argv[sys.argv.index("--write") + 1]      # документ, у який записати (може бути інший)
        print("\n".join(write(docx.Document(target), c, target)))

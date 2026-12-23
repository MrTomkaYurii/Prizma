"""«Відомості про роботу, необхідні для внесення її в репозиторій» — за зразком кафедри.

Береться зразок `Biblio_SNm-61_Stashuk_I_I.docx` (оформлення, підписи полів), поля заповнюються з
`diploma/src/meta.yaml` і з готової записки: анотації й ключові слова, зміст (з номерами сторінок), перелік джерел.
Бібліографічний опис — точно за шаблоном скрипта кафедри `generate author link.py`.

    python diploma/src/tools/repo_card.py зразок.docx записка.docx auto вихід.docx

Записка — **електронна версія** (`…_електронна_кольорові.docx` після make_versions.py), не Word автора: лише в ній
зміст має сторінки за PDF (tocfix.py), а джерела — порядок за першою згадкою (fix_text.py). `auto` — обсяг
береться з анотації («// С. 142»), разом із додатками; можна передати число явно.
"""
import copy
import re
import sys
from pathlib import Path

import docx
import yaml
from docx.oxml.ns import qn

W = lambda t: qn("w:" + t)
ROOT = Path(__file__).resolve().parents[1]


def ptext(p):
    return "".join(t.text or "" for t in p.iter(W("t")))


def pstyle(p):
    ppr = p.find(W("pPr"))
    s = ppr.find(W("pStyle")) if ppr is not None else None
    return s.get(W("val")) if s is not None else ""


def initials(full):
    """«Фриз Михайло Євгенович» → («Фриз», «М. Є.»)."""
    last, first, patr = full.split()
    return last, f"{first[0]}. {patr[0]}."


def from_thesis(path):
    d = docx.Document(path)
    ps = list(d.element.body.iter(W("p")))
    txt = [ptext(p) for p in ps]
    i_ua = next(i for i, p in enumerate(ps) if pstyle(p) == "af1" and txt[i].strip().lower() == "анотація")
    i_en = next(i for i, p in enumerate(ps) if pstyle(p) == "af1" and txt[i].strip().lower() == "annotation")
    i_end = next(i for i in range(i_en + 1, len(ps)) if pstyle(ps[i]) == "af1")
    kw_ua = next(t for t in txt[i_ua:i_en] if t.startswith("Ключові слова:"))
    kw_en = next(t for t in txt[i_en:i_end] if t.startswith("Key words:"))
    split = lambda s: [k.strip().rstrip(".") for k in s.split(":", 1)[1].split(",")]
    body = lambda a, b: [t for t in txt[a + 1:b] if t.strip() and " // " not in t
                         and not t.startswith(("Ключові слова:", "Key words:"))]
    toc = []
    for p in ps:
        instr = "".join(x.text or "" for x in p.iter(W("instrText")))
        if "PAGEREF" in instr:
            ts = [t.text or "" for t in p.iter(W("t"))]
            toc.append(("".join(ts[:-1]).strip(), ts[-1].strip()))
    body_el = list(d.element.body.iterchildren())
    i_bib = next(i for i, p in enumerate(body_el) if p.tag == W("p") and pstyle(p) == "1" and ptext(p).strip() == "ПЕРЕЛІК ДЖЕРЕЛ")
    i_app = next(i for i, p in enumerate(body_el) if p.tag == W("p") and pstyle(p) == "1" and ptext(p).strip() == "ДОДАТКИ")
    refs = [re.sub(r"^\d+\.?[\s\xa0]+", "", ptext(p)) for p in body_el[i_bib + 1:i_app]
            if p.tag == W("p") and re.match(r"\d+\.?[\s\xa0]", ptext(p))]
    title_en = next(t for t in txt[i_en:i_end] if " // " in t).split(" // ")[0].strip()
    # обсяг — з бібліографічного рядка анотації («// С. 142, рис. …»), який counts.py рахує за PDF
    m = re.search(r"// С\.\s*(\d+)", next(t for t in txt[i_ua:i_en] if " // " in t))
    return dict(kw=list(zip(split(kw_ua), split(kw_en))), ann_ua=body(i_ua, i_en), ann_en=body(i_en, i_end),
                toc=toc, refs=refs, title_en=title_en, pages=m.group(1) if m else None)


def set_value(p, value):
    """Абзац «Підпис поля * значення»: лишити підчеркнуті напівжирні runs підпису, решту замінити значенням."""
    runs = p.findall(W("r"))
    keep = 0
    for i, r in enumerate(runs):
        rpr = r.find(W("rPr"))
        if rpr is not None and rpr.find(W("u")) is not None:
            keep = i + 1
    for r in runs[keep:]:
        p.remove(r)
    for el in p.findall(W("bookmarkStart")) + p.findall(W("bookmarkEnd")):
        p.remove(el)
    add_run(p, " " + value, base=runs[keep] if keep < len(runs) else None)


def add_run(p, text, base=None):
    r = p.makeelement(W("r"), {})
    rpr = r.makeelement(W("rPr"), {})
    f = rpr.makeelement(W("rFonts"), {W("ascii"): "Times New Roman", W("hAnsi"): "Times New Roman", W("cs"): "Times New Roman"})
    rpr.append(f)
    for tag in ("sz", "szCs"):
        rpr.append(rpr.makeelement(W(tag), {W("val"): "28"}))
    r.append(rpr)
    parts = text.split("\t")
    for i, part in enumerate(parts):
        if i:
            r.append(r.makeelement(W("tab"), {}))
        t = r.makeelement(W("t"), {})
        t.text = part
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        r.append(t)
    p.append(r)


def clone_lines(model, lines, after=None):
    """Замінити блок абзаців-зразків рядками: копії `model` з новим текстом, вставлені після `after`."""
    anchor = after if after is not None else model.getprevious()
    out = []
    for line in lines:
        p = copy.deepcopy(model)
        for ch in list(p):
            if ch.tag != W("pPr"):
                p.remove(ch)
        add_run(p, line)
        anchor.addnext(p)
        anchor = p
        out.append(p)
    return out


def main(sample, thesis, pages, dst):
    meta = yaml.safe_load(open(ROOT / "meta.yaml", encoding="utf-8"))
    th = from_thesis(thesis)
    if pages == "auto":
        pages = th["pages"]
        assert pages, "у анотації записки не знайдено «// С. N» — передайте число сторінок явно"
    d = docx.Document(sample)
    ps = d.paragraphs
    P = {i: p._p for i, p in enumerate(ps)}
    st = meta["student"]["full"]
    last, ini = initials(st)
    s_last, s_ini = initials(meta["supervisor"]["full"])
    year = meta["city_year"].split(",")[-1].strip()
    # бібліографічний опис — як друкує скрипт кафедри generate author link.py
    biblio = (f"{last} {ini} {meta['topic']} : кваліфікаційна робота на здобуття освітнього рівня магістра : "
              f"F3 - комп’ютерні науки / наук. кер. {s_ini} {s_last}. Тернопіль : "
              f"Тернопільський національний технічний університет імені Івана Пулюя, {year}. {pages} с.")
    set_value(P[0], meta["topic"])
    set_value(P[2], th["title_en"])
    set_value(P[4], st)
    for r in P[5].findall(W("r")):
        P[5].remove(r)
    add_run(P[5], " " * 37 + "Tomka Yurii Yaroslavovych")
    set_value(P[7], "ТНТУ ім. І. Пулюя, Факультет комп’ютерно-інформаційних систем і програмної інженерії, "
                    "Кафедра комп’ютерних наук, м. Тернопіль, Україна")
    set_value(P[9], meta["supervisor"]["full"])
    set_value(P[11], f"(Рецензент) {meta['reviewer']}")
    set_value(P[13], f"(Захист) {meta['defense']}")
    set_value(P[15], f"(2 тижні до захисту) {meta['repo_submit']}")
    set_value(P[17], "ТНТУ ім. І.Пулюя, ФІС, м. Тернопіль, Україна")
    set_value(P[19], f"© {st}, {year}")
    for r in P[22].findall(W("r")):
        P[22].remove(r)
    add_run(P[22], biblio)
    # ключові слова: рядки «укр англ»
    clone_lines(P[27], [f"{u} {e}" for u, e in th["kw"]], after=P[26])
    for i in range(27, 33):
        P[i].getparent().remove(P[i])
    set_value(P[34], "004.85:004.912")
    clone_lines(P[37], th["ann_ua"], after=P[36])
    for i in range(37, 41):
        P[i].getparent().remove(P[i])
    clone_lines(P[42], th["ann_en"], after=P[41])
    for i in range(42, 46):
        P[i].getparent().remove(P[i])
    # зміст: «заголовок<TAB>сторінка» з крапковим заповнювачем, як у зразку
    model = P[48]
    toc = clone_lines(model, [f"{t}\t{n}" for t, n in th["toc"]], after=P[47])
    for p in toc:
        ppr = p.find(W("pPr"))
        tabs = ppr.find(W("tabs"))
        for tab in list(tabs):
            if tab.get(W("val")) == "left":
                tabs.remove(tab)
    for i in range(48, 81):
        if i in P and P[i].getparent() is not None and i != 80:
            P[i].getparent().remove(P[i])
    # перелік джерел — автоматична нумерація списку зразка («1.»)
    clone_lines(P[82], th["refs"], after=P[81])
    for i in range(82, 156):
        P[i].getparent().remove(P[i])
    d.save(dst)
    print(f"зміст: {len(th['toc'])} рядків, джерел: {len(th['refs'])}, ключових слів: {len(th['kw'])}")
    print(biblio)


if __name__ == "__main__":
    main(*sys.argv[1:5])

"""Збирає пояснювальну записку «ПРИЗМА» (або один її розділ) з Markdown у .docx (стилі — styles/krm_reference.docx).

Конвеєр: Markdown → (посилання на джерела, нерозривні пробіли) → pandoc → доопрацювання python-docx
(формули з нумерацією праворуч, таблиці з рамками, рисунки, списки з тире, нумерація сторінок).

Синтаксис у Markdown (diploma/src/text/<частина>/*.md, частини збираються за алфавітом назв файлів):
  [@guo2022; @nakov2021]        → [7, 8] — номери за порядком першої згадки в УСІЙ записці (ДСТУ 8302:2015),
                                  тож номери в окремо зібраному розділі збігаються з підсумковими;
  {{BIBLIOGRAPHY}}              → список використаних джерел (з sources.yaml; у режимі all додається сам);
  ::: {custom-style="Формула"}  → $$ … $$ (1.1)  — формула по центру, номер праворуч;
  ::: {custom-style="Назва таблиці"} / {custom-style="Підпис рисунка"} — підписи;
  ![](figures/ch1/x.png){width=16cm} — рисунок (шлях від теки diploma/src/);
  # РОЗДІЛ 1 | НАЗВА — «|» стає розривом рядка в заголовку розділу.

Актуальна записка (МВ ТНТУ до КРМ, текст у diploma/src/text/, частини front, intro, ch1–ch4, conclusions, appendices):
  python build_docx.py all  → diploma/src/docx/Записка.docx; стилі — styles/krm_reference.docx
  (make_reference.py --krm). У front: ::: {custom-style="Заголовок структурний"} для АНОТАЦІЯ / ANNOTATION /
  ПЕРЕЛІК … / ЗМІСТ (поза змістом) і рядок {{TOC}}; розділи — «# 1 НАЗВА», підрозділи — «## 1.1 Назва»;
  додатки — «# ДОДАТКИ», потім custom-style «Позначення додатка» (Додаток А) і «Назва додатка».
  Посилання — «[1], [2]»; «—» → «–»; нумерація сторінок від ВСТУПУ (з 5-ї), додатки без номерів.
  [[текст]] — жовте виділення (дані, яких ще немає: тема за наказом, група, теми ОП тощо).

Запуск:  python build_docx.py ch2      — один розділ (номери джерел — наскрізні; у кінці — джерела цього розділу)
         python build_docx.py all      — уся записка: вступ, розділи 1–4, висновки, список джерел, додатки
Частини (теки diploma/src/text/): intro, ch1, ch2, ch3, ch4, conclusions, appendices. Порожні теки пропускаються.
Перевірка тексту перед збиранням — check_text.py.
"""
import copy
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml
from docx.text.run import Run
from docx.text.paragraph import Paragraph
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm

HERE = Path(__file__).resolve().parent
THESIS = HERE.parent
SOURCES = HERE / "sources.yaml"
PANDOC = os.environ.get("PANDOC", str(Path(os.environ["LOCALAPPDATA"]) / "Pandoc" / "pandoc.exe"))
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
# Профілі: v3 (за замовчуванням) — актуальна записка МВ ТНТУ; v1 — повна 4-роздільна база монографії; v2 — архівна.
PROFILES = {
    "main": dict(text=THESIS / "text", ref=HERE / "styles" / "krm_reference.docx", out=THESIS.parents[1] / "diploma" / "final" / "_history",
                 margins=(30, 10, 10, 10),
                 parts=["front", "intro", "ch1", "ch2", "ch3", "ch4", "conclusions", "appendices"],
                 bib_title="ПЕРЕЛІК ДЖЕРЕЛ", sep_cites=True, name="Записка", krm=True, sample=True),
    "v1": dict(text=THESIS.parents[1] / "_archive" / "monograph" / "v1_base" / "text",
               ref=HERE / "styles" / "prizma_reference.docx",
               out=THESIS.parents[1] / "_archive" / "monograph" / "v1_base" / "docx",
               margins=(30, 15, 20, 20), parts=["intro", "ch1", "ch2", "ch3", "ch4", "conclusions", "appendices"],
               bib_title="СПИСОК ВИКОРИСТАНИХ ДЖЕРЕЛ", sep_cites=False, name="Записка_монографія"),
    "v2": dict(text=THESIS.parents[1] / "_archive" / "thesis_v2" / "text",
               ref=HERE / "styles" / "krm_reference.docx",
               out=THESIS.parents[1] / "_archive" / "thesis_v2" / "docx",
               margins=(30, 10, 10, 10),
               parts=["front", "intro", "ch1", "ch2", "ch3", "ch4", "conclusions", "appendices"],
               bib_title="ПЕРЕЛІК ВИКОРИСТАНИХ ДЖЕРЕЛ", sep_cites=True, name="Записка_v2", krm=True),
    # скорочена версія до норми МВ (план diploma/src/notes/08_plan_skorochennya.md): текст у diploma/src/text_short/
    "short": dict(text=THESIS / "text_short", ref=HERE / "styles" / "krm_reference.docx", out=THESIS.parents[1] / "diploma" / "final" / "_history",
                  margins=(30, 10, 10, 10),
                  parts=["front", "intro", "ch1", "ch2", "ch3", "ch4", "conclusions", "appendices"],
                  bib_title="ПЕРЕЛІК ДЖЕРЕЛ", sep_cites=False, name="Записка_скорочена", krm=True, sample=True,
                  dyplom="1_Записка_скорочена.docx"),
    # версія з підсумковим індексом SQI-L (без поправки на подію): текст у diploma/src/text_sqil/
    "sqil": dict(text=THESIS / "text_sqil", ref=HERE / "styles" / "krm_reference.docx", out=THESIS.parents[1] / "diploma" / "final" / "_history",
                 margins=(30, 10, 10, 10),
                 parts=["front", "intro", "ch1", "ch2", "ch3", "ch4", "conclusions", "appendices"],
                 bib_title="ПЕРЕЛІК ДЖЕРЕЛ", sep_cites=False, name="Записка_SQI-L", krm=True, sample=True,
                 dyplom="1_Записка_SQI-L.docx"),
    "v3": dict(text=THESIS / "text", ref=HERE / "styles" / "krm_reference.docx", out=THESIS.parents[1] / "diploma" / "final" / "_history",
               margins=(30, 10, 10, 10),
               parts=["front", "intro", "ch1", "ch2", "ch3", "ch4", "conclusions", "appendices"],
               bib_title="ПЕРЕЛІК ДЖЕРЕЛ", sep_cites=True, name="Записка", krm=True, sample=True),
}
P = PROFILES[os.environ.get("PRIZMA_THESIS", "main")]
REF, PARTS = P["ref"], P["parts"]


def use_profile(name: str):
    global P, REF, PARTS
    P = PROFILES[name]
    REF, PARTS = P["ref"], P["parts"]
NBSP = " "


# ---------------------------------------------------------------- попередня обробка Markdown
def read_part(part: str) -> str:
    return "\n\n".join(p.read_text(encoding="utf-8") for p in sorted((P["text"] / part).glob("*.md")))


def cite_order(md: str) -> list:
    """Ключі джерел за порядком першої згадки."""
    order = []
    for m in re.finditer(r"\[(@[^\]]+)\]", md):
        for k in m.group(1).split(";"):
            k = k.strip().lstrip("@")
            if k not in order:
                order.append(k)
    return order


def cite_numbers(md: str, sources: dict, order=None):
    order = [] if order is None else list(order)

    def repl(m):
        keys = [k.strip().lstrip("@") for k in m.group(1).split(";")]
        nums = []
        for k in keys:
            if k not in sources:
                sys.exit(f"Невідоме джерело: {k}")
            if k not in order:
                order.append(k)
            nums.append(order.index(k) + 1)
        if P["sep_cites"]:  # МВ ТНТУ: «… у роботах [1], [2], [3] …»
            return ", ".join(f"[{n}]" for n in sorted(nums))
        return "[" + ", ".join(str(n) for n in sorted(nums)) + "]"

    md = re.sub(r"\[(@[^\]]+)\]", repl, md)
    return md, order


def bibliography_md(order, sources, only=None):
    """Нумерований список джерел; only — лише ці ключі (зі збереженням наскрізних номерів)."""
    out = []
    for i, k in enumerate(order, 1):
        if only is not None and k not in only:
            continue
        dot = "" if P.get("sample") else "."
        out.append(f'::: {{custom-style="Джерело"}}\n{i}{dot}{NBSP}{sources[k].strip()}\n:::\n')
    return "\n".join(out)


def typography(md: str) -> str:
    """Нерозривні пробіли: тисячі (84 401), числа з одиницями (73 %, 2022 р.), «рис. 1.1»."""
    lines, in_math = [], False
    for line in md.split("\n"):
        if P["sep_cites"]:
            # v2: однорядкова формула «$$…$$ (1.1)» не відкриває блоку; перемикає лише непарна кількість «$$»
            if line.count("$$") % 2 == 1:
                in_math = not in_math
        elif line.strip().startswith("$$"):  # v1 — без змін
            in_math = not in_math or line.strip().endswith("$$") and line.strip() != "$$"
        if P["sep_cites"] and not in_math and "$" in line:
            line = line.replace("—", "–")  # тире в рядках з вбудованими формулами
        if not in_math and "$" not in line:
            line = re.sub(r"(?<=\d) (?=\d{3}\b)", NBSP, line)
            line = re.sub(r"(?<=\d) (?=(%|р\.|рр\.|с\.|млн|тис\.|млрд|ГБ|пп\.|в\. п\.))", NBSP, line)
            line = re.sub(r"\b(рис\.|табл\.|розд\.|підрозд\.|с\.|т\.|№) (?=\d)", r"\1" + NBSP, line)
            if P["sep_cites"]:  # МВ ТНТУ: довге тире заборонене — лише «–»
                line = line.replace("—", "–")
        lines.append(line)
    return "\n".join(lines)


# ---------------------------------------------------------------- доопрацювання .docx
def style_id(doc, name):
    return doc.styles[name].style_id


def fix_formulas(doc):
    sid = style_id(doc, "Формула")
    # pandoc виносить текст після $$…$$ в окремий абзац — повертаємо номер у рядок формули
    prev = None
    for p in list(doc.paragraphs):
        if p.style.style_id == sid and re.fullmatch(r"\s*\(\d+\.\d+\)\s*", p.text) and prev is not None                 and prev.style.style_id == sid and prev._p.findall(f".//{{{M}}}oMathPara"):
            num = p.text.strip()
            r = OxmlElement("w:r"); t = OxmlElement("w:t"); t.text = num; r.append(t)
            prev._p.append(r)
            p._p.getparent().remove(p._p)
            continue
        prev = p
    for p in doc.paragraphs:
        if p.style.style_id != sid:
            continue
        el = p._p
        for omp in el.findall(f".//{{{M}}}oMathPara"):
            maths = omp.findall(f"{{{M}}}oMath")
            parent = omp.getparent()
            idx = parent.index(omp)
            parent.remove(omp)
            tab = OxmlElement("w:r"); tab.append(OxmlElement("w:tab"))
            parent.insert(idx, tab)
            for j, m in enumerate(maths):
                parent.insert(idx + 1 + j, m)
        # номер формули: перед «(N.N)» — табуляція вправо
        for r in el.findall(qn("w:r")):
            t = r.find(qn("w:t"))
            if t is not None and re.search(r"\(\d+\.\d+\)", t.text or ""):
                t.text = (t.text or "").strip()
                r.insert(list(r).index(t), OxmlElement("w:tab"))


def fix_headings(doc):
    h1 = style_id(doc, "Heading 1")
    for p in doc.paragraphs:
        if p.style.style_id != h1:
            continue
        for r in p.runs:
            if " | " in r.text:
                a, b = r.text.split(" | ", 1)
                r.text = a
                r._r.append(OxmlElement("w:br"))
                t = OxmlElement("w:t"); t.text = b
                t.set(qn("xml:space"), "preserve")
                r._r.append(t)


def fix_figures(doc):
    fig = doc.styles["Рисунок"]
    for p in doc.paragraphs:
        if p._p.findall(".//" + qn("w:drawing")):
            p.style = fig


def set_borders(tbl):
    tblPr = tbl._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), "000000")
        b.append(e)
    tblPr.append(b)
    w = tblPr.find(qn("w:tblW"))
    if w is None:
        w = OxmlElement("w:tblW"); tblPr.append(w)
    w.set(qn("w:type"), "pct"); w.set(qn("w:w"), "5000")
    jc = tblPr.find(qn("w:jc"))
    if jc is None:
        jc = OxmlElement("w:jc"); tblPr.append(jc)
    jc.set(qn("w:val"), "center")
    mar = OxmlElement("w:tblCellMar")
    for side, v in (("left", 60), ("right", 60)):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); mar.append(e)
    tblPr.append(mar)


def set_widths(tbl, total_mm=165):
    """Ширина колонок — за вмістом: пропорційно довжині найдовшого слова й середньому тексту колонки."""
    rows = [[c.text for c in r.cells] for r in tbl.rows]
    ncol = max(len(r) for r in rows)
    need = []
    for j in range(ncol):
        col = [r[j] for r in rows if j < len(r)]
        longest_word = max((len(w) for t in col for w in t.split()), default=1)
        mean_len = sum(len(t) for t in col) / max(len(col), 1)
        need.append(max(longest_word * 1.15, mean_len ** 0.75, 5 if bool(P.get("krm")) else 4))
    s = sum(need)
    widths = [Mm(total_mm * n / s) for n in need]
    tblPr = tbl._tbl.tblPr
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    grid = tbl._tbl.tblGrid
    for j, gc in enumerate(grid.findall(qn("w:gridCol"))):
        if j < ncol:
            gc.set(qn("w:w"), str(int(widths[j].twips)))
    for r in tbl.rows:
        for j, c in enumerate(r.cells):
            if j < ncol:
                c.width = widths[j]


def fix_tables(doc):
    body, head = doc.styles["Текст таблиці"], doc.styles["Заголовок таблиці"]
    for tbl in doc.tables:
        set_borders(tbl)
        set_widths(tbl, 210 - P["margins"][0] - P["margins"][1] - 2)
        for i, row in enumerate(tbl.rows):
            if i == 0:
                trPr = row._tr.get_or_add_trPr()
                h = OxmlElement("w:tblHeader"); trPr.append(h)
            cant = OxmlElement("w:cantSplit"); row._tr.get_or_add_trPr().append(cant)
            for cell in row.cells:
                tcPr = cell._tc.get_or_add_tcPr()
                va = OxmlElement("w:vAlign"); va.set(qn("w:val"), "center" if i == 0 else "top"); tcPr.append(va)
                for p in cell.paragraphs:
                    p.style = head if i == 0 else body
                    for r in p.runs:  # pandoc ставить жирний у заголовку власними розмітками
                        if i == 0:
                            r.bold = None


def fix_lists(doc):
    """Маркери списків — тире «–» (ДСТУ), нумерація — «1)»."""
    try:
        numbering = doc.part.numbering_part.element
    except Exception:
        return
    for lvl in numbering.iter(qn("w:lvl")):
        fmt = lvl.find(qn("w:numFmt"))
        txt = lvl.find(qn("w:lvlText"))
        if fmt is None or txt is None:
            continue
        ilvl = int(lvl.get(qn("w:ilvl")))
        if fmt.get(qn("w:val")) == "bullet":
            txt.set(qn("w:val"), "–")
            rpr = lvl.find(qn("w:rPr"))
            if rpr is None:
                rpr = OxmlElement("w:rPr"); lvl.append(rpr)
            for c in list(rpr):
                rpr.remove(c)
            rf = OxmlElement("w:rFonts")
            for a in ("w:ascii", "w:hAnsi", "w:cs"):
                rf.set(qn(a), "Times New Roman")
            rpr.append(rf)
        elif fmt.get(qn("w:val")) == "decimal" and ilvl == 0:
            # v1: «1)»; v2 (МВ ТНТУ): «1.» — пункт з великої літери й крапкою
            txt.set(qn("w:val"), "%1." if bool(P.get("krm")) else "%1)")
        # відступи: маркер на абзацному відступі 1,25 см
        ppr = lvl.find(qn("w:pPr"))
        if ppr is not None:
            ind = ppr.find(qn("w:ind"))
            if ind is not None:
                ind.set(qn("w:left"), str(709 + 360 * (ilvl + 1)))
                ind.set(qn("w:hanging"), "360")
                if P.get("sample") and ilvl == 0:  # зразок: маркер з абзацу 1,25 см, далі — від поля
                    ind.attrib.pop(qn("w:hanging"), None)
                    ind.set(qn("w:left"), "0")
                    ind.set(qn("w:firstLine"), "709")
                    suff = lvl.find(qn("w:suff"))
                    if suff is None:
                        suff = OxmlElement("w:suff"); txt.addprevious(suff)
                    suff.set(qn("w:val"), "space")


def page_numbers(doc):
    for sec in doc.sections:
        sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = (Mm(x) for x in P["margins"])
        if bool(P.get("krm")):
            continue  # у v2 колонтитули ставить krm_sections
        hdr = sec.header
        p = hdr.paragraphs[0] if hdr.paragraphs else hdr.add_paragraph()
        p.style = doc.styles["Normal"]
        p.paragraph_format.first_line_indent = 0
        p.alignment = 2  # праворуч
        r = p.add_run()
        for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
            if kind:
                f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), kind); r._r.append(f)
            else:
                it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = text; r._r.append(it)


# ---------------------------------------------------------------- лише v2 (МВ ТНТУ до КРМ)
def _page_field(par):
    r = par.add_run()
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), kind); r._r.append(f)
        else:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = text; r._r.append(it)


def krm_after_tables(doc):
    """Порожній рядок після кожної таблиці (МВ: «перед та після таблиці — один вільний рядок»).
    Таблиці до 25 рядків не розриваються між сторінками (рядки «тримаються з наступним»): перенесення вимагало б
    «Продовження таблиці N.M» з номерами граф, яке автоматично не поставити; довші таблиці — у додатки."""
    for tbl in doc.tables:
        if len(tbl.rows) <= 25:
            for row in tbl.rows[:-1]:
                for c in row.cells:
                    for p in c.paragraphs:
                        p.paragraph_format.keep_with_next = True
        nxt = tbl._tbl.getnext()
        p = OxmlElement("w:p")
        ppr = OxmlElement("w:pPr"); ps = OxmlElement("w:pStyle")
        ps.set(qn("w:val"), style_id(doc, "Після таблиці")); ppr.append(ps); p.append(ppr)
        tbl._tbl.addnext(p)


def highlight_todo(doc):
    """[[текст]] → «текст» з жовтим виділенням: дані, яких ще немає (тема за наказом, група, теми ОП тощо)."""
    import copy

    def paras_all():
        yield from doc.paragraphs
        for t in doc.tables:
            for row in t.rows:
                for c in row.cells:
                    yield from c.paragraphs

    for p in paras_all():
        if "[[" not in p.text:
            continue
        for r in list(p.runs):
            parts = re.split(r"(\[\[.*?\]\])", r.text)
            if len(parts) == 1:
                continue
            anchor = r._r
            for part in parts:
                if not part:
                    continue
                nr = copy.deepcopy(r._r)
                for t in nr.findall(qn("w:t")):
                    nr.remove(t)
                t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve")
                if part.startswith("[[") and part.endswith("]]"):
                    t.text = part[2:-2]
                    rpr = nr.find(qn("w:rPr"))
                    if rpr is None:
                        rpr = OxmlElement("w:rPr"); nr.insert(0, rpr)
                    hl = OxmlElement("w:highlight"); hl.set(qn("w:val"), "yellow"); rpr.append(hl)
                else:
                    t.text = part
                nr.append(t)
                anchor.addnext(nr); anchor = nr
            r._r.getparent().remove(r._r)


def krm_formula_where(doc):
    """Пояснення після формули — один абзац «де … – …, … – ….» без абзацного відступу (стиль «Пояснення формули»).
    У джерелі кожен символ лишається окремим абзацом із «;» — тут вони об'єднуються через кому
    (оформлення за вичитаною запискою 04.12.2026)."""
    sid, expl = style_id(doc, "Формула"), doc.styles["Пояснення формули"]
    paras, head, tail, prev = doc.paragraphs, None, "", None
    for p in paras:
        if prev is not None and prev.style.style_id == sid and p.text.lstrip().startswith("де "):
            head, tail = p, p.text.rstrip()
            p.style = expl
        elif head is not None and tail.endswith(";"):
            last = [x for x in head._p.iter(qn("w:t")) if x.text and x.text.strip()][-1]
            last.text = last.text.rstrip()[:-1] + ","
            space = OxmlElement("w:r"); s = OxmlElement("w:t"); s.set(qn("xml:space"), "preserve"); s.text = " "
            space.append(s); head._p.append(space)
            tail = p.text.rstrip()
            for child in list(p._p):
                if child.tag != qn("w:pPr"):
                    head._p.append(child)
            p._p.getparent().remove(p._p)
            continue
        else:
            head = None
        prev = p


def krm_toc(doc):
    """{{TOC}} → поле змісту Word (рівні 1–3); оновлюється при відкритті документа."""
    for p in doc.paragraphs:
        if p.text.strip() == "{{TOC}}":
            for r in list(p.runs):
                r._r.getparent().remove(r._r)
            r = p.add_run()
            for kind, text in (("begin", None), (None, 'TOC \\o "1-3" \\h \\z \\u'), ("separate", None),
                               (None, None), ("end", None)):
                if kind:
                    f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), kind); r._r.append(f)
                elif text:
                    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = text; r._r.append(it)
                else:
                    t = OxmlElement("w:t"); t.text = "Зміст оновлюється у Word: правою кнопкою → «Оновити поле»."
                    r._r.append(t)
    settings = doc.settings.element
    uf = OxmlElement("w:updateFields"); uf.set(qn("w:val"), "true"); settings.append(uf)


def krm_sections(doc):
    """Нумерація сторінок за МВ: титул (1) і завдання (2) — окремі бланки; анотації, перелік скорочень і зміст
    рахуються, але номер не друкується; від ВСТУПУ — номер праворуч угорі; додатки не нумеруються."""
    import copy
    body_sect = doc.element.body.sectPr
    h1 = style_id(doc, "Heading 1")

    def split_before(text):
        paras = doc.paragraphs
        for i, p in enumerate(paras):
            if i and p.style.style_id == h1 and p.text.strip().upper() == text:
                p.paragraph_format.page_break_before = False
                s = copy.deepcopy(body_sect)
                for ch in list(s):
                    if ch.tag in (qn("w:headerReference"), qn("w:footerReference"), qn("w:pgNumType")):
                        s.remove(ch)
                paras[i - 1]._p.get_or_add_pPr().append(s)
                return True
        return False

    has_intro = split_before("ВСТУП")
    has_app = split_before("ДОДАТКИ")
    secs = list(doc.sections)
    numbered = secs[1] if has_intro else secs[0]
    for k, sec in enumerate(secs):
        sec.header.is_linked_to_previous = False
        hp = sec.header.paragraphs[0]
        for r in list(hp.runs):
            r._r.getparent().remove(r._r)
        hp.style = doc.styles["Normal"]
        hp.paragraph_format.first_line_indent = 0
        hp.alignment = 2
        if P.get("sample"):
            from docx.shared import Mm
            sec.header_distance = Mm(10)
        if sec is numbered:
            _page_field(hp)
    if has_intro:  # титул і завдання — сторінки 1–2, тож анотація — сторінка 3
        pg = OxmlElement("w:pgNumType"); pg.set(qn("w:start"), "3")
        secs[0]._sectPr.append(pg)


def krm_prepend_title(out):
    """Склеює титул і завдання (diploma/src/build/_tmp/_title_task.docx з diploma/src/tools/title_task.py) з запискою.
    Розділи бланка зберігають власні поля; розрив розділу — в останньому абзаці бланка (без порожньої сторінки)."""
    import copy
    tt_path = HERE / "_tmp" / "_title_task.docx"
    if not tt_path.exists():
        print("  (титул і завдання не склеєно: немає", tt_path.name, "— запустіть diploma/src/tools/title_task.py)")
        return
    from docxcompose.composer import Composer
    th, tt = Document(out), Document(tt_path)
    s = copy.deepcopy(tt.element.body.sectPr)
    for ch in list(s):
        if ch.tag in (qn("w:headerReference"), qn("w:footerReference"), qn("w:pgNumType")):
            s.remove(ch)
    last = [el for el in tt.element.body.iterchildren() if el.tag == qn("w:p")][-1]
    ppr = last.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr"); last.insert(0, ppr)
    # якщо останній абзац бланка вже закриває розділ (зворот завдання з дзеркальними полями 10/30), його
    # властивості зберігаються; інакше розділ закривається властивостями тіла бланка
    if ppr.find(qn("w:sectPr")) is None:
        ppr.append(s)
    n_th = len(th.sections)
    c = Composer(th)
    c.insert(0, tt)
    c.save(out)
    # docxcompose переплутує частини колонтитулів, тому всі колонтитули перебудовуються наново:
    # номер сторінки — лише в розділі, що починається з ВСТУПУ; решта розділів — без номера
    d = Document(out)
    secs = list(d.sections)
    main = len(secs) - n_th + 1 if n_th >= 2 else None
    for k, sec in enumerate(secs):
        for ref in sec._sectPr.findall(qn("w:headerReference")) + sec._sectPr.findall(qn("w:footerReference")):
            sec._sectPr.remove(ref)
    for k, sec in enumerate(secs):
        for hf in (sec.header, sec.first_page_header, sec.footer, sec.first_page_footer):
            hf.is_linked_to_previous = False
        if P.get("sample") and main is not None and k >= main - 1:
            from docx.shared import Mm
            sec.header_distance = Mm(10)
        hp = sec.header.paragraphs[0]
        hp.style = d.styles["Normal"]
        hp.paragraph_format.first_line_indent = 0
        hp.alignment = 2
        if k == main:
            _page_field(hp)
    d.save(out)
    print("  + титул і завдання")


def bold_rubrics(doc):
    """Зразок кафедри: жирні рубрики вступу; «Ключові слова:» — жирним курсивом."""
    rubrics = {"Актуальність теми.": False, "Мета і задачі дослідження.": False, "Об'єкт дослідження": False,
               "Предмет дослідження": False, "Методи дослідження.": False, "Наукова новизна одержаних результатів": False,
               "Практичне значення одержаних результатів.": False, "Апробація результатів магістерської роботи.": False, "Публікації.": False,
               "Структура й обсяг кваліфікаційної роботи.": False, "Ключові слова:": True, "Key words:": True}
    inside = ""  # вступ — усі рубрики, анотації — лише ключові слова
    for p in doc.paragraphs:
        if p.style.name.startswith(("Heading 1", "Заголовок структурний")):
            inside = p.text.strip().upper()
            continue
        if inside not in ("ВСТУП", "АНОТАЦІЯ", "ANNOTATION"):
            continue
        txt = p.text.replace("’", "'")
        key = next((k for k in rubrics if txt.startswith(k)), None)
        if not key or (inside != "ВСТУП" and not rubrics[key]):
            continue
        left = len(key)
        if rubrics[key]:  # зразок: порожній рядок перед ключовими словами й після них
            p.paragraph_format.space_before = 266700
            nxt = p._p.getnext()
            if nxt is not None and nxt.tag == qn("w:p"):
                Paragraph(nxt, p._parent).paragraph_format.space_before = 266700
        for r in list(p.runs):
            if left <= 0:
                break
            if len(r.text) > left:  # розрізати фрагмент на межі рубрики
                rest = copy.deepcopy(r._r)
                r._r.addnext(rest)
                Run(rest, p).text = r.text[left:]
                r.text = r.text[:left]
            left -= len(r.text)
            r.bold = True
            if rubrics[key]:
                r.italic = True


def sample_appendices(doc):
    """Зразок кафедри: аркуш «ДОДАТКИ» — 36 пт посередині сторінки; «Додаток А» — жирним."""
    from docx.shared import Pt
    for p in doc.paragraphs:
        if p.text.strip() == "ДОДАТКИ" and p.style.name.startswith("Heading 1"):
            p.paragraph_format.space_before = Pt(250)
            for r in p.runs:
                r.font.size = Pt(36)
        elif p.style.name == "Позначення додатка":
            for r in p.runs:
                r.bold = True


def fill_toc(out):
    """Заповнює зміст одразу (як у зразку). Номери сторінок — з PDF LibreOffice; у Word поле варто оновити."""
    import re as _re, tempfile, pymupdf
    soffice = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")
    if not soffice.exists():
        return
    doc = Document(out)
    fld = next((p for p in doc.paragraphs
                if any("TOC \\o" in (e.text or "") for e in p._p.iter(qn("w:instrText")))), None)
    if fld is None:
        return
    heads, started = [], False
    for p in doc.paragraphs:
        name, t = p.style.name, " ".join(p.text.split())
        if name == "Heading 1" and t.upper() == "ВСТУП":
            started = True
        if started and name in ("Heading 1", "Heading 2") and t:
            level = 1 if name == "Heading 1" else 2
            heads.append((level, t.upper() if level == 1 else t))
            if t.upper() == "ДОДАТКИ":
                break
    entries = [(lv, t, "") for lv, t in heads]

    def write(items):
        d = Document(out)
        first = next(p for p in d.paragraphs
                     if any("TOC \\o" in (e.text or "") for e in p._p.iter(qn("w:instrText"))))
        anchor = first._p
        made = []
        for i, (lv, text, page) in enumerate(items):
            p = OxmlElement("w:p")
            anchor.addprevious(p)
            par = Paragraph(p, first._parent)
            par.style = d.styles["Normal"]
            f = par.paragraph_format
            f.first_line_indent = Mm(-7 if lv == 1 else -10)
            f.left_indent = Mm(7 if lv == 1 else 22)
            f.line_spacing, f.space_before, f.space_after = 1.5, 0, 0
            f.alignment = 0
            f.tab_stops.add_tab_stop(Mm(169), 2, 1)
            if i == 0:
                for kind in ("begin", "instr", "separate"):
                    r = par.add_run()._r
                    if kind == "instr":
                        e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve")
                        e.text = ' TOC \\o "1-2" \\h \\z \\u '
                    else:
                        e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), kind)
                    r.append(e)
            par.add_run(text + ("\t" + page if text != "ДОДАТКИ" else ""))
            made.append(par)
        e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
        made[-1].add_run()._r.append(e)
        # прибрати старе порожнє поле, зберігши можливий розрив розділу
        ppr = anchor.find(qn("w:pPr"))
        if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
            for ch in list(anchor):
                if ch is not ppr:
                    anchor.remove(ch)
        else:
            anchor.getparent().remove(anchor)
        d.save(target)

    def pages(path):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t.docx"
            src.write_bytes(Path(path).read_bytes())
            subprocess.run([str(soffice), "--headless", "--convert-to", "pdf", "--outdir", tmp, str(src)],
                           check=True, capture_output=True)
            with pymupdf.open(Path(tmp) / "t.pdf") as pdf:
                return [pg.get_text() for pg in pdf]

    original = Path(out).read_bytes()
    target = out
    write([(lv, t, "00") for lv, t, _ in entries])  # перший прохід: зміст займає своє місце
    texts = pages(out)
    norm = lambda s: _re.sub(r"[\W_]+", "", s).upper()
    start = next(i for i, t in enumerate(texts) if norm(t).lstrip("0123456789").startswith("ВСТУП"))
    found, i = [], start
    for lv, t, _ in entries:
        key = norm(t)[:30]
        while i < len(texts) and key not in norm(texts[i]):
            i += 1
        if i == len(texts):
            found.append((lv, t, "")); i = start; continue
        num = _re.match(r"\s*(\d+)\s*\n", texts[i])
        found.append((lv, t, num.group(1) if num else str(i + 1)))
    Path(out).write_bytes(original)
    write(found)
    print("  + зміст заповнено:", len(found), "рядків")


# ---------------------------------------------------------------- головна функція
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("part", help="частина (" + ", ".join(PARTS) + ") або all — уся записка")
    ap.add_argument("--out", help="шлях до .docx")
    ap.add_argument("--v1", action="store_true", help="4-роздільна база монографії (_archive/monograph/v1_base/text)")
    ap.add_argument("--v2", action="store_true", help="архівна записка v2 (_archive/thesis_v2/text)")
    ap.add_argument("--sqil", action="store_true", help="версія з індексом SQI-L (diploma/src/text_sqil)")
    ap.add_argument("--short", action="store_true", help="скорочена версія (diploma/src/text_short)")
    ap.add_argument("--v3", action="store_true", help="актуальна записка v3 за МВ ТНТУ (diploma/src/text, за замовчуванням)")
    ap.add_argument("--figures", choices=("acad", "color", "gray"), default="acad",
                    help="комплект рисунків: acad (типово), color (acad_color — для репозиторію), gray (acad_gray — для ч/б друку)")
    a = ap.parse_args()
    if a.v1:
        use_profile("v1")
    if a.v2:
        use_profile("v2")
    if a.v3:
        use_profile("v3")
    if a.sqil:
        use_profile("sqil")
    elif a.short:
        use_profile("short")
    v2 = bool(P.get("krm"))

    sources = yaml.safe_load(SOURCES.read_text(encoding="utf-8"))
    texts = {p: read_part(p) for p in PARTS}
    order = cite_order("\n\n".join(texts[p] for p in PARTS))  # наскрізна нумерація всієї записки
    if a.part == "all":
        chunks = [texts[p] for p in PARTS if p != "appendices" and texts[p]]
        if "{{BIBLIOGRAPHY}}" not in "".join(chunks):
            chunks.append(f"# {P['bib_title']}\n\n{{{{BIBLIOGRAPHY}}}}")
        if texts["appendices"]:
            chunks.append(texts["appendices"])
        md, used = "\n\n".join(chunks), None
    else:
        if a.part not in texts or not texts[a.part]:
            sys.exit(f"Порожня або невідома частина: {a.part} (теки: {', '.join(PARTS)})")
        md = texts[a.part]
        used = set(cite_order(md))
        if used and "{{BIBLIOGRAPHY}}" not in md:
            md += "\n\n# Джерела розділу (номери — за єдиним списком)\n\n{{BIBLIOGRAPHY}}"
    md, order = cite_numbers(md, sources, order)
    md = typography(md)
    md = md.replace("{{BIBLIOGRAPHY}}", bibliography_md(order, sources, used))
    if a.figures in ("color", "gray"):
        md = md.replace("figures/acad/", f"figures/acad_{a.figures}/")

    name = P["name"] if a.part == "all" else (a.part + (("_" + P["name"].split("_")[-1]) if v2 else ""))
    tmp_md = HERE / "_tmp" / f"{name}.md"
    tmp_md.parent.mkdir(exist_ok=True)
    tmp_md.write_text(md, encoding="utf-8")
    out = Path(a.out) if a.out else P["out"] / f"{name}.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = HERE / "_tmp" / f"{name}_raw.docx"
    cmd = [PANDOC, str(tmp_md), "-f", "markdown+pipe_tables+grid_tables+tex_math_dollars+fenced_divs-implicit_figures",
           "-t", "docx", "--reference-doc", str(REF), "--resource-path", str(THESIS),
           "--syntax-highlighting=none", "-o", str(raw)]
    subprocess.run(cmd, check=True)

    doc = Document(raw)
    fix_headings(doc)
    fix_formulas(doc)
    fix_figures(doc)
    fix_tables(doc)
    fix_lists(doc)
    if v2:
        krm_after_tables(doc)
        krm_formula_where(doc)
        krm_toc(doc)
        krm_sections(doc)
    if P.get("sample"):
        bold_rubrics(doc)
        sample_appendices(doc)
    page_numbers(doc)
    highlight_todo(doc)
    doc.save(out)
    if v2 and a.part == "all":
        krm_prepend_title(out)
        if P.get("sample"):
            fill_toc(out)
    if P.get("sample") and a.part == "all" and not a.out:
        top = THESIS.parents[1] / "diploma" / "final"
        if top.is_dir():
            try:
                (top / P.get("dyplom", "1_Записка.docx")).write_bytes(out.read_bytes())
                print("  + копія: diploma/final/" + P.get("dyplom", "1_Записка.docx"))
            except PermissionError:
                print("  ! diploma/final/1_Записка.docx відкрито у Word — копію не оновлено")
    n = len(order) if used is None else len(used)
    print(f"OK: {out}  (джерел: {n})")


if __name__ == "__main__":
    main()

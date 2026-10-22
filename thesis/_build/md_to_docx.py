"""Markdown з формулами LaTeX → .docx з рівняннями Word (OMML) за ДСТУ 8302:2015 / вимогами ТНТУ.

    python thesis/_build/md_to_docx.py thesis/chapters/2_design/2_math_model_sqi_e_full.md

Як працює:
  1) pandoc (pypandoc_binary) перетворює $$…$$ на рівняння Word, таблиці й заголовки — на стилі Word;
  2) python-docx: Times New Roman 14, інтервал 1,5, абзацний відступ 1,25 см, вирівнювання за шириною,
     поля 30/15/20/20 мм; таблиці — 12 пт, одинарний інтервал, рамки;
  3) нумеровані формули: у Markdown після $$…$$ окремим рядком іде «(N)» — такі пари перетворюються на таблицю
     без рамок «формула по центру | номер праворуч».
Обмеження pandoc: не підтримує \\tag і \\S у формулах — номер пишемо окремим рядком, «§» — текстом.
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

import pypandoc
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

FONT = "Times New Roman"
EQ_NO = re.compile(r"^\((\d+[а-яa-z]?)\)$")


def set_font(style, size, bold=None):
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts"); rpr.append(rfonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(a), FONT)


def borders(table, show: bool):
    tblPr = table._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single" if show else "nil")
        if show:
            e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "000000")
        b.append(e)
    tblPr.append(b)


def number_equations(doc: Document, text_width_cm: float):
    body = doc.element.body
    paras = list(doc.paragraphs)
    n = 0
    for i in range(1, len(paras)):
        p, prev = paras[i], paras[i - 1]
        m = EQ_NO.match(p.text.strip())
        if not m or prev._p.find(qn("m:oMathPara")) is None:
            continue
        tbl = doc.add_table(rows=1, cols=2)
        borders(tbl, False)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        w_eq, w_no = text_width_cm - 1.6, 1.6
        for cell, w in zip(tbl.rows[0].cells, (w_eq, w_no)):
            cell.width = Cm(w)
        c_eq, c_no = tbl.rows[0].cells
        c_eq.paragraphs[0]._p.getparent().replace(c_eq.paragraphs[0]._p, copy.deepcopy(prev._p))
        c_no.paragraphs[0].text = f"({m.group(1)})"
        for c in (c_eq, c_no):
            tcPr = c._tc.get_or_add_tcPr()
            va = OxmlElement("w:vAlign"); va.set(qn("w:val"), "center"); tcPr.append(va)
            for par in c.paragraphs:
                par.paragraph_format.first_line_indent = Cm(0)
                par.paragraph_format.space_after = Pt(0)
        c_no.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
        prev._p.addprevious(tbl._tbl)
        body.remove(prev._p)
        body.remove(p._p)
        n += 1
    return n


def main(src: str):
    src = Path(src)
    out = src.with_suffix(".docx")
    pypandoc.convert_file(str(src), "docx", outputfile=str(out),
                          extra_args=["--from=markdown+tex_math_dollars+pipe_tables+implicit_figures+link_attributes",
                                      "--wrap=none", f"--resource-path={src.parent}"])
    doc = Document(str(out))
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Mm(30), Mm(15), Mm(20), Mm(20)
    text_w = 21.0 - 3.0 - 1.5

    st = doc.styles
    for name in ("Normal", "Body Text", "First Paragraph", "Compact"):
        if name in [s.name for s in st]:
            s = st[name]; set_font(s, 14)
            pf = s.paragraph_format
            pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            pf.space_before, pf.space_after = Pt(0), Pt(0)
            pf.first_line_indent = Cm(1.25)
            pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for name, size in (("Title", 16), ("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 14)):
        if name in [s.name for s in st]:
            s = st[name]; set_font(s, size, bold=True)
            pf = s.paragraph_format
            pf.space_before, pf.space_after = Pt(12), Pt(6)
            pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            pf.first_line_indent = Cm(0) if name == "Heading 1" else Cm(1.25)
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER if name == "Heading 1" else WD_ALIGN_PARAGRAPH.LEFT
            pf.keep_with_next = True

    n_eq = number_equations(doc, text_w)

    for t in doc.tables:
        if t._tbl.tblPr.find(qn("w:tblBorders")) is not None and len(t.columns) == 2 and \
                re.fullmatch(r"\(\d+[а-яa-z]?\)", t.rows[0].cells[-1].text.strip() or "x"):
            continue  # таблиці формул
        borders(t, True)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for row in t.rows:
            for cell in row.cells:
                for par in cell.paragraphs:
                    par.paragraph_format.first_line_indent = Cm(0)
                    par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                    par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    for r in par.runs:
                        r.font.size = Pt(12); r.font.name = FONT
    # списки й абзаци без явного стилю — той самий шрифт
    for par in doc.paragraphs:
        for r in par.runs:
            r.font.name = FONT
            r.font.color.rgb = RGBColor(0, 0, 0)
    doc.save(str(out))
    print(f"Готово: {out} · нумерованих формул: {n_eq} · таблиць: {len(doc.tables)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])

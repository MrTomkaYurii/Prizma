"""Створює шаблон стилів пояснювальної записки (і згодом монографії) «ПРИЗМА» (styles/prizma_reference.docx).

Шаблон використовує pandoc (--reference-doc): усі стилі тексту, заголовків, таблиць, рисунків,
формул і коду беруться звідси. Стилі можна змінювати вручну у Word (панель «Стилі») —
після цього достатньо перезібрати розділи командою build_docx.py; цей скрипт запускати
повторно лише тоді, коли потрібно повернути стилі до початкових значень.

Запуск:  python make_reference.py [--line 1.0] [--size 14]
"""
import argparse
import copy
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt, Mm, Cm, RGBColor

HERE = Path(__file__).resolve().parent
BASE = HERE / "styles" / "pandoc_default_reference.docx"
OUT = HERE / "styles" / "prizma_reference.docx"

FONT = "Times New Roman"
MONO = "Consolas"
# Поля сторінки (мм): ліве 30, праве 15, верхнє 20, нижнє 20.
MARGINS = dict(left=30, right=15, top=20, bottom=20)
TEXT_WIDTH_MM = 210 - MARGINS["left"] - MARGINS["right"]


def set_fonts(rpr_owner, name):
    """Задає шрифт для всіх класів символів (латиниця, кирилиця, складні писемності)."""
    rpr = rpr_owner.get_or_add_rPr() if hasattr(rpr_owner, "get_or_add_rPr") else rpr_owner
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in list(rfonts.attrib):
        if attr.endswith("Theme"):
            del rfonts.attrib[attr]
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(a), name)


def get_style(doc, name, kind=WD_STYLE_TYPE.PARAGRAPH, base=None):
    try:
        st = doc.styles[name]
    except KeyError:
        st = doc.styles.add_style(name, kind)
        st.quick_style = True
    if base is not None:
        st.base_style = doc.styles[base]
    return st


def para_style(doc, name, *, size, line, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
               indent_cm=1.25, before=0, after=0, keep_next=False, caps=False, base="Normal",
               page_break=False, font=FONT, left_cm=None):
    st = get_style(doc, name, base=base if name != "Normal" else None)
    f = st.font
    f.name, f.size, f.bold, f.italic, f.all_caps = font, Pt(size), bold, italic, caps
    f.color.rgb = RGBColor(0, 0, 0)
    set_fonts(st.element, font)
    pf = st.paragraph_format
    pf.alignment = align
    pf.first_line_indent = Cm(indent_cm) if indent_cm else Cm(0)
    pf.left_indent = Cm(left_cm) if left_cm is not None else Cm(0)
    pf.right_indent = Cm(0)
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = line
    pf.keep_with_next = keep_next
    pf.page_break_before = page_break
    pf.widow_control = True
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--line", type=float, default=1.5, help="міжрядковий інтервал основного тексту")
    ap.add_argument("--size", type=float, default=14, help="кегль основного тексту, пт")
    ap.add_argument("--krm", action="store_true",
                    help="шаблон записки v2 за МВ ТНТУ до КРМ (styles/krm_reference.docx)")
    a = ap.parse_args()
    if a.krm:
        return main_krm(a)

    doc = Document(BASE)

    # Значення за замовчуванням для всього документа
    defaults = doc.styles.element.find(qn("w:docDefaults"))
    rpr_default = defaults.find(qn("w:rPrDefault")).find(qn("w:rPr"))
    set_fonts(rpr_default, FONT)
    for tag in ("w:sz", "w:szCs"):
        el = rpr_default.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rpr_default.append(el)
        el.set(qn("w:val"), str(int(a.size * 2)))
    lang = rpr_default.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr_default.append(lang)
    lang.set(qn("w:val"), "uk-UA")
    lang.set(qn("w:eastAsia"), "uk-UA")

    S, L = a.size, a.line
    J, C, LFT = WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT

    # --- Основний текст ---
    para_style(doc, "Normal", size=S, line=L)
    for nm in ("Body Text", "First Paragraph"):
        para_style(doc, nm, size=S, line=L)
    para_style(doc, "Compact", size=S, line=L)                       # пункти списків
    para_style(doc, "Block Text", size=S, line=L, italic=True, left_cm=1.25, indent_cm=0)

    # --- Заголовки ---
    para_style(doc, "Title", size=S, line=L, bold=True, align=C, indent_cm=0, after=12, caps=True)
    para_style(doc, "Heading 1", size=S, line=L, bold=True, align=C, indent_cm=0, after=18,
               keep_next=True, caps=True, page_break=True)
    para_style(doc, "Heading 2", size=S, line=L, bold=True, align=LFT, before=12, after=6, keep_next=True)
    para_style(doc, "Heading 3", size=S, line=L, bold=True, align=LFT, before=6, after=6, keep_next=True)
    para_style(doc, "Heading 4", size=S, line=L, bold=True, italic=True, align=LFT, before=6, after=3,
               keep_next=True)
    for i in range(1, 5):
        doc.styles[f"Heading {i}"].element.get_or_add_pPr()
        # рівень структури — щоб заголовки потрапляли до автоматичного змісту
        ppr = doc.styles[f"Heading {i}"].element.pPr
        ol = ppr.find(qn("w:outlineLvl"))
        if ol is None:
            ol = OxmlElement("w:outlineLvl"); ppr.append(ol)
        ol.set(qn("w:val"), str(i - 1))

    # --- Рисунки й таблиці ---
    para_style(doc, "Рисунок", size=S, line=1.0, align=C, indent_cm=0, before=6, after=0, keep_next=True)
    para_style(doc, "Підпис рисунка", size=S, line=L, align=C, indent_cm=0, before=6, after=12)
    para_style(doc, "Назва таблиці", size=S, line=L, align=LFT, indent_cm=0, before=12, after=6, keep_next=True)
    para_style(doc, "Продовження таблиці", size=S, line=L, align=WD_ALIGN_PARAGRAPH.RIGHT, indent_cm=0,
               before=6, after=6, keep_next=True)
    para_style(doc, "Текст таблиці", size=S - 2, line=1.0, align=LFT, indent_cm=0)
    para_style(doc, "Заголовок таблиці", size=S - 2, line=1.0, align=C, indent_cm=0, bold=True)
    para_style(doc, "Примітка", size=S - 2, line=1.0, align=J, indent_cm=0, before=3, after=6)
    # стилі pandoc для підписів (на випадок вбудованих підписів)
    para_style(doc, "Image Caption", size=S, line=L, align=C, indent_cm=0, before=6, after=12)
    para_style(doc, "Table Caption", size=S, line=L, align=LFT, indent_cm=0, before=12, after=6, keep_next=True)
    para_style(doc, "Captioned Figure", size=S, line=1.0, align=C, indent_cm=0, keep_next=True)
    para_style(doc, "Figure", size=S, line=1.0, align=C, indent_cm=0, keep_next=True)

    # --- Формули ---
    st = para_style(doc, "Формула", size=S, line=1.0, align=LFT, indent_cm=0, before=6, after=6)
    tw = Mm(TEXT_WIDTH_MM)
    st.paragraph_format.tab_stops.add_tab_stop(int(tw / 2), WD_TAB_ALIGNMENT.CENTER)
    st.paragraph_format.tab_stops.add_tab_stop(tw, WD_TAB_ALIGNMENT.RIGHT)
    para_style(doc, "Пояснення формули", size=S, line=L, align=J, indent_cm=0)

    # --- Код ---
    code = para_style(doc, "Source Code", size=S - 3, line=1.0, align=LFT, indent_cm=0, before=6, after=6,
                      font=MONO)
    ppr = code.element.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "4"); b.set(qn("w:space"), "4"); b.set(qn("w:color"), "000000")
        bdr.append(b)
    ppr.append(bdr)
    vc = get_style(doc, "Verbatim Char", WD_STYLE_TYPE.CHARACTER)
    vc.font.name, vc.font.size = MONO, Pt(S - 3)
    set_fonts(vc.element, MONO)
    para_style(doc, "Назва лістингу", size=S, line=L, align=LFT, indent_cm=0, before=12, after=3, keep_next=True)

    # --- Список джерел ---
    para_style(doc, "Джерело", size=S, line=L, align=LFT, indent_cm=1.25)

    # --- Гіперпосилання: чорні, без підкреслення (друк) ---
    try:
        hl = doc.styles["Hyperlink"]
        hl.font.color.rgb = RGBColor(0, 0, 0)
        hl.font.underline = False
    except KeyError:
        pass

    # --- Поля сторінки, формат A4 ---
    for sec in doc.sections:
        sec.page_width, sec.page_height = Mm(210), Mm(297)
        sec.left_margin, sec.right_margin = Mm(MARGINS["left"]), Mm(MARGINS["right"])
        sec.top_margin, sec.bottom_margin = Mm(MARGINS["top"]), Mm(MARGINS["bottom"])
        sec.header_distance = Mm(10)

    doc.save(OUT)
    print("Шаблон стилів збережено:", OUT)


def main_krm(a):
    """Шаблон записки v2 — методичні вказівки до КРМ, спец. 122, ТНТУ (2024), і шаблон кафедри:
    поля 30/10/10/10 мм; TNR 14, 1,5, абзац 1,25 см; розділ — великими по центру; підрозділ і пункт — жирним
    з абзацного відступу; порожній рядок (21 пт) навколо заголовків, рисунків, таблиць і формул;
    «Таблиця 1.1 – …» зліва з абзацного відступу; вміст таблиць — TNR 12, інтервал 1; лістинги — Courier 12."""
    doc = Document(BASE)
    defaults = doc.styles.element.find(qn("w:docDefaults"))
    rpr_default = defaults.find(qn("w:rPrDefault")).find(qn("w:rPr"))
    set_fonts(rpr_default, FONT)
    for tag in ("w:sz", "w:szCs"):
        el = rpr_default.find(qn(tag))
        if el is None:
            el = OxmlElement(tag); rpr_default.append(el)
        el.set(qn("w:val"), str(int(a.size * 2)))
    lang = rpr_default.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang"); rpr_default.append(lang)
    lang.set(qn("w:val"), "uk-UA"); lang.set(qn("w:eastAsia"), "uk-UA")

    S, L = a.size, a.line
    E = S * L  # один порожній рядок, пт
    J, C, LFT, R = (WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT,
                    WD_ALIGN_PARAGRAPH.RIGHT)
    margins = dict(left=30, right=10, top=10, bottom=10)
    tw = Mm(210 - margins["left"] - margins["right"])

    for nm in ("Normal", "Body Text", "First Paragraph", "Compact"):
        para_style(doc, nm, size=S, line=L)
    para_style(doc, "Block Text", size=S, line=L, italic=True, left_cm=1.25, indent_cm=0)  # цитати

    # заголовки: розділи й структурні елементи — великими, по центру, з нової сторінки
    para_style(doc, "Title", size=S, line=L, bold=True, align=C, indent_cm=0, after=E, caps=True)
    para_style(doc, "Heading 1", size=S, line=L, bold=True, align=C, indent_cm=0, after=E,
               keep_next=True, caps=True, page_break=True)
    para_style(doc, "Heading 2", size=S, line=L, bold=True, align=J, indent_cm=1.25, before=E, after=E,
               keep_next=True)
    para_style(doc, "Heading 3", size=S, line=L, bold=True, align=J, indent_cm=1.25, before=E, after=E,
               keep_next=True)
    para_style(doc, "Heading 4", size=S, line=L, bold=True, align=J, indent_cm=1.25, before=E, after=0,
               keep_next=True)
    for i in range(1, 5):
        ppr = doc.styles[f"Heading {i}"].element.get_or_add_pPr()
        ol = ppr.find(qn("w:outlineLvl"))
        if ol is None:
            ol = OxmlElement("w:outlineLvl"); ppr.append(ol)
        ol.set(qn("w:val"), str(i - 1))
    # структурні елементи поза змістом (АНОТАЦІЯ, ANNOTATION, ПЕРЕЛІК УМОВНИХ ПОЗНАЧЕНЬ, ЗМІСТ)
    para_style(doc, "Заголовок структурний", size=S, line=L, bold=True, align=C, indent_cm=0, after=E,
               keep_next=True, caps=True, page_break=True)
    # додатки: «Додаток А» праворуч з нової сторінки, назва — по центру
    para_style(doc, "Позначення додатка", size=S, line=L, align=R, indent_cm=0, keep_next=True, page_break=True)
    para_style(doc, "Назва додатка", size=S, line=L, bold=True, align=C, indent_cm=0, before=E, after=E,
               keep_next=True)

    # рисунки й таблиці
    para_style(doc, "Рисунок", size=S, line=1.0, align=C, indent_cm=0, before=E, after=0, keep_next=True)
    para_style(doc, "Підпис рисунка", size=S, line=L, align=C, indent_cm=0, before=0, after=E)
    para_style(doc, "Назва таблиці", size=S, line=L, align=J, indent_cm=1.25, before=E, after=0, keep_next=True)
    para_style(doc, "Продовження таблиці", size=S, line=L, align=R, indent_cm=0, keep_next=True)
    para_style(doc, "Текст таблиці", size=12, line=1.0, align=LFT, indent_cm=0)
    para_style(doc, "Заголовок таблиці", size=12, line=1.0, align=C, indent_cm=0, bold=True)
    para_style(doc, "Після таблиці", size=S, line=L, indent_cm=0)
    para_style(doc, "Примітка", size=12, line=1.0, align=J, indent_cm=0, after=E)
    para_style(doc, "Image Caption", size=S, line=L, align=C, indent_cm=0, after=E)
    para_style(doc, "Table Caption", size=S, line=L, align=J, indent_cm=1.25, before=E, keep_next=True)
    para_style(doc, "Captioned Figure", size=S, line=1.0, align=C, indent_cm=0, keep_next=True)
    para_style(doc, "Figure", size=S, line=1.0, align=C, indent_cm=0, keep_next=True)

    # формули: по центру, номер праворуч, порожній рядок до й після; «де» — без абзацу
    st = para_style(doc, "Формула", size=S, line=1.0, align=LFT, indent_cm=0, before=E, after=E)
    st.paragraph_format.tab_stops.add_tab_stop(int(tw / 2), WD_TAB_ALIGNMENT.CENTER)
    st.paragraph_format.tab_stops.add_tab_stop(tw, WD_TAB_ALIGNMENT.RIGHT)
    para_style(doc, "Пояснення формули", size=S, line=L, align=J, indent_cm=0)

    # лістинги: Courier 12, інтервал 1, без відступу й рамки
    mono = "Courier New"
    para_style(doc, "Source Code", size=12, line=1.0, align=LFT, indent_cm=0, before=0, after=E, font=mono)
    vc = get_style(doc, "Verbatim Char", WD_STYLE_TYPE.CHARACTER)
    vc.font.name, vc.font.size = mono, Pt(12)
    set_fonts(vc.element, mono)
    para_style(doc, "Назва лістингу", size=S, line=L, align=J, indent_cm=1.25, before=E, keep_next=True)

    para_style(doc, "Джерело", size=S, line=L, align=J, indent_cm=1.25)
    para_style(doc, "TOC Heading", size=S, line=L, bold=True, align=C, indent_cm=0, caps=True)
    for i in range(1, 4):  # рядки змісту
        para_style(doc, f"TOC {i}", size=S, line=L, align=LFT, indent_cm=0, left_cm=0.0 if i == 1 else 0.5 * (i - 1))
    try:
        hl = doc.styles["Hyperlink"]
        hl.font.color.rgb = RGBColor(0, 0, 0); hl.font.underline = False
    except KeyError:
        pass
    for sec in doc.sections:
        sec.page_width, sec.page_height = Mm(210), Mm(297)
        sec.left_margin, sec.right_margin = Mm(margins["left"]), Mm(margins["right"])
        sec.top_margin, sec.bottom_margin = Mm(margins["top"]), Mm(margins["bottom"])
        sec.header_distance = Mm(5)
    out = HERE / "styles" / "krm_reference.docx"
    doc.save(out)
    print("Шаблон стилів КРМ збережено:", out)


if __name__ == "__main__":
    main()

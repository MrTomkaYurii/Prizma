"""Збирає пакет ПІКТ-2026: тези, заявка, файл чека (.docx → .doc через LibreOffice).

Запуск з кореня репозиторію:  C:\\prizma\\.venv\\Scripts\\python.exe publications/pikt2026/src/build_paket.py
Вимоги — інформаційний лист: A4, Times New Roman 11, інтервал 1, поля 2,3 см, абзац 0,9 см, ≤ 2 сторінки.
Позначки [заповнити …] виділено жовтим: це дані, яких немає в репозиторії; перед поданням їх замінює автор.
Кожне число тез — зі звіту: таблиця відповідності в publications/pikt2026/README.md.
"""
import re
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

import tezy_text as X

NB = X.NB
TITLE, TITLE_SENT = X.TITLE, X.TITLE_SENT

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[4] / "diploma" / "final" / "4_Публікації" / "pikt2026"   # документи — лише в diploma/final
SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"
PIB = "Томка"
FS = 11
TEXT_W = 21.0 - 2 * 2.3

TOKEN = re.compile(r"(</?(?:b|i|sub|sup|mark)>)")


def run_font(run, size=FS):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), "Times New Roman")


def rich(par, text, size=FS, italic=False, bold=False):
    """Текст із тегами <b> <i> <sub> <sup> <mark>; вкладання дозволено."""
    st = {"b": bold, "i": italic, "sub": False, "sup": False, "mark": False}
    for part in TOKEN.split(text):
        if not part:
            continue
        m = re.fullmatch(r"<(/?)(\w+)>", part)
        if m:
            base = {"b": bold, "i": italic}.get(m.group(2), False)
            st[m.group(2)] = base if m.group(1) else not base if m.group(2) in ("i", "b") else True
            continue
        r = par.add_run(part)
        run_font(r, size)
        r.bold, r.italic = st["b"], st["i"]
        if st["sub"]:
            r.font.subscript = True
        if st["sup"]:
            r.font.superscript = True
        if st["mark"]:
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW


def para(doc, text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=0.0, size=FS, italic=False, bold=False, keep=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    pf.first_line_indent = Cm(indent) if indent else None
    pf.space_before = pf.space_after = Pt(0)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    pf.widow_control = True
    pf.keep_with_next = keep
    if text:
        rich(p, text, size, italic, bold)
    else:
        run_font(p.add_run(""), size)
    return p


def new_doc():
    d = Document()
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21.0), Cm(29.7)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.3)
    s.header_distance = s.footer_distance = Cm(1.0)
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(FS)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    st.element.rPr.rFonts.set(qn("w:cs"), "Times New Roman")
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "uk-UA")
    st.element.rPr.append(lang)
    d.core_properties.language = "uk-UA"
    d.core_properties.author = "Томка Юрій Ярославович"
    return d


def cell_margins(tbl, lr=40):
    pr = tbl._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for side in ("left", "right"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:w"), str(lr))
        e.set(qn("w:type"), "dxa")
        m.append(e)
    pr.append(m)


def table(doc, rows, widths, size=FS, header=True, center=True):
    t = doc.add_table(rows=len(rows), cols=len(widths))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    cell_margins(t)
    for c, w in zip(t.columns, widths):
        c.width = Cm(w)
    for i, row in enumerate(rows):
        tr = t.rows[i]._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        tr.append(cs)
        for j, txt in enumerate(row):
            cell = t.cell(i, j)
            cell.width = Cm(widths[j])
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER if center and j else WD_ALIGN_PARAGRAPH.LEFT
            rich(p, txt, size, bold=header and i == 0)
    return t


def formula(doc, body, num):
    p = para(doc, align=WD_ALIGN_PARAGRAPH.LEFT)
    ts = p.paragraph_format.tab_stops
    ts.add_tab_stop(Cm(TEXT_W / 2), WD_TAB_ALIGNMENT.CENTER)
    ts.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
    rich(p, f"\t{body}\t({num})")
    return p


def build_tezy():
    d = new_doc()
    R = WD_ALIGN_PARAGRAPH.RIGHT
    C = WD_ALIGN_PARAGRAPH.CENTER
    L = WD_ALIGN_PARAGRAPH.LEFT
    para(d, "УДК 004.85:004.912", L)
    para(d, f"ТОМКА{NB}Ю.Я.", R)
    para(d, "ЧНУ ім. Ю. Федьковича (Україна)", R)
    para(d)
    para(d, TITLE, C, bold=True)
    para(d)
    para(d, X.ABSTRACT, indent=0.9, italic=True)
    para(d)
    def head(t):
        para(d, t, L, bold=True, keep=True).paragraph_format.space_before = Pt(2)

    head(X.H_INTRO)
    para(d, X.INTRO, indent=0.9)
    para(d, X.REVIEW, indent=0.9)
    head(X.H_DESIGN)
    para(d, X.DESIGN_1, indent=0.9)
    fig = para(d, align=C, keep=True)
    fig.paragraph_format.space_before = Pt(3)
    fig.add_run().add_picture(str(HERE / "fig1_pipeline.png"), width=Cm(16.4))
    para(d, X.FIG_CAPTION, C)
    para(d, X.T_MOD_TITLE, C, keep=True)
    table(d, X.T_MOD, [3.3, 3.85, 6.05, 3.2])
    para(d, X.MATH_1, indent=0.9)
    formula(d, X.F1, 1)
    para(d, X.MATH_2, indent=0.9)
    formula(d, X.F2, 2)
    para(d, X.MATH_3)
    formula(d, X.F3, 3)
    para(d, X.MATH_4)
    head(X.H_DATA)
    para(d, X.DATA, indent=0.9)
    head(X.H_EVAL)
    para(d, X.EVAL, indent=0.9)
    head(X.H_CASE)
    para(d, X.CASE, indent=0.9)
    para(d, X.CASE_2, indent=0.9)
    head(X.H_END)
    para(d, X.CONCLUSIONS, indent=0.9)
    para(d)
    para(d, "ПЕРЕЛІК ЛІТЕРАТУРИ", C)
    for i, r in enumerate(X.REFS, 1):
        para(d, f"{i}.{NB}{r}", indent=0.9)
    p = OUT / f"{PIB}_Тези.docx"
    d.save(p)
    return p


def build_zayavka():
    d = new_doc()
    C = WD_ALIGN_PARAGRAPH.CENTER
    para(d, "ЗАЯВКА УЧАСНИКА", C, bold=True)
    para(d, "XV Міжнародна науково-практична конференція «Проблеми інформатики та комп'ютерної техніки» ПІКТ-2026", C)
    para(d, "Чернівці, 12–15 листопада 2026 р.", C)
    para(d)
    rows = [
        ["Прізвище, ім'я, по-батькові", "Томка Юрій Ярославович"],
        ["Науковий ступінь, вчене звання", "<mark>[заповнити або «немає»]</mark>"],
        ["Посада, організація", "<mark>[заповнити: посада]</mark>, кафедра комп'ютерних наук, Чернівецький національний "
                                "університет імені Юрія Федьковича"],
        ["Контактний тел., E-mail", "<mark>[заповнити: телефон]</mark>, tomka.yurii@gmail.com"],
        ["Назва доповіді", TITLE_SENT],
        ["Пленарна або номер секції", "Секція 7. Самоорганізовані системи та інтелектуальний аналіз даних"],
        ["Потреба в готелі та форма участі", "<mark>[підтвердити]</mark> Готель не потрібен; заочна участь із публікацією "
                                             "праць у цифровій формі"],
    ]
    table(d, rows, [6.4, 10.0], header=False, center=False)
    para(d)
    p = OUT / f"{PIB}_Заявка.docx"
    d.save(p)
    return p


def build_chek():
    d = new_doc()
    C = WD_ALIGN_PARAGRAPH.CENTER
    para(d, "КОПІЯ ЧЕКА ПРО ОПЛАТУ ОРГВНЕСКУ", C, bold=True)
    para(d, "ПІКТ-2026", C)
    para(d)
    para(d, "Платник: Томка Юрій Ярославович", WD_ALIGN_PARAGRAPH.LEFT)
    para(d, "Призначення платежу: Томка Юрій Ярославович, оргвнесок", WD_ALIGN_PARAGRAPH.LEFT)
    para(d)
    para(d, "<mark>[Вставити сюди скан або знімок чека й видалити цей рядок]</mark>", C)
    p = OUT / f"{PIB}_Чек.docx"
    d.save(p)
    return p


def to_doc(path):
    """Створює .doc у publications/pikt2026/; якщо файл відкрито в офісній програмі, LibreOffice мовчки його не перезаписує — тоді помилка."""
    out = OUT / (path.stem + ".doc")
    before = out.stat().st_mtime if out.exists() else 0
    subprocess.run([SOFFICE, "--headless", "--convert-to", "doc:MS Word 97", "--outdir", str(OUT), str(path)],
                   check=True, capture_output=True)
    if not out.exists() or out.stat().st_mtime <= before:
        raise RuntimeError(f"{out.name} не оновлено: закрийте файл в офісній програмі й запустіть збирання ще раз")


def to_preview(doc):
    """PDF для перегляду без стиснення рисунка: типовий експорт LibreOffice дає JPEG 300 dpi."""
    opts = '{"UseLosslessCompression":{"type":"boolean","value":"true"},"ReduceImageResolution":{"type":"boolean","value":"false"}}'
    subprocess.run([SOFFICE, "--headless", "--convert-to", f"pdf:writer_pdf_Export:{opts}", "--outdir", str(HERE), str(doc)],
                   check=True, capture_output=True)
    (HERE / "Томка_Тези.pdf").replace(HERE / "Томка_Тези_перегляд.pdf")


if __name__ == "__main__":
    for f in (build_tezy(), build_zayavka(), build_chek()):
        to_doc(f)
        print("ok", f.stem)
    to_preview(OUT / "Томка_Тези.doc")

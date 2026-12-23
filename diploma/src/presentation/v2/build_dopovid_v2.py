"""Доповідь v2 у Word: коротка (DOPOVID_v2.md — говорити) і розширена (DOPOVID_v2_full.md — вчити).
Результат: diploma/final/2_Доповідь_SQI-L_<дата>.docx і diploma/final/2_Доповідь_SQI-L_<дата>_розширена.docx."""
import re
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Mm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
DYPLOM = Path("C:/Prizma-main/diploma/final")


def runs(p, text):
    """**жирний** і *курсив* з Markdown."""
    for part in re.split(r"(\*\*.+?\*\*|\*[^*]+?\*)", text):
        if not part:
            continue
        r = p.add_run(part.strip("*") if part.startswith("*") else part)
        r.bold = part.startswith("**")
        r.italic = part.startswith("*") and not part.startswith("**")


def build(src, out, title):
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin, sec.bottom_margin, sec.left_margin, sec.right_margin = Mm(15), Mm(15), Mm(25), Mm(15)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Times New Roman", Pt(14)
    st.paragraph_format.line_spacing, st.paragraph_format.space_after = 1.3, Pt(6)
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run(title)
    r.bold, r.font.size = True, Pt(16)
    for line in src.read_text(encoding="utf-8").splitlines():
        line = line.rstrip()
        if not line or line.startswith("# "):
            continue
        if line.startswith("## "):
            h = doc.add_paragraph()
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.keep_with_next = True
            r = h.add_run("Слайд " + line[3:])
            r.bold, r.font.size, r.font.color.rgb = True, Pt(15), RGBColor(0x11, 0x11, 0x11)
        elif line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            runs(p, line[2:])
        else:
            runs(doc.add_paragraph(), line)
    doc.save(out)
    print(out)


build(HERE / "DOPOVID_v2.md", DYPLOM / f"2_Доповідь_SQI-L_{date.today().isoformat()}.docx", "ДОПОВІДЬ ДО ЗАХИСТУ «ПРИЗМА» — КОРОТКА ВЕРСІЯ")
build(HERE / "DOPOVID_v2_full.md", DYPLOM / f"2_Доповідь_SQI-L_{date.today().isoformat()}_розширена.docx",
      "ДОПОВІДЬ ДО ЗАХИСТУ «ПРИЗМА» — РОЗШИРЕНА ВЕРСІЯ (ДЛЯ ПІДГОТОВКИ)")

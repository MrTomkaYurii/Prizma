"""Збирає текст доповіді до захисту з DOPOVID.md у зручний Word-документ (.docx):
diploma/final/_history/Доповідь.docx та diploma/final/4_Доповідь.docx.
"""
import re
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Mm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
SRC = HERE / "DOPOVID.md"
OUT = HERE.parents[2] / "diploma" / "final" / "_history" / "Доповідь.docx"
DYPLOM = HERE.parents[2] / "diploma" / "final"


def build():
    lines = SRC.read_text(encoding="utf-8").splitlines()
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Mm(15)
    sec.bottom_margin = Mm(15)
    sec.left_margin = Mm(25)
    sec.right_margin = Mm(15)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    normal.paragraph_format.line_spacing = 1.35
    normal.paragraph_format.space_after = Pt(6)

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_after = Pt(12)
    tr = title_p.add_run("ДОПОВІДЬ ДО ЗАХИСТУ КВАЛІФІКАЦІЙНОЇ РОБОТИ «ПРИЗМА»")
    tr.bold = True
    tr.font.name = "Times New Roman"
    tr.font.size = Pt(16)

    in_notes = False
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        if s.startswith("# "):
            continue
        if s.startswith(("Текст, який говориться", "Слайди —", "Слайди –")):
            continue
        if s.startswith("## "):
            in_notes = False
            head = re.sub(r"\s*[—–-]\s*(✅\s*проговорено з автором|слайд перебудовано.*|чернетка|запасний,\s*чернетка)$", "", s[3:]).strip()
            is_backup = "запасний" in s.lower() or re.match(r"^Слайд\s+3[2-9]", head)
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(head + (" (запасний)" if is_backup and "запасний" not in head.lower() else ""))
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(14)
            if is_backup:
                r.font.color.rgb = RGBColor(90, 90, 90)
        elif s == "Пам'ятати:" or s == "Пам’ятати:":
            in_notes = True
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Mm(8)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            r = p.add_run("Пам'ятати для відповідей:")
            r.italic = True
            r.bold = True
            r.font.size = Pt(12)
            r.font.color.rgb = RGBColor(80, 80, 80)
        elif s.startswith("- ") and in_notes:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Mm(12)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run("• " + s[2:])
            r.italic = True
            r.font.size = Pt(12)
            r.font.color.rgb = RGBColor(80, 80, 80)
        else:
            in_notes = False
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Mm(10)
            r = p.add_run(s)
            r.font.name = "Times New Roman"
            r.font.size = Pt(14)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print("OK:", OUT)
    if DYPLOM.is_dir():
        dst = DYPLOM / "4_Доповідь.docx"
        try:
            dst.write_bytes(OUT.read_bytes())
            old_md = DYPLOM / "4_Доповідь.md"
            if old_md.exists():
                old_md.unlink()
            print("  + копія: diploma/final/4_Доповідь.docx")
        except PermissionError:
            print("  ! diploma/final/4_Доповідь.docx відкрито у Word — копію не оновлено")


if __name__ == "__main__":
    build()

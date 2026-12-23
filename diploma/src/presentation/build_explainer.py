"""«ПРИЗМА»: пояснення з нуля, розширена версія (.docx) — за зразком пояснення «ФАКТУМ».

Текст: explainer/*.md (склеюються за назвою); таблиця каналів — з reports/m3_sqi_e/sqil_channels_v2/channels.csv;
рисунки — з електронної (кольорової) версії записки за номером рисунка (`fig_3.2.png` = «Рисунок 3.2 – …»),
тож рисунок завжди збігається з тим, що в записці.

    python diploma/src/presentation/build_explainer.py [записка_кольорова.docx] [вихід.docx]

Результат — diploma/final/4_Пояснення_ПРИЗМА_розширене_<дата>.docx (усі Word-файли лише в diploma/final).
"""
import csv
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import docx
import pymupdf
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SRC = HERE / "explainer"
THESIS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "C:/Prizma-main/diploma/final/1_Записка_SQI-L_2026-12-07_електронна_кольорові.docx")
PANDOC = Path(os.environ["LOCALAPPDATA"]) / "Pandoc" / "pandoc.exe"
SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"
DIPLOMA = Path("C:/Prizma-main/diploma/final")
DATE = "2026-12-07"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else DIPLOMA / f"4_Пояснення_ПРИЗМА_розширене_{DATE}.docx"
GROUPS = {"imi_white": "білий список ІМІ", "official_list": "переліки СБУ/РНБО", "unlabeled": "без мітки"}


def num(v, d=1):
    return f"{float(v):.{d}f}".replace(".", ",")


def channel_table() -> str:
    rel = Path("reports") / "m3_sqi_e" / "sqil_channels_v2" / "channels.csv"
    path = next(p for p in (REPO / rel, Path("C:/Prizma-main") / rel) if p.exists())   # звіт може бути лише в основній копії
    with path.open(encoding="utf-8-sig") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: -float(r["3_lang"]))
    lines = ["| Канал | Група | Постів | SQI-L | 90 % інтервал | SQI без корекції | Частка ru |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['channel'].replace('_', chr(92) + '_')} | {GROUPS[r['grp']]} | {r['posts']} "
                     f"| {num(r['3_lang'])} | {num(r['ci_lo'])} – {num(r['ci_hi'])} | {num(r['raw'])} "
                     f"| {round(float(r['share_ru']) * 100)} % |")
    return "\n".join(lines)


def extract_figures(thesis: Path, out: Path) -> int:
    """Зображення записки за підписами «Рисунок X.Y –» → out/fig_X.Y.png."""
    d = docx.Document(thesis)
    els = list(d.element.body.iterchildren())
    n = 0
    for i, e in enumerate(els[:-1]):
        blip = next(e.iter(qn("a:blip")), None) if e.tag == qn("w:p") else None
        if blip is None:
            continue
        cap = "".join(t.text or "" for t in els[i + 1].iter(qn("w:t")))
        m = re.match(r"Рисунок ([А-ЯҐЄІЇ0-9]+\.\d+) –", cap)
        if not m:
            continue
        part = d.part.related_parts[blip.get(qn("r:embed"))]
        ext = Path(str(part.partname)).suffix
        (out / f"fig_{m[1]}{ext}").write_bytes(part.blob)
        if ext != ".png":
            (out / f"fig_{m[1]}.png").write_bytes(part.blob)
        n += 1
    return n


def set_font(style, size, color=None):
    style.font.name = "Times New Roman"
    style.font.size = Pt(size)
    style.font.color.rgb = color or RGBColor(0, 0, 0)
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    for a in list(rf.attrib):
        del rf.attrib[a]
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), "Times New Roman")


def polish(path: Path) -> None:
    doc = docx.Document(path)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(20)
    sec.top_margin = sec.bottom_margin = Mm(18)
    accent = RGBColor(0x8A, 0x6D, 0x00)          # темно-жовтий «призми», читабельний на білому
    sizes = {"Title": 22, "Subtitle": 14, "Heading 1": 16, "Heading 2": 13.5, "Heading 3": 12.5, "Heading 4": 12,
             "Normal": 12, "Body Text": 12, "First Paragraph": 12, "Compact": 11, "Block Text": 12,
             "Image Caption": 10.5}
    for style in doc.styles:
        if style.type == 1 and style.name in sizes:
            set_font(style, sizes[style.name], accent if style.name.startswith("Heading") else None)
    for name in ("Body Text", "First Paragraph"):
        if name in [s.name for s in doc.styles]:
            doc.styles[name].paragraph_format.space_after = Pt(6)
            doc.styles[name].paragraph_format.space_before = Pt(0)
    for p in doc.paragraphs:
        if p.style.name == "Heading 1":
            p.paragraph_format.space_before = Pt(18)
        if p._p.findall(".//" + qn("w:drawing")):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            for ext in p._p.iter(qn("wp:extent")):      # не ширше за поле набору
                cx, cy = int(ext.get("cx")), int(ext.get("cy"))
                maxw = int(Mm(165))
                if cx > maxw:
                    ext.set("cx", str(maxw)); ext.set("cy", str(int(cy * maxw / cx)))
                    for e in p._p.iter(qn("a:ext")):
                        e.set("cx", str(maxw)); e.set("cy", str(int(cy * maxw / cx)))
        if p.style.name == "Image Caption":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for t in doc.tables:
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{side}")
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "999999")
            borders.append(e)
        t._tbl.tblPr.append(borders)
        for cell in t.rows[0].cells:
            sh = OxmlElement("w:shd")
            sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "FFF3B0")
            cell._tc.get_or_add_tcPr().append(sh)
            for p in cell.paragraphs:
                for r in p.runs:
                    r.bold = True
    foot = sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    foot._p.append(field)
    doc.save(path)


def pdf_pages(path: Path, tmp: Path):
    subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", str(tmp), str(path)],
                   check=True, capture_output=True, timeout=600)
    pdf = pymupdf.open(tmp / (path.stem + ".pdf"))
    pages = [" ".join(pg.get_text().split()) for pg in pdf]
    pdf.close()
    return pages


def write_toc(path: Path) -> None:
    """Зміст (заголовки 1–2 рівня) з номерами сторінок за PDF LibreOffice, два проходи."""
    doc = docx.Document(path)
    heads = [(1 if p.style.name == "Heading 1" else 2, p.text.strip()) for p in doc.paragraphs
             if p.style.name in ("Heading 1", "Heading 2")]
    first = next(p for p in doc.paragraphs if p.style.name == "Heading 1")
    title = first.insert_paragraph_before("")
    run = title.add_run("Зміст")
    run.bold, run.font.size = True, Pt(14)
    for level, text in heads:
        p = first.insert_paragraph_before("", style="Normal")
        f = p.paragraph_format
        f.space_after, f.space_before, f.line_spacing = Pt(0), Pt(0), 1.0
        f.left_indent = Mm(0 if level == 1 else 6)
        f.tab_stops.add_tab_stop(Mm(170), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        r = p.add_run(f"{text}\t0")
        r.font.size = Pt(11 if level == 1 else 10)
        r.bold = level == 1
    first.paragraph_format.page_break_before = True
    doc.save(path)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for _ in range(2):
            pages = pdf_pages(path, Path(tmp))
            start = next(i for i, t in enumerate(pages) if "Як читати цей документ" in t and "Зміст" not in t)
            found, k = [], start
            for _, text in heads:
                key = " ".join(text.split())[:60]
                while k < len(pages) and key not in pages[k]:
                    k += 1
                found.append(k + 1 if k < len(pages) else 0)
                k = min(k, len(pages) - 1)
            doc = docx.Document(path)
            toc = [p for p in doc.paragraphs if p.text.endswith(tuple(f"\t{n}" for n in range(0, 999)))
                   and p.style.name == "Normal" and "\t" in p.text][:len(heads)]
            for p, n in zip(toc, found):
                p.runs[0].text = p.runs[0].text.rsplit("\t", 1)[0] + f"\t{n}"
            doc.save(path)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = "\n\n".join(f.read_text(encoding="utf-8") for f in sorted(SRC.glob("*.md")))
    text = text.replace("CHANNEL_TABLE", channel_table())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        print("рисунків із записки:", extract_figures(THESIS, tmp))
        missing = sorted(set(re.findall(r"\]\((fig_[^)]+)\)", text)) - {p.name for p in tmp.iterdir()})
        if missing:
            raise SystemExit(f"немає рисунків: {missing}")
        md = tmp / "in.md"
        md.write_text(text, encoding="utf-8")
        subprocess.run([str(PANDOC), str(md), "-o", str(OUT), "--resource-path", str(tmp), "-M", "lang=uk-UA"],
                       check=True)
    polish(OUT)
    write_toc(OUT)
    print(OUT)


if __name__ == "__main__":
    main()

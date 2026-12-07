"""Без порожніх місць над рисунками й таблицями, що переїхали на наступну сторінку.

Рисунок не ділиться, а рядки таблиць позначено «не розривати», тому, якщо рисунок або перший рядок таблиці не
вміщається внизу сторінки, він переходить на наступну, а внизу попередньої лишається порожнє місце. Як у
друкованих роботах (ДСТУ 3008: ілюстрацію й таблицю розміщують після першого посилання на неї або на
наступній сторінці), це місце заповнює текст, що йде одразу після рисунка чи таблиці: абзац тексту
переноситься перед об'єкт, об'єкт лишається вгорі наступної сторінки.

Якщо абзацу для перенесення немає, рисунок зменшується так, щоб разом з підписом уміститися в порожнє місце,
але не менше ніж до 75 % (`MIN_SCALE`).

Правила: переноситься лише звичайний абзац тексту (не заголовок, не формула, не «де …», не інший рисунок чи
таблиця); за один рендер — одна зміна (вона зсуває макет усього нижче); на один об'єкт — не більше двох абзаців.
Запускати до `tables_split.py` (таблиці потім діляться за новим макетом).

    python floats.py вхід.docx вихід.docx [--keep-splits]

Другий прохід (`--keep-splits`) іде після `tables_split.py`: порожні місця, що з'являються лише після розбиття таблиць.
"""
import copy
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import docx
import pymupdf
from wv_common import W, ptext, pstyle
from tables_split import SOFFICE, PDF_OPTS, unkeep, merge_manual_splits

MM = 72 / 25.4
TEXT_STYLES = {"a0", "FirstParagraph"}
MIN_GAP_MM = 30          # менше ≈ 4 рядків — не чіпати
TOP_PT = 130             # об'єкт «угорі сторінки», якщо його початок вище цієї позначки (від верху аркуша)


def units(body):
    """Рисунки й таблиці верхнього рівня: (перший елемент, останній елемент, назва)."""
    out = []
    els = list(body.iterchildren())
    i = 0
    while i < len(els):
        e = els[i]
        if e.tag == W("p") and e.find(".//" + W("drawing")) is not None and i + 1 < len(els) \
                and ptext(els[i + 1]).startswith("Рисунок "):
            out.append((e, els[i + 1], ptext(els[i + 1])[:14]))
            i += 2
            continue
        if e.tag == W("p") and re.match(r"Таблиця \S+ –", ptext(e)) and i + 1 < len(els) and els[i + 1].tag == W("tbl"):
            j = i + 1
            while j + 2 < len(els) and ptext(els[j + 1]).startswith("Продовження таблиці") and els[j + 2].tag == W("tbl"):
                j += 2
            out.append((e, els[j], ptext(e)[:14]))
            i = j + 1
            continue
        i += 1
    return out


def movable(el):
    if el is None or el.tag != W("p") or pstyle(el) not in TEXT_STYLES:
        return False
    t = ptext(el).strip()
    if len(t) < 80 or t.startswith("де ") or el.find(".//" + W("drawing")) is not None:
        return False
    return el.find(".//{http://schemas.openxmlformats.org/officeDocument/2006/math}oMathPara") is None


def render(doc, src_path, workdir, tag):
    d2 = copy.deepcopy(doc.element.body)
    tmp = docx.Document(src_path)
    tmp.element.body.getparent().replace(tmp.element.body, d2)
    us = units(d2)
    for k, (first, _, _) in enumerate(us):
        p = first
        ppr = p.find(W("pPr"))
        i = 1 if ppr is not None else 0
        p.insert(i, p.makeelement(W("bookmarkEnd"), {W("id"): str(800000 + k)}))
        p.insert(i, p.makeelement(W("bookmarkStart"), {W("id"): str(800000 + k), W("name"): f"zU{k}"}))
    f = Path(workdir) / f"fl_{tag}.docx"
    tmp.save(f)
    subprocess.run([SOFFICE, "--headless", "--convert-to", PDF_OPTS, "--outdir", str(workdir), str(f)],
                   check=True, capture_output=True, timeout=900)
    pdf = pymupdf.open(f.with_suffix(".pdf"))
    pos = {}
    for name, v in pdf.resolve_names().items():
        m = re.fullmatch(r"zU(\d+)", name)
        if m:
            pos[int(m[1])] = (v["page"], pdf[v["page"]].rect.height - v["to"][1])
    return pdf, pos


def content_bottom(pg):
    ys = [b[3] for b in pg.get_text("blocks") if b[4].strip() and not (b[3] < 60 and b[4].strip().isdigit())]
    ys += [r.y1 for x in pg.get_images() for r in pg.get_image_rects(x[0])]
    ys += [d["rect"].y1 for d in pg.get_drawings() if d["rect"].height > 2]
    return max(ys) if ys else 0


def float_once(doc, pdf, pos, moved, shrunk):
    for k, (first, last, name) in enumerate(units(doc.element.body)):
        if k not in pos or moved.get(name, 0) >= 2:
            continue
        page, y = pos[k]
        if y > TOP_PT or page == 0:
            continue
        prev = pdf[page - 1]
        gap = (prev.rect.height - 10 * MM - content_bottom(prev)) / MM
        if gap < MIN_GAP_MM:
            continue
        nxt = last.getnext()
        before = first.getprevious()
        if before is None or pstyle(before) in ("1", "2", "3") \
                or before.find(".//" + W("sectPr")) is not None \
                or any(b.get(W("type")) == "page" for b in before.iter(W("br"))):
            continue
        if movable(nxt):
            first.addprevious(nxt)
            moved[name] = moved.get(name, 0) + 1
            return f"{name}: порожньо {gap:.0f} мм на с. {page} — абзац «{ptext(nxt)[:40]}…» перенесено перед об'єкт"
        s = shrink_factor(pdf[page], name, gap) if name.startswith("Рисунок") and name not in shrunk else None
        if s:
            scale_drawing(first, s)
            shrunk.add(name)
            return f"{name}: порожньо {gap:.0f} мм на с. {page}, тексту для перенесення немає — рисунок зменшено до {s:.0%}"
    return None


MIN_SCALE = 0.75         # рисунок не зменшувати більше ніж на чверть
GAP_PAD_MM = 12          # інтервали абзацу з рисунком (1,5 рядка) і підпису


def shrink_factor(pg, name, gap_mm):
    """Масштаб, за якого рисунок з підписом вміщується в порожнє місце попередньої сторінки (або None)."""
    rects = [r for x in pg.get_images() for r in pg.get_image_rects(x[0])]
    caps = [b for b in pg.get_text("blocks") if b[4].startswith(name.strip())]
    if not rects or not caps:
        return None
    img = min(rects, key=lambda r: r.y0)
    cap_mm = (caps[0][3] - caps[0][1]) / MM
    s = (gap_mm - cap_mm - GAP_PAD_MM) / (img.height / MM)
    return s if MIN_SCALE <= s < 1 else None


def scale_drawing(p, s):
    for tag in (".//{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent",
                ".//{http://schemas.openxmlformats.org/drawingml/2006/main}ext"):
        for e in p.iterfind(tag):
            if e.get("cx") and e.get("cy"):
                e.set("cx", str(int(int(e.get("cx")) * s)))
                e.set("cy", str(int(int(e.get("cy")) * s)))


def main(src, dst, keep_splits=False):
    doc = docx.Document(src)
    if not keep_splits:          # другий прохід — за макетом із уже розділеними таблицями
        merge_manual_splits(doc)
    unkeep(doc)
    moved, shrunk = {}, set()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as wd:
        for it in range(40):
            pdf, pos = render(doc, src, wd, it)
            msg = float_once(doc, pdf, pos, moved, shrunk)
            pdf.close()
            if msg is None:
                break
            print(f"ітерація {it}: {msg}")
    doc.save(dst)
    print("перенесено абзаців:", sum(moved.values()), "| зменшено рисунків:", len(shrunk))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], keep_splits="--keep-splits" in sys.argv)

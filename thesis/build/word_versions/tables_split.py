"""Таблиці без «провалів»: таблиця переходить на наступну сторінку з написом «Продовження таблиці …».

За зразком кафедри: якщо таблиця не вміщається на сторінку, її розділяють; під заголовком таблиці додають
рядок з номерами колонок (1, 2, 3 …), на наступній сторінці праворуч пишуть «Продовження таблиці X.Y»,
назву не повторюють, а повторюють рядок номерів колонок.

Як працює:
  1. У клітинках прибирається «не відривати від наступного» (через нього вся таблиця переїжджала на нову
     сторінку й лишала порожнє місце); заголовок таблиці лишається з першим рядком.
  2. Файл рендериться LibreOffice у PDF із закладками на кожному рядку; за сторінками закладок видно,
     де таблиця розривається.
  3. Перша (за порядком) таблиця, що розривається, фізично ділиться перед першим рядком нової сторінки;
     після кожної зміни — новий рендер (зміна зсуває макет усього, що нижче), доки всі частини не стоять
     кожна на своїй сторінці.

Розриви визначаються за макетом LibreOffice — тим самим, з якого збираються PDF для друку й репозиторію.

    python tables_split.py вхід.docx вихід.docx
"""
import copy
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import docx
import pymupdf
from wv_common import W, ptext, pstyle

SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"
PDF_OPTS = 'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}'
CONT = "Продовження таблиці"


def caption_of(tbl):
    """Номер таблиці з абзацу «Таблиця X.Y – …» перед нею (пропускаючи порожні абзаци)."""
    p = tbl.getprevious()
    while p is not None and p.tag == W("p") and not ptext(p).strip():
        p = p.getprevious()
    if p is None or p.tag != W("p"):
        return None
    m = re.match(r"(?:Таблиця|Продовження таблиці)\s+([А-ЯA-Z]?\.?\d*\.?\d+)", ptext(p).strip())
    return m.group(1) if m else None


def ncols(tr):
    n = 0
    for tc in tr.findall(W("tc")):
        tcpr = tc.find(W("tcPr"))
        gs = tcpr.find(W("gridSpan")) if tcpr is not None else None
        n += int(gs.get(W("val"))) if gs is not None else 1
    return n


def is_number_row(tr):
    cells = ["".join(t.text or "" for t in tc.iter(W("t"))).strip() for tc in tr.findall(W("tc"))]
    return cells and all(c == str(i + 1) for i, c in enumerate(cells))


def make_number_row(header):
    """Рядок «1 | 2 | 3 …» з тими самими ширинами клітинок, що й у заголовку."""
    tr = copy.deepcopy(header)
    trpr = tr.find(W("trPr"))
    if trpr is not None:
        for tag in ("tblHeader", "trHeight"):
            if trpr.find(W(tag)) is not None:
                trpr.remove(trpr.find(W(tag)))
    for i, tc in enumerate(tr.findall(W("tc"))):
        ps = tc.findall(W("p"))
        for p in ps[1:]:
            tc.remove(p)
        p = ps[0]
        runs = p.findall(W("r"))
        rpr = copy.deepcopy(runs[0].find(W("rPr"))) if runs and runs[0].find(W("rPr")) is not None else None
        for ch in list(p):
            if ch.tag != W("pPr"):
                p.remove(ch)
        r = p.makeelement(W("r"), {})
        if rpr is not None:
            for tag in ("b", "bCs"):
                if rpr.find(W(tag)) is not None:
                    rpr.remove(rpr.find(W(tag)))
            r.append(rpr)
        t = r.makeelement(W("t"), {})
        t.text = str(i + 1)
        r.append(t)
        p.append(r)
    return tr


def unkeep(doc):
    """Прибрати keepNext у клітинках (крім рядка заголовка), щоб таблиця могла ділитися між сторінками."""
    n = 0
    for tbl in doc.element.body.iter(W("tbl")):
        if caption_of(tbl) is None:
            continue                                   # бланки, титул — не чіпати
        for ri, tr in enumerate(tbl.findall(W("tr"))):
            if ri == 0:
                continue
            for p in tr.iter(W("p")):
                ppr = p.find(W("pPr"))
                if ppr is not None and ppr.find(W("keepNext")) is not None:
                    ppr.remove(ppr.find(W("keepNext")))
                    n += 1
    return n


def merge_manual_splits(doc):
    """Злити таблиці, які колись розділили вручну порожніми абзацами (без підпису й «Продовження»)."""
    n = 0
    for tbl in list(doc.element.body.iter(W("tbl"))):
        if tbl.getparent() is None or caption_of(tbl) is None:
            continue
        nxt, gap = tbl.getnext(), []
        while nxt is not None and nxt.tag == W("p") and not ptext(nxt).strip()                 and nxt.find(".//" + W("drawing")) is None and nxt.find(".//" + W("sectPr")) is None:
            gap.append(nxt)
            nxt = nxt.getnext()
        if not gap or nxt is None or nxt.tag != W("tbl"):
            continue
        r1, r2 = tbl.findall(W("tr")), nxt.findall(W("tr"))
        if not r2 or ncols(r1[0]) != ncols(r2[0]):
            continue
        for p in gap:
            p.getparent().remove(p)
        for tr in r2:
            tbl.append(tr)
        nxt.getparent().remove(nxt)
        n += 1
    return n


def formalize_author_splits(doc):
    """Таблиці, які автор розрізав у Word вручну (таблиця з підписом, порожні абзаци, таблиця з тією самою
    кількістю колонок), НЕ зливаються, а оформлюються за зразком кафедри: рядок номерів колонок під
    заголовком першої частини, «Продовження таблиці X.Y» праворуч з нової сторінки, рядок номерів на
    початку другої частини. Порожні абзаци між частинами прибираються (інакше вони дають порожню сторінку)."""
    n = 0
    for tbl in list(doc.element.body.iter(W("tbl"))):
        if tbl.getparent() is None or caption_of(tbl) is None:
            continue
        nxt, gap = tbl.getnext(), []
        while nxt is not None and nxt.tag == W("p") and not ptext(nxt).strip()                 and nxt.find(".//" + W("drawing")) is None and nxt.find(".//" + W("sectPr")) is None:
            gap.append(nxt)
            nxt = nxt.getnext()
        if not gap or nxt is None or nxt.tag != W("tbl"):
            continue
        r1, r2 = tbl.findall(W("tr")), nxt.findall(W("tr"))
        if not r2 or ncols(r1[0]) != ncols(r2[0]):
            continue
        num = caption_of(tbl)
        if not (len(r1) > 1 and is_number_row(r1[1])):
            r1[0].addnext(make_number_row(r1[0]))
        if not is_number_row(r2[0]):
            r2[0].addprevious(make_number_row(r1[0]))
        for p in gap:
            p.getparent().remove(p)
        tbl.addnext(continuation_caption(tbl, num))
        n += 1
    return n


def continuation_caption(tbl, num):
    cap = tbl.makeelement(W("p"), {})
    ppr = cap.makeelement(W("pPr"), {})
    ppr.append(ppr.makeelement(W("keepNext"), {}))
    ppr.append(ppr.makeelement(W("pageBreakBefore"), {}))
    ppr.append(ppr.makeelement(W("spacing"), {W("before"): "0", W("after"): "0"}))
    ppr.append(ppr.makeelement(W("ind"), {W("firstLine"): "0"}))
    ppr.append(ppr.makeelement(W("jc"), {W("val"): "right"}))
    cap.append(ppr)
    r = cap.makeelement(W("r"), {})
    t = r.makeelement(W("t"), {})
    t.text = f"{CONT} {num}"
    r.append(t)
    cap.append(r)
    return cap


def drop_unused_number_rows(doc):
    """Рядок номерів колонок потрібен лише в таблицях, що переходять на наступну сторінку."""
    n = 0
    for tbl in doc.element.body.iter(W("tbl")):
        rows = tbl.findall(W("tr"))
        if len(rows) < 2 or not is_number_row(rows[1]):
            continue
        nxt = tbl.getnext()
        if nxt is not None and nxt.tag == W("p") and ptext(nxt).startswith(CONT):
            continue
        tbl.remove(rows[1])
        n += 1
    return n


def render(doc, workdir, tag):
    """Зберегти копію із закладками на рядках таблиць і повернути {(таблиця, рядок): сторінка}."""
    d2 = copy.deepcopy(doc.element.body)
    tmp = docx.Document(doc._tmp_path)
    tmp.element.body.getparent().replace(tmp.element.body, d2)
    bid = 900000
    tables = [t for t in d2.iter(W("tbl")) if caption_of(t)]
    for ti, tbl in enumerate(tables):
        for ri, tr in enumerate(tbl.findall(W("tr"))):
            p = next(tr.iter(W("p")))
            ppr = p.find(W("pPr"))
            i = 1 if ppr is not None else 0
            p.insert(i, p.makeelement(W("bookmarkEnd"), {W("id"): str(bid)}))
            p.insert(i, p.makeelement(W("bookmarkStart"), {W("id"): str(bid), W("name"): f"zT{ti}R{ri}"}))
            bid += 1
    f = Path(workdir) / f"split_{tag}.docx"
    tmp.save(f)
    subprocess.run([SOFFICE, "--headless", "--convert-to", PDF_OPTS, "--outdir", str(workdir), str(f)],
                   check=True, capture_output=True, timeout=900)
    pdf = pymupdf.open(f.with_suffix(".pdf"))
    pages = {}
    for k, v in pdf.resolve_names().items():
        m = re.fullmatch(r"zT(\d+)R(\d+)", k)
        if m:
            pages[(int(m[1]), int(m[2]))] = (v["page"], v["to"][1])
    return pages, len(pdf)


def split_once(doc, pages):
    """Розділити кожну таблицю перед першим рядком, що стоїть на іншій сторінці, ніж перший рядок частини."""
    tables = [t for t in doc.element.body.iter(W("tbl")) if caption_of(t)]
    done = 0
    for ti, tbl in enumerate(tables):              # лише перша таблиця: зміна зсуває макет усього після неї
        if done:
            break
        rows = tbl.findall(W("tr"))
        pg = [pages.get((ti, ri), (None, 0))[0] for ri in range(len(rows))]
        if None in pg or len(set(pg)) == 1:
            continue
        if is_number_row(rows[0]):
            num_idx = 0                                # частина-продовження: починається з номерів колонок
        elif len(rows) > 1 and is_number_row(rows[1]):
            num_idx = 1
        else:
            # спершу лише додати рядок номерів колонок; розрив перерахується на наступній ітерації
            rows[0].addnext(make_number_row(rows[0]))
            done += 1
            continue
        first_data = num_idx + 1
        k = next(ri for ri in range(1, len(rows)) if pg[ri] != pg[0])
        if k <= first_data:
            continue                                   # на першій сторінці лише заголовок — нехай переїде цілою
        num = caption_of(tbl)
        new = copy.deepcopy(tbl)
        nr = new.findall(W("tr"))
        for tr in nr[:num_idx] + nr[first_data:k]:
            new.remove(tr)                             # друга частина: рядок номерів + рядки з k
        for tr in rows[k:]:
            tbl.remove(tr)
        for tr in tbl.findall(W("tr")) + new.findall(W("tr")):
            trpr = tr.find(W("trPr"))
            if trpr is not None and trpr.find(W("tblHeader")) is not None:
                trpr.remove(trpr.find(W("tblHeader")))
        cap = continuation_caption(tbl, num)
        tbl.addnext(cap)
        cap.addnext(new)
        done += 1
    return done


def main(src, dst):
    doc = docx.Document(src)
    doc._tmp_path = src
    # ручні розрізи автора не зливаються (merge_manual_splits більше не викликається), а оформлюються
    print("ручних розрізів автора оформлено:", formalize_author_splits(doc))
    print("keepNext прибрано в клітинках:", unkeep(doc))
    with tempfile.TemporaryDirectory() as wd:
        for it in range(80):
            pages, npages = render(doc, wd, it)
            n = split_once(doc, pages)
            print(f"ітерація {it}: сторінок {npages}, змін {n}")
            if n == 0:
                k = drop_unused_number_rows(doc)
                if k == 0:
                    break
                print(f"  прибрано зайвих рядків номерів: {k}")
    conts = sum(1 for p in doc.element.body.iter(W("p")) if ptext(p).startswith(CONT))
    print("написів «Продовження таблиці»:", conts)
    doc.save(dst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

"""Версія записки для антиплагіату — з електронної (кольорової) версії.

Як і погоджено раніше: без розділу 4 (ОП і БНС), переліку джерел і додатків; рядки змісту для них
вилучаються, номери сторінок змісту перераховуються за PDF (tocfix.py). Решта тексту — без змін.

    python antiplagiat.py електронна.docx 2026_KRM_SNmd-61_Tomka.Yu.Ya._antiplagiat.docx
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import docx
from wv_common import W, ptext, pstyle

HERE = Path(__file__).resolve().parent
SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"


def heading_index(body, pred):
    return next(i for i, e in enumerate(body) if e.tag == W("p") and pstyle(e) == "1" and pred(ptext(e).strip()))


def main(src, dst):
    d = docx.Document(src)
    root = d.element.body
    body = list(root.iterchildren())
    i4 = heading_index(body, lambda t: t.startswith("4 "))
    iv = heading_index(body, lambda t: t == "ВИСНОВКИ")
    ib = heading_index(body, lambda t: t == "ПЕРЕЛІК ДЖЕРЕЛ")
    drop = body[i4:iv] + [e for e in body[ib:] if e.tag != W("sectPr")]
    # розрив розділу перед вилученим фрагментом лишаємо на попередньому абзаці: властивості сторінки беремо з кінця
    for e in drop:
        root.remove(e)
    # зміст
    n = 0
    for p in list(root.iter(W("p"))):
        instr = "".join(x.text or "" for x in p.iter(W("instrText")))
        if "PAGEREF" in instr and re.match(r"(4[ .]|ПЕРЕЛІК ДЖЕРЕЛ|ДОДАТКИ|Додаток)", ptext(p).strip()):
            p.getparent().remove(p); n += 1
    d.save(dst)
    print(f"вилучено елементів: {len(drop)}, рядків змісту: {n}")
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", td, dst], check=True,
                       capture_output=True, timeout=900)
        pdf = Path(td) / (Path(dst).stem + ".pdf")
        r = subprocess.run([sys.executable, "tocfix.py", dst, str(pdf), "write"], cwd=HERE, capture_output=True,
                           text=True, encoding="utf-8")
        print(r.stdout.strip(), r.stderr.strip())


if __name__ == "__main__":
    main(*sys.argv[1:3])

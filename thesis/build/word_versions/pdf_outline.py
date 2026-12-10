"""Закладки PDF (бокова панель «зміст» у переглядачі) — повні й без сміття.

LibreOffice робить закладки лише з абзаців з рівнем структури, тому:
  * структурні заголовки (АНОТАЦІЯ, ANNOTATION, ПЕРЕЛІК УМОВНИХ ПОЗНАЧЕНЬ…, ЗМІСТ) у закладки не потрапляють;
  * підписи «Томка Ю.Я.», «Фриз М.Є.» у завданні (стиль шаблону кафедри «Заголовок 7») — потрапляють.
Скрипт перебудовує закладки: структурні заголовки за текстом сторінок, далі закладки LibreOffice від ВСТУПУ,
під ДОДАТКАМИ — «Додаток А …» другим рівнем. Текст і макет PDF не змінюються.

    python pdf_outline.py записка.pdf
"""
import re
import sys
from pathlib import Path

import pymupdf

FRONT = ("АНОТАЦІЯ", "ANNOTATION", "ПЕРЕЛІК УМОВНИХ ПОЗНАЧЕНЬ", "ЗМІСТ")


def head_lines(page, n=4):
    """Напівжирні заголовкові абзаци на початку сторінки (без номера сторінки): суміжні напівжирні рядки
    одного заголовка склеєно («ПЕРЕЛІК … ОДИНИЦЬ, / СКОРОЧЕНЬ І ТЕРМІНІВ»). У додатку перший рядок —
    «Додаток Е», решта напівжирних — його назва."""
    lines = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            txt = "".join(s["text"] for s in l["spans"]).strip()
            if txt and not re.fullmatch(r"\d{1,3}", txt):
                lines.append((txt, bool(l["spans"][0]["flags"] & 16)))
    out = []
    for txt, bold in lines:
        if not bold:
            break
        if re.fullmatch(r"Додаток [А-ЯҐЄІЇ]", txt) or not out:
            out.append(txt)
        elif len(out) == 1 and re.fullmatch(r"Додаток [А-ЯҐЄІЇ]", out[0]):
            out.append(txt)
        else:
            out[-1] = f"{out[-1]} {txt}"
    out = [re.sub(r"\s+", " ", t).strip() for t in out]
    return out[:n] if out else [t for t, _ in lines[:1]]


def main(path):
    path = Path(path)
    d = pymupdf.open(path)
    old = d.get_toc()
    i_intro = next(i for i, (lvl, t, p) in enumerate(old) if lvl == 1 and t.strip().upper() == "ВСТУП")
    body = old[i_intro:]
    front = []
    for pno in range(old[i_intro][2] - 1):
        hl = head_lines(d[pno])
        for key in FRONT:
            if hl and hl[0].upper().startswith(key) and not any(t.upper().startswith(key) for _, t, _ in front):
                front.append([1, hl[0], pno + 1])
    i_app = next((i for i, (lvl, t, p) in enumerate(body) if lvl == 1 and t.strip().upper() == "ДОДАТКИ"), None)
    apps = []
    if i_app is not None:
        have = {t for _, t, _ in body[i_app + 1:]}
        for pno in range(body[i_app][2], len(d)):
            hl = head_lines(d[pno], 2)
            if hl and re.fullmatch(r"Додаток [А-ЯҐЄІЇ]", hl[0]):
                title = f"{hl[0]}. {hl[1]}" if len(hl) > 1 else hl[0]
                if not any(t.startswith(hl[0]) for t in have):
                    apps.append([2, title, pno + 1])
        body = body[:i_app + 1] + sorted(body[i_app + 1:] + apps, key=lambda x: x[2])
    new = front + body
    d.set_toc(new)
    tmp = path.with_suffix(".outline.pdf")
    d.save(tmp, garbage=0, deflate=True)
    d.close()
    tmp.replace(path)
    dropped = [t for _, t, _ in old[:i_intro]]
    print(f"закладки: {len(old)} → {len(new)}; додано {[t for _, t, _ in front]} і {len(apps)} додатків; прибрано {dropped}")


if __name__ == "__main__":
    main(sys.argv[1])

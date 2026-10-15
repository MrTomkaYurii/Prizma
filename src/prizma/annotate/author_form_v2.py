"""Форма сліпої перевірки автором для політичного шару (кодова книга v2): Excel без назв каналів і без міток моделей.

    python -m prizma.annotate.author_form_v2 export   # C:\\prizma\\data\\annotation\\author_check_v2_political.xlsx
    python -m prizma.annotate.author_form_v2 import   # заповнена форма → annotations_v2 (annotator=author)

100 постів із вибірки political_v2 («сліпі» тексти), випадковий порядок. Для зручності — випадні списки:
relevant (0/1), наративи N1–N10 («x»), тон щодо кожної мішені A1–A10 («-», «0», «+»; порожньо — актор не є мішенню).
"""
from __future__ import annotations

import json
import sys

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from prizma.annotate import political as P
from prizma.annotate.core import NARRATIVES, NARR_UK
from prizma.config import DATA_DIR, REPORTS_DIR

RUN = "political_v2"
FORM = DATA_DIR / "annotation" / "author_check_v2_political.xlsx"
KEY = REPORTS_DIR / "m7_political" / RUN / "author_form_key.csv"

HOWTO = [
    "СЛІПА ПЕРЕВІРКА РОЗМІТКИ — ПОЛІТИЧНИЙ ШАР (кодова книга v2)",
    "",
    "Що це: 100 постів без назв каналів. Ваші відповіді порівнюються з розміткою мовних моделей (Claude, Qwen3) —",
    "так перевіряється, чи можна довіряти їхній розмітці. Пишіть так, як вважаєте самі; моделей не бачите і не маєте бачити.",
    "",
    "Для кожного рядка аркуша «розмітка»:",
    "1. relevant: 1 — пост політичний (влада, війна, безпека, міжнародні відносини, корупція…), 0 — ні (погода, спорт, реклама…).",
    "   Якщо 0 — решту рядка лишайте порожньою.",
    "2. N1–N10: поставте «x» у колонці наративу, якщо пост його ПРОСУВАЄ (не просто згадує). Зазвичай — жодного.",
    "3. A1–A10: якщо пост ОЦІНЮЄ актора (хвалить, звинувачує, висміює, захищає або повідомляє про нього як головну дійову особу),",
    "   виберіть тон: «-» негативний, «0» нейтральний (факт, цитата з дистанцією), «+» позитивний. Інакше — порожньо.",
    "   Не більше 3 мішеней на пост. Актор, згаданий лише як джерело цитати («— заявив …»), мішенню не є.",
    "4. Сумніваєтеся — не ставте (краще порожньо, ніж вгадувати).",
    "",
    "Мішені: " + "; ".join(f"{k} — {v}" for k, v in P.ACTOR_UK.items()),
    "Наративи: " + "; ".join(f"{k} — {v}" for k, v in NARR_UK.items()),
    "Повні визначення й приклади — аркуш «кодова книга».",
    "",
    "Можна заповнювати частинами: збережіть файл (Ctrl+S) і продовжіть пізніше. Час ≈ 1–1,5 год.",
    "Коли закінчите — збережіть і закрийте файл, скажіть Claude «форму заповнив».",
]


def export(n: int = 100, seed: int = 2026, force: bool = False) -> int:
    if FORM.exists() and not force:
        raise FileExistsError(f"Форма вже існує: {FORM}. Щоб не стерти заповнене, нову не створюю (перезаписати: export --force).")
    ids = pd.read_csv(REPORTS_DIR / "m7_political" / RUN / "sample_ids.csv")
    texts = {}
    with open(DATA_DIR / "annotation" / f"{RUN}_texts.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line); texts[r["idx"]] = r["text"]
    s = ids.sample(n=n, random_state=seed).reset_index(drop=True)
    form = pd.DataFrame({"№": range(1, n + 1), "текст поста": [texts[i][:2000] for i in s.idx], "relevant": "",
                         **{c: "" for c in NARRATIVES}, **{c: "" for c in P.ACTORS}, "коментар": ""})
    FORM.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(FORM, engine="openpyxl") as xw:
        pd.DataFrame({"інструкція": HOWTO}).to_excel(xw, sheet_name="інструкція", index=False)
        form.to_excel(xw, sheet_name="розмітка", index=False)
        pd.DataFrame({"кодова книга v2": P.codebook_text().splitlines()}).to_excel(xw, sheet_name="кодова книга", index=False)
        ws = xw.sheets["розмітка"]
        ws.column_dimensions["B"].width = 90
        ws.freeze_panes = "C2"
        for row in ws.iter_rows(min_row=2, min_col=2, max_col=2):
            row[0].alignment = Alignment(wrap_text=True, vertical="top")
        last = n + 1
        cols = {c.value: c.column_letter for c in ws[1]}
        rel = DataValidation(type="list", formula1='"0,1"', allow_blank=True)
        nar = DataValidation(type="list", formula1='"x"', allow_blank=True)
        tone = DataValidation(type="list", formula1='"-,0,+"', allow_blank=True)
        for dv in (rel, nar, tone):
            ws.add_data_validation(dv)
        rel.add(f"{cols['relevant']}2:{cols['relevant']}{last}")
        for c in NARRATIVES:
            nar.add(f"{cols[c]}2:{cols[c]}{last}"); ws.column_dimensions[cols[c]].width = 5
        fill = PatternFill("solid", fgColor="FFF4C2")
        for c in P.ACTORS:
            tone.add(f"{cols[c]}2:{cols[c]}{last}"); ws.column_dimensions[cols[c]].width = 5
            ws[f"{cols[c]}1"].fill = fill
        for cell in ws[1]:
            cell.font = Font(bold=True)
        xw.sheets["інструкція"].column_dimensions["A"].width = 140
    KEY.parent.mkdir(parents=True, exist_ok=True)
    s[["channel", "msg_id"]].assign(**{"№": range(1, n + 1)}).to_csv(KEY, index=False)
    return n


def import_form() -> int:
    f = pd.read_excel(FORM, sheet_name="розмітка").merge(pd.read_csv(KEY), on="№").dropna(subset=["relevant"])
    rows = []
    for r in f.to_dict("records"):
        rel = int(r["relevant"])
        tg = [{"actor": a, "tone": "T" + str(r[a]).strip()} for a in P.ACTORS
              if rel and str(r[a]).strip() in ("-", "0", "+", "0.0")]
        for t in tg:
            t["tone"] = t["tone"].replace("T0.0", "T0")
        rows.append({"channel": r["channel"], "msg_id": r["msg_id"], **P.normalize({
            "relevant": rel, "narratives": [c for c in NARRATIVES if str(r[c]).strip().lower() in ("x", "х", "1", "1.0")],
            "targets": tg, "rationale": None if pd.isna(r["коментар"]) else str(r["коментар"])})})
    con = P.connect()
    n = P.save_labels(con, rows, "author", "author")
    con.close()
    return n


if __name__ == "__main__":
    if sys.argv[1:2] == ["export"]:
        print(f"Форма: {FORM} ({export(force='--force' in sys.argv)} постів)")
    elif sys.argv[1:2] == ["import"]:
        print(f"Завантажено відповідей автора: {import_form()}")
    else:
        print(__doc__)

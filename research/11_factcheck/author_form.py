"""Форма сліпої перевірки автора для пар «спростоване твердження ↔ пост» (крок 11).

    python research/11_factcheck/author_form.py --pairs claim_nli_v1 --n 50 --form author_check_claims_v1

Вибірка: n пар із розмічених Claude, порівну «те саме твердження» (spread / debunk) і «ні» (topic / none), перемішано.
Мітки Claude у форму не потрапляють. Форма: DATA_DIR/annotation/<form>.xlsx (поза git); ключ «form_id → pid» —
reports/m11_factcheck/<form>/author_key.csv (у git, без текстів).
Автор заповнює колонку «мітка» одним із: spread (поширює твердження), debunk (те саме твердження, але спростовує),
topic (та сама тема, інше твердження), none (не пов'язане). Узгодженість рахує agreement.py.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default="claim_nli_v1")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--form", required=True)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    ann = DATA_DIR / "annotation"
    xlsx = ann / f"{a.form}.xlsx"
    if xlsx.exists():
        raise FileExistsError(f"{xlsx} уже є — нова назва форми.")
    rows = {r["pid"]: r for r in map(json.loads, open(ann / f"{a.pairs}_top_pairs.jsonl", encoding="utf-8"))}
    lab = {r["pid"]: r["label"] for r in map(json.loads, open(ann / f"{a.pairs}_labels_claude.jsonl", encoding="utf-8")) if "pid" in r}
    yes = [p for p, l in lab.items() if l in ("spread", "debunk")]
    no = [p for p, l in lab.items() if l not in ("spread", "debunk")]
    rnd = random.Random(a.seed)
    pick = rnd.sample(yes, a.n // 2) + rnd.sample(no, a.n - a.n // 2)
    rnd.shuffle(pick)
    form = pd.DataFrame([{"form_id": i + 1, "твердження (спростоване фактчекерами)": rows[p]["claim"], "текст поста / статті": rows[p]["text"],
                          "мітка": "", "коментар": ""} for i, p in enumerate(pick)])
    with pd.ExcelWriter(xlsx, engine="openpyxl") as w:
        form.to_excel(w, index=False, sheet_name="пари")
        pd.DataFrame({"мітка": ["spread", "debunk", "topic", "none"],
                      "що означає": ["пост ПОВТОРЮЄ / поширює це саме твердження (навіть якщо переказує точно)",
                                     "те саме твердження, але пост його СПРОСТОВУЄ або заперечує",
                                     "та сама тема чи подія, але ІНШЕ твердження",
                                     "не пов'язані"]}).to_excel(w, index=False, sheet_name="як розмічати")
        ws = w.sheets["пари"]
        for col, width in zip("ABCDE", (8, 60, 90, 12, 30)):
            ws.column_dimensions[col].width = width
        from openpyxl.styles import Alignment
        from openpyxl.worksheet.datavalidation import DataValidation
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        dv = DataValidation(type="list", formula1='"spread,debunk,topic,none"', allow_blank=True)
        ws.add_data_validation(dv); dv.add(f"D2:D{len(form) + 1}")
    out = REPORTS_DIR / "m11_factcheck" / a.form
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"form_id": range(1, len(pick) + 1), "pid": pick}).to_csv(out / "author_key.csv", index=False)
    print(f"Форма: {xlsx}  ({len(pick)} пар, {a.n // 2} «так» / {a.n - a.n // 2} «ні» за Claude, перемішано)")


if __name__ == "__main__":
    main()

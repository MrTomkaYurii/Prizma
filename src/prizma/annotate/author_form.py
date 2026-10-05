"""Форма сліпої перевірки для автора: Excel без назв каналів і без міток моделей.

    python -m prizma.annotate.author_form export   # створює C:\\prizma\\data\\annotation\\author_check_v1.xlsx
    python -m prizma.annotate.author_form import   # зчитує заповнену форму в таблицю annotations (annotator=author)
"""
from __future__ import annotations

import sys

import pandas as pd
from openpyxl.styles import Alignment

from prizma.annotate import core
from prizma.collect import store
from prizma.config import DATA_DIR, REPORTS_DIR

FORM = DATA_DIR / "annotation" / "author_check_v1.xlsx"


def export(n: int = 200, seed: int = 2026, force: bool = False) -> pd.DataFrame:
    if FORM.exists() and not force:
        raise FileExistsError(f"Форма вже існує: {FORM}. Щоб не стерти заповнене, нову не створюю "
                              "(перезаписати: export --force).")
    ids = pd.read_csv(REPORTS_DIR / "m5_narratives" / "sample_ids.csv")
    s = ids.merge(store.load_posts(), on=["channel", "msg_id"], how="left")
    # пропорційно до груп каналів, у випадковому порядку (щоб не вгадувати джерело за сусідніми постами)
    s = s.sample(n=n, random_state=seed).reset_index(drop=True)
    form = pd.DataFrame({"form_id": range(1, n + 1), "text": s["text"], "relevant": "",
                         **{c: "" for c in core.NARRATIVES}, "коментар": ""})
    key = s[["channel", "msg_id"]].assign(form_id=range(1, n + 1))
    FORM.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(FORM, engine="openpyxl") as xw:
        form.to_excel(xw, sheet_name="розмітка", index=False)
        pd.DataFrame({"кодова книга": core.codebook_text().splitlines()}).to_excel(
            xw, sheet_name="кодова книга", index=False)
        ws = xw.sheets["розмітка"]
        ws.column_dimensions["B"].width = 100
        for row in ws.iter_rows(min_row=2, min_col=2, max_col=2):
            row[0].alignment = Alignment(wrap_text=True, vertical="top")
    key.to_csv(REPORTS_DIR / "m5_narratives" / "author_form_key.csv", index=False)
    return form


def import_form() -> int:
    f = pd.read_excel(FORM, sheet_name="розмітка")
    key = pd.read_csv(REPORTS_DIR / "m5_narratives" / "author_form_key.csv")
    f = f.merge(key, on="form_id").dropna(subset=["relevant"])
    rows = [{"channel": r.channel, "msg_id": r.msg_id, "relevant": int(r.relevant),
             "narratives": [c for c in core.NARRATIVES if str(getattr(r, c)).strip() in ("1", "1.0", "x", "х")],
             "rationale": None if pd.isna(r.коментар) else str(r.коментар)} for r in f.itertuples()]
    con = core.connect()
    n = core.save_labels(con, rows, "author", "author")
    con.close()
    return n


if __name__ == "__main__":
    if sys.argv[1:2] == ["export"]:
        try:
            print(f"Форма: {FORM} ({len(export(force='--force' in sys.argv))} постів)")
        except FileExistsError as e:
            print(e)
    elif sys.argv[1:] == ["import"]:
        print(f"Імпортовано міток автора: {import_form()}")
    else:
        print(__doc__)

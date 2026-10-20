"""Етап 5: вибірка абзаців статей для перевірки перенесення моделей «пост → стаття».

    python research/10_online_media/sample_paragraphs.py --run transfer_v1

Відбір: 200 абзаців із різних статей (по одному абзацу зі статті) — 100 білий список ІМІ, 50 без мітки, 50 санкційні;
усередині групи — порівну з кожного сайту; абзаци 150–900 символів без службових рядків («Підписуйтесь», «Читайте
також»). Мова — природна для сайту (для сайтів з двома мовами беремо обидві версії, як вони є в корпусі).
Тексти «сліпі»: прибрано назви й адреси сайтів реєстру, щоб розмітник не знав джерела; порядок перемішано.

Вихід:
  reports/m10_online_media/<run>/sample_ids.csv — idx, сайт, стаття, абзац, група, мова (у git, без текстів);
  DATA_DIR/annotation/<run>_texts.jsonl — idx, text (поза git: тексти статей);
  DATA_DIR/annotation/author_check_<run>.xlsx — форма сліпої перевірки автора: 50 абзаців, 10 технік (поза git);
  reports/m10_online_media/<run>/author_key.csv — відповідність рядка форми й idx (у git).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.collect.web_news import DB_PATH  # noqa: E402
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

QUOTA = {"imi_white": 100, "unlabeled": 50, "sanctioned": 50}
SERVICE = re.compile(r"підписуйтесь|подписывайтесь|читайте також|читайте также|джерело:|источник:|фото:|відео:|"
                     r"telegram|instagram|facebook|youtube|tiktok|реклама", re.I)
TECHNIQUES = {  # порядок і назви — як у застосунку (Domain/Catalog/Technique)
    "appeal_to_fear": "Апеляція до страху", "fud": "Страх, невизначеність, сумнів", "loaded_language": "Емоційна лексика",
    "euphoria": "Ейфорія", "glittering_generalities": "Блискучі узагальнення", "bandwagon": "Ефект натовпу",
    "cliche": "Кліше", "cherry_picking": "Вибіркові факти", "whataboutism": "«А у вас...»", "straw_man": "Солом'яне опудало",
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--author", type=int, default=50, help="скільки абзаців у формі сліпої перевірки автора")
    a = ap.parse_args()

    out = REPORTS_DIR / "m10_online_media" / a.run
    texts_path = DATA_DIR / "annotation" / f"{a.run}_texts.jsonl"
    form_path = DATA_DIR / "annotation" / f"author_check_{a.run}.xlsx"
    if (out / "sample_ids.csv").exists():
        raise FileExistsError(f"Вибірка {a.run} уже є — нову назву запуску, щоб не перезаписати розмітку.")

    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    sites = pd.read_sql("SELECT handle, title, grp, url FROM channels", con)
    pars = pd.read_sql("SELECT a.channel, a.msg_id, a.idx AS par_idx, a.text, p.lang FROM article_paragraphs a "
                       "JOIN posts p ON p.channel = a.channel AND p.msg_id = a.msg_id "
                       "WHERE length(a.text) BETWEEN 150 AND 900 AND p.lang IN ('uk', 'ru')", con)
    pars = pars[~pars.text.str.contains(SERVICE)].merge(sites[["handle", "grp"]], left_on="channel", right_on="handle")
    print(f"Кандидатів-абзаців: {len(pars):,}")

    rows = []
    for grp, n in QUOTA.items():
        g = pars[pars.grp == grp]
        per_site = -(-n // g.channel.nunique())                       # округлення вгору
        one = g.sample(frac=1, random_state=a.seed).drop_duplicates(["channel", "msg_id"])   # абзац на статтю
        pick = one.groupby("channel", group_keys=False).head(per_site).sample(frac=1, random_state=a.seed).head(n)
        rows.append(pick)
        print(f"  {grp}: {len(pick)} абзаців з {pick.channel.nunique()} сайтів; мови {pick.lang.value_counts().to_dict()}")
    s = pd.concat(rows).sample(frac=1, random_state=a.seed).reset_index(drop=True)
    s["idx"] = range(1, len(s) + 1)

    # «сліпі» тексти: без назв і доменів сайтів
    names = [re.escape(t) for t in sites.title.dropna() if len(t) >= 3] + \
            [re.escape(h.split(":")[1]) for h in sites.handle] + [re.escape(h.split(":")[1].split(".")[0]) for h in sites.handle]
    rx = re.compile(r"\b(" + "|".join(sorted(set(names), key=len, reverse=True)) + r")\b", re.I)
    s["blind"] = s.text.map(lambda t: rx.sub("[джерело]", t))

    out.mkdir(parents=True, exist_ok=True)
    s[["idx", "channel", "msg_id", "par_idx", "grp", "lang"]].to_csv(out / "sample_ids.csv", index=False)
    texts_path.parent.mkdir(parents=True, exist_ok=True)
    with open(texts_path, "w", encoding="utf-8") as f:
        for r in s.itertuples():
            f.write(json.dumps({"idx": r.idx, "text": r.blind}, ensure_ascii=False) + "\n")

    # форма автора: перші N абзаців перемішаної вибірки, без групи, мови й сайту
    au = s.head(a.author).reset_index(drop=True)
    form = pd.DataFrame({"form_id": range(1, len(au) + 1), "text": au.blind, **{name: "" for name in TECHNIQUES.values()},
                         "коментар": ""})
    form.to_excel(form_path, index=False)
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment
    wb = load_workbook(form_path)
    ws = wb.active
    ws.column_dimensions["B"].width = 90
    for row in ws.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "C2"
    wb.save(form_path)
    au.assign(form_id=range(1, len(au) + 1))[["form_id", "idx"]].to_csv(out / "author_key.csv", index=False)
    (out / "README.md").write_text(
        f"# Вибірка {a.run}\n\n200 абзаців статей (ІМІ 100 / без мітки 50 / санкційні 50), по одному на статтю, сліпі тексти.\n"
        f"Тексти: `{texts_path}` (поза git). Форма автора ({a.author} абзаців, 10 технік, 1 — є, порожньо — немає): "
        f"`{form_path}`. Відповідність форми: `author_key.csv`.\n", encoding="utf-8")
    print(f"Готово: {len(s)} абзаців → {texts_path}; форма автора → {form_path}")


if __name__ == "__main__":
    main()

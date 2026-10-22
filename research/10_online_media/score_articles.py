"""Етап 4: оцінювання статей сайтів власними моделями — по абзацах (+ заголовок окремо) і зведення на статтю.

Моделі ті самі, що в живому конвеєрі (`prizma.service.models.Models`): техніки — Gemma 2-2B + LoRA з перекладами,
підсвітка — XLM-R, політичний шар — ансамбль XLM-R. Донавчання НЕ робимо: спершу вимірюємо, як моделі, навчені на
коротких постах, поводяться на статтях (етапи 5–6 плану).

Чому по абзацах: моделі бачать ≈ 512 токенів, стаття довша; абзац за довжиною близький до поста Telegram.
Заголовок (idx = −1) — окремо: заголовки часто «клікбейтні», їх внесок треба бачити окремо.

Зведення на статтю (таблиця `article_scores`):
  k1_max   — найбільша ймовірність техніки серед абзаців (аналог k1 поста; росте з довжиною статті!);
  k1_mean  — середня по абзацах k1 (не залежить від довжини);
  share_tech — частка абзаців, де виявлено хоч одну техніку (за порогами моделі);
  k1_title — k1 заголовка.
Яке зведення брати для SQI — вирішує етап 5 (порівняння з парами «пост каналу ↔ стаття сайту»).

Запуск:  python research/10_online_media/score_articles.py --run articles_scores_v1 [--limit 200]
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.collect.web_news import DB_PATH  # noqa: E402
from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.service.articles import SCHEMA, score_chunk, unscored  # noqa: E402  (спільне з живим циклом сайтів)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--limit", type=int, default=0, help="макс. статей (для проби)")
    ap.add_argument("--newest", action="store_true", help="спершу найсвіжіші статті (для застосунку)")
    ap.add_argument("--batch", type=int, default=64, help="абзаців за один виклик моделей")
    ap.add_argument("--tech-model", default=None, help="запуск моделі технік (інакше — основна модель сервісу)")
    ap.add_argument("--max-par", type=int, default=40, help="макс. абзаців на статтю (дуже довгі лонгріди обрізаємо)")
    a = ap.parse_args()

    con = sqlite3.connect(DB_PATH, timeout=120)
    con.executescript(SCHEMA)
    todo = unscored(con, a.run, a.newest, a.limit)
    print(f"Статей до оцінювання: {len(todo)}", flush=True)
    if not todo:
        return

    if a.tech_model:
        os.environ["PRIZMA_TECH_MODEL"] = a.tech_model
    from prizma.service.models import Models
    m = Models()
    t0, done = time.time(), 0
    for b in range(0, len(todo), 16):                      # 16 статей → кілька десятків абзаців за раз
        chunk = todo[b:b + 16]
        score_chunk(con, chunk, m.analyze, a.run, a.max_par, a.batch)
        done += len(chunk)
        if done % 320 < 16:
            el = time.time() - t0
            print(f"  {done}/{len(todo)} статей · {el / 60:.1f} хв · ≈ {el / done * (len(todo) - done) / 60:.0f} хв лишилось", flush=True)

    # підсумок по сайтах і групах
    import pandas as pd
    df = pd.read_sql("SELECT s.*, c.grp, p.lang, p.source FROM article_scores s JOIN channels c ON c.handle = s.channel "
                     "JOIN posts p ON p.channel = s.channel AND p.msg_id = s.msg_id WHERE s.run = ?", con, params=(a.run,))
    cols = ["k1_max", "k1_mean", "share_tech", "k1_title", "n_par", "relevant_p"]
    out = REPORTS_DIR / "m10_online_media" / a.run
    out.mkdir(parents=True, exist_ok=True)
    summary = {"run": a.run, "articles": len(df), "minutes": round((time.time() - t0) / 60, 1),
               "models": m.version, "by_group": df.groupby("grp")[cols].mean().round(4).to_dict(orient="index"),
               "by_group_lang": df.groupby(["grp", "lang"])[cols].mean().round(4).reset_index().to_dict(orient="records"),
               "by_site": df.groupby("channel")[cols].mean().round(4).to_dict(orient="index")}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary["by_group"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

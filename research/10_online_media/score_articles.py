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

SCHEMA = """
CREATE TABLE IF NOT EXISTS paragraph_scores (
    channel TEXT, msg_id INTEGER, idx INTEGER, run TEXT,
    lang TEXT, k1 REAL, techniques TEXT, detected TEXT, spans TEXT,
    relevant_p REAL, narr_p REAL, narratives TEXT, targets TEXT,
    PRIMARY KEY (channel, msg_id, idx, run)
);
CREATE TABLE IF NOT EXISTS article_scores (
    channel TEXT, msg_id INTEGER, run TEXT,
    n_par INTEGER, k1_max REAL, k1_mean REAL, share_tech REAL, k1_title REAL,
    tech_max TEXT,            -- {техніка: max ймовірність по абзацах}
    detected TEXT,            -- техніки, виявлені хоча б в одному абзаці
    relevant_p REAL,          -- max політичність по абзацах
    PRIMARY KEY (channel, msg_id, run)
);
"""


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
    todo = con.execute(
        "SELECT p.channel, p.msg_id, p.title FROM posts p WHERE NOT EXISTS (SELECT 1 FROM article_scores s "
        "WHERE s.channel = p.channel AND s.msg_id = p.msg_id AND s.run = ?) ORDER BY p.date" + (" DESC" if a.newest else "") +
        (f" LIMIT {a.limit}" if a.limit else ""), (a.run,)).fetchall()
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
        items = []                                          # (channel, msg_id, idx, text)
        for ch, mid, title in chunk:
            if title:
                items.append((ch, mid, -1, title))
            for idx, txt in con.execute("SELECT idx, text FROM article_paragraphs WHERE channel=? AND msg_id=? "
                                        "ORDER BY idx LIMIT ?", (ch, mid, a.max_par)):
                items.append((ch, mid, idx, txt))
        res = []
        for i in range(0, len(items), a.batch):
            res += m.analyze([x[3] for x in items[i:i + a.batch]])
        con.executemany(
            "INSERT OR REPLACE INTO paragraph_scores VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(ch, mid, idx, a.run, r["lang"], r["k1"], json.dumps(r["techniques"]), json.dumps(r["detected"], ensure_ascii=False),
              json.dumps(r["spans"], ensure_ascii=False), r["relevant_p"], r["narr_p"],
              json.dumps(r["narratives"]), json.dumps(r["targets"], ensure_ascii=False))
             for (ch, mid, idx, _), r in zip(items, res)])
        agg = []
        for ch, mid, _ in chunk:
            rs = [(idx, r) for (c2, m2, idx, _), r in zip(items, res) if (c2, m2) == (ch, mid)]
            body = [r for idx, r in rs if idx >= 0]
            title = [r for idx, r in rs if idx < 0]
            if not body:
                continue
            k1 = np.array([r["k1"] for r in body])
            tech_max = {t: max(r["techniques"][t] for r in body) for t in body[0]["techniques"]}
            det = sorted({x for r in body for x in r["detected"]})
            agg.append((ch, mid, a.run, len(body), float(k1.max()), float(k1.mean()),
                        float(np.mean([bool(r["detected"]) for r in body])), title[0]["k1"] if title else None,
                        json.dumps(tech_max), json.dumps(det, ensure_ascii=False),
                        float(max(r["relevant_p"] for r in body))))
        con.executemany("INSERT OR REPLACE INTO article_scores VALUES (?,?,?,?,?,?,?,?,?,?,?)", agg)
        con.commit()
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

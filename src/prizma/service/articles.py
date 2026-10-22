"""Статті сайтів і спростування фактчекерів: оцінювання по абзацах і рядки для бази застосунку.

Спільне для пакетних скриптів (research/10_online_media/score_articles.py, research/08_app/export_web_factcheck.py)
і живого циклу сайтів (prizma.service.web_live) — щоб живі й пакетні результати мали однаковий формат.

Оцінювання (`score_articles`): кожен абзац (+ заголовок окремо, idx = −1) — моделями сервісу; результати —
у `paragraph_scores`, зведення на статтю — у `article_scores` (k1_max, k1_mean, share_tech, k1_title, …).
Рядок застосунку (`article_news`): текст = абзаци через порожній рядок, фрагменти підсвітки зсунуто на позицію абзацу,
техніки — максимум по абзацах, назва — без суфікса сайту («… | УНІАН»).
"""
from __future__ import annotations

import json
import re
import sqlite3

import numpy as np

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


def unscored(con: sqlite3.Connection, run: str, newest: bool = False, limit: int = 0) -> list[tuple]:
    """Статті (channel, msg_id, title), яких ще немає в article_scores цього запуску."""
    return con.execute(
        "SELECT p.channel, p.msg_id, p.title FROM posts p WHERE NOT EXISTS (SELECT 1 FROM article_scores s "
        "WHERE s.channel = p.channel AND s.msg_id = p.msg_id AND s.run = ?) ORDER BY p.date" + (" DESC" if newest else "") +
        (f" LIMIT {int(limit)}" if limit else ""), (run,)).fetchall()


def score_chunk(con: sqlite3.Connection, chunk: list[tuple], analyze, run: str, max_par: int = 40, batch: int = 64) -> int:
    """Оцінює статті `chunk` [(channel, msg_id, title)] по абзацах і записує paragraph_scores + article_scores.
    `analyze(texts) -> list[dict]` — Models.analyze (з потрібною моделлю технік). Повертає кількість зведених статей."""
    items = []                                          # (channel, msg_id, idx, text)
    for ch, mid, title in chunk:
        if title:
            items.append((ch, mid, -1, title))
        for idx, txt in con.execute("SELECT idx, text FROM article_paragraphs WHERE channel=? AND msg_id=? "
                                    "ORDER BY idx LIMIT ?", (ch, mid, max_par)):
            items.append((ch, mid, idx, txt))
    res = []
    for i in range(0, len(items), batch):
        res += analyze([x[3] for x in items[i:i + batch]])
    con.executemany(
        "INSERT OR REPLACE INTO paragraph_scores VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(ch, mid, idx, run, r["lang"], r["k1"], json.dumps(r["techniques"]), json.dumps(r["detected"], ensure_ascii=False),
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
        agg.append((ch, mid, run, len(body), float(k1.max()), float(k1.mean()),
                    float(np.mean([bool(r["detected"]) for r in body])), title[0]["k1"] if title else None,
                    json.dumps(tech_max), json.dumps(det, ensure_ascii=False),
                    float(max(r["relevant_p"] for r in body))))
    con.executemany("INSERT OR REPLACE INTO article_scores VALUES (?,?,?,?,?,?,?,?,?,?,?)", agg)
    con.commit()
    return len(agg)


# ---------- рядки бази застосунку ----------

SITE_SUFFIX = re.compile(r"\s+[-|—–]\s+([^-|—–]{2,40})$")
VERDICT_PREFIX = re.compile(r"^\s*(фейк|фотофейк|відеофейк|маніпуляція|неправда|напівправда|правда|перебільшення|"
                            r"манипуляция|полуправда|fake|manipulation)\s*[:.\-–—]\s*", re.I)
NEWS_COLS = ["id", "channel", "msg_id", "date", "text", "views", "lang", "techniques", "detected", "spans", "k1",
             "relevant_p", "narr_p", "narratives", "targets", "kind", "title", "url"]
REF_COLS = ["id", "factchecker", "date", "title", "claim", "verdict", "url", "lang", "alt_url", "lead"]


LEAD_CHARS = 1000


def lead(title: str | None, text: str | None, n: int = LEAD_CHARS) -> str:
    """Лід статті — заголовок + перші n символів тексту (як research/10_online_media/score_article_targets.py)."""
    t = re.sub(r"\s+", " ", text or "").strip()
    return ((title or "").strip() + "\n" + t[:n]).strip()


def clean_title(title: str | None, channel: str, site_title: str) -> str | None:
    """«… - Ґрати», «… | УНІАН» → без назви сайту (лише якщо суфікс — справді назва сайту)."""
    m_ = SITE_SUFFIX.search(title or "")
    if m_ and (site_title in m_.group(1).lower() or channel.split(":")[1].split(".")[0] in m_.group(1).lower()):
        return title[: m_.start()].strip()
    return title


def article_news(web: sqlite3.Connection, row: tuple, run: str, site_titles: dict, ath: dict | None = None) -> dict:
    """Рядок таблиці news застосунку для статті. row = (channel, msg_id, date, title, url, lang, tech_max, detected, k1_max,
    relevant_p) з article_scores; ath — пороги технік для статей (інакше — як виявила модель у кожному абзаці)."""
    ch, mid, date, title, url, lang, tech, det, k1, rel = row
    pars = web.execute("SELECT ps.idx, ap.text, ps.spans, ps.narratives, ps.targets, ps.techniques, ps.detected FROM paragraph_scores ps "
                       "JOIN article_paragraphs ap ON ap.channel = ps.channel AND ap.msg_id = ps.msg_id AND ap.idx = ps.idx "
                       "WHERE ps.channel = ? AND ps.msg_id = ? AND ps.run = ? AND ps.idx >= 0 ORDER BY ps.idx",
                       (ch, mid, run)).fetchall()
    text, spans, narr, targ, off, dets = "", [], {}, {}, 0, set()
    for _, ptxt, sp, nj, tj, tjson, dj in pars:
        # техніки абзацу: за порогами для статей (якщо задано), інакше — як оцінила модель
        dets |= {t for t, p in json.loads(tjson).items() if p >= ath[t]} if ath else set(json.loads(dj))
        if text:
            text += "\n\n"
            off = len(text)
        text += ptxt
        spans += [[s[0] + off, s[1] + off] + s[2:] for s in json.loads(sp)]
        for x in json.loads(nj):
            narr[x["code"]] = max(narr.get(x["code"], 0), x["p"])
        for x in json.loads(tj):
            if x["p"] > targ.get(x["actor"], {}).get("p", 0):
                targ[x["actor"]] = x
    return {"id": f"{ch}/{mid}", "channel": ch, "msg_id": mid, "date": date, "text": text, "views": 0, "lang": lang,
            "techniques": tech, "detected": ",".join(sorted(dets)), "spans": json.dumps(spans, ensure_ascii=False),
            "k1": k1, "relevant_p": rel, "narr_p": max(narr.values(), default=0.0),
            "narratives": json.dumps([{"code": k, "p": v} for k, v in narr.items()]),
            "targets": json.dumps(list(targ.values()), ensure_ascii=False),
            "kind": "web", "title": clean_title(title, ch, site_titles.get(ch, "")), "url": url}


ARTICLE_SQL = ("SELECT p.channel, p.msg_id, p.date, p.title, p.url, p.lang, s.tech_max, s.detected, s.k1_max, s.relevant_p "
               "FROM posts p JOIN article_scores s ON s.channel = p.channel AND s.msg_id = p.msg_id AND s.run = ?")


def site_titles(web: sqlite3.Connection) -> dict:
    return {h: (t or "").lower() for h, t in web.execute("SELECT handle, title FROM channels")}


def refutation(fc: sqlite3.Connection, row: tuple) -> dict:
    """Рядок таблиці refutations застосунку. row = (channel, msg_id, date, title, url, lang, verdict, alt_url)
    з refutations.sqlite; твердження = заголовок без вердикту, «лід» — перший абзац."""
    ch, mid, date, title, url, lang, verdict, alt = row
    first = fc.execute("SELECT text FROM article_paragraphs WHERE channel=? AND msg_id=? ORDER BY idx LIMIT 1",
                       (ch, mid)).fetchone()
    claim = VERDICT_PREFIX.sub("", title or "").split(" | ")[0].strip()
    return {"id": f"{ch}/{mid}", "factchecker": ch, "date": date, "title": (title or "").split(" | ")[0],
            "claim": claim, "verdict": verdict, "url": url, "lang": lang, "alt_url": alt,
            "lead": (first[0] if first else "")[:600]}


REFUTATION_SQL = "SELECT channel, msg_id, date, title, url, lang, verdict, alt_url FROM posts WHERE source != 'alt'"

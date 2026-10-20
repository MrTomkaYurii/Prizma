"""Нова версія бази застосунку з онлайн-виданнями й перевіркою тверджень (кроки 10–11).

Бере найновішу `app_vN.sqlite`, копіює її в `app_v{N+1}.sqlite` (стару не змінюємо — правило «нова назва») і додає:
  • sources: сайти з `articles.sqlite` (колонка kind = 'web'; SQI сайтів ще не обчислено — етап 8 кроку 10);
  • news: статті, для яких уже є оцінки моделей (`article_scores`): текст = абзаци через порожній рядок,
    фрагменти підсвітки зсунуто на позицію абзацу, техніки — максимум по абзацах, заголовок і адреса — окремо;
  • refutations: спростування фактчекерів з `refutations.sqlite` (твердження = заголовок без вердикту);
  • claim_matches: ПРОТОТИП пошуку збігів «пост/стаття ↔ спростування» — косинусна схожість ембедінгів
    multilingual-e5 і поріг. Поріг ще не відкалібровано на розмітці (етап 5 кроку 11) — застосунок це позначає.

Запуск:  python research/08_app/export_web_factcheck.py --scores articles_scores_v1 --threshold 0.88
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

APP_DIR = DATA_DIR / "app"
WEB_DB = DATA_DIR / "web" / "articles.sqlite"
FC_DB = DATA_DIR / "factcheck" / "refutations.sqlite"
VERDICT_PREFIX = re.compile(r"^\s*(фейк|фотофейк|відеофейк|маніпуляція|неправда|напівправда|правда|перебільшення|"
                            r"манипуляция|полуправда|fake|manipulation)\s*[:.\-–—]\s*", re.I)
FALSE_VERDICTS = {"фейк", "фотофейк", "відеофейк", "маніпуляція", "неправда", "манипуляция", "fake", "manipulation"}
STOP = set("який яка яке які що щоб також через після перед може можуть буде були було його свого своєї "
           "который которая которые что чтобы также после перед может могут будет были было его своего".split())


def stems(t: str) -> set[str]:
    """Основи змістових слів (перші 5 літер слів із ≥ 5 літер) — грубе зіставлення без морфології."""
    return {w[:5] for w in re.findall(r"[а-яіїєґё]{5,}", t.lower()) if w not in STOP}


def overlap(claim: str, text: str) -> float:
    """Частка основ твердження, що є в тексті: відрізняє «те саме твердження» від «та сама тема» (грубо, лише однією мовою)."""
    a = stems(claim)
    return len(a & stems(text)) / len(a) if a else 0.0


SITE_SUFFIX = re.compile(r"\s+[-|—–]\s+([^-|—–]{2,40})$")
GROUP = {"imi_white": "imi_white", "unlabeled": "unlabeled", "sanctioned": "official_list"}


def newest_app() -> tuple[Path, int]:
    dbs = sorted(APP_DIR.glob("app_v*.sqlite"), key=lambda p: int(p.stem[5:]))
    return dbs[-1], int(dbs[-1].stem[5:])


def add_col(con, table, col, typ="TEXT"):
    if col not in {r[1] for r in con.execute(f"PRAGMA table_info({table})")}:
        con.execute(f'ALTER TABLE {table} ADD COLUMN "{col}" {typ}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", default="articles_scores_v1")
    ap.add_argument("--threshold", type=float, default=0.88, help="косинусна схожість e5 для збігу (не відкалібровано)")
    ap.add_argument("--min-overlap", type=float, default=0.5, help="частка основ слів твердження в тексті")
    ap.add_argument("--days", type=int, default=60, help="пости застосунку за останні N днів беруть участь у пошуку")
    ap.add_argument("--dry", action="store_true", help="лише показати найкращі збіги, базу не створювати")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    src_path, n = newest_app()
    dst_path = APP_DIR / f"app_v{n + 1}.sqlite"
    web, fc = sqlite3.connect(WEB_DB), sqlite3.connect(FC_DB)

    # ---------- статті з оцінками ----------
    arts = web.execute(
        "SELECT p.channel, p.msg_id, p.date, p.title, p.url, p.lang, s.tech_max, s.detected, s.k1_max, s.relevant_p "
        "FROM posts p JOIN article_scores s ON s.channel = p.channel AND s.msg_id = p.msg_id AND s.run = ?", (a.scores,)).fetchall()
    site_titles = {h: (t or "").lower() for h, t in web.execute("SELECT handle, title FROM channels")}
    news = []
    for ch, mid, date, title, url, lang, tech, det, k1, rel in arts:
        pars = web.execute("SELECT ps.idx, ap.text, ps.spans, ps.narratives, ps.targets FROM paragraph_scores ps "
                           "JOIN article_paragraphs ap ON ap.channel = ps.channel AND ap.msg_id = ps.msg_id AND ap.idx = ps.idx "
                           "WHERE ps.channel = ? AND ps.msg_id = ? AND ps.run = ? AND ps.idx >= 0 ORDER BY ps.idx",
                           (ch, mid, a.scores)).fetchall()
        text, spans, narr, targ, off = "", [], {}, {}, 0
        for _, ptxt, sp, nj, tj in pars:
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
        m_ = SITE_SUFFIX.search(title or "")          # «… - Ґрати», «… | УНІАН» → без назви сайту (лише якщо це назва сайту)
        if m_ and (site_titles.get(ch, "") in m_.group(1).lower() or ch.split(":")[1].split(".")[0] in m_.group(1).lower()):
            title = title[: m_.start()].strip()
        news.append({"id": f"{ch}/{mid}", "channel": ch, "msg_id": mid, "date": date, "text": text, "views": 0, "lang": lang,
                     "techniques": tech, "detected": ",".join(json.loads(det)), "spans": json.dumps(spans, ensure_ascii=False),
                     "k1": k1, "relevant_p": rel, "narr_p": max(narr.values(), default=0.0),
                     "narratives": json.dumps([{"code": k, "p": v} for k, v in narr.items()]),
                     "targets": json.dumps(list(targ.values()), ensure_ascii=False),
                     "kind": "web", "title": title, "url": url})
    print(f"Статей з оцінками ({a.scores}): {len(news)}")

    # ---------- спростування ----------
    refs = []
    for ch, mid, date, title, url, lang, verdict, alt in fc.execute(
            "SELECT channel, msg_id, date, title, url, lang, verdict, alt_url FROM posts WHERE source != 'alt'"):
        first = fc.execute("SELECT text FROM article_paragraphs WHERE channel=? AND msg_id=? ORDER BY idx LIMIT 1",
                           (ch, mid)).fetchone()
        claim = VERDICT_PREFIX.sub("", title or "").split(" | ")[0].strip()
        refs.append({"id": f"{ch}/{mid}", "factchecker": ch, "date": date, "title": (title or "").split(" | ")[0],
                     "claim": claim, "verdict": verdict, "url": url, "lang": lang, "alt_url": alt,
                     "lead": (first[0] if first else "")[:600]})
    print(f"Спростувань: {len(refs)}")

    # ---------- прототип пошуку збігів ----------
    app = sqlite3.connect(src_path)
    last = app.execute("SELECT max(date) FROM news").fetchone()[0]
    posts = app.execute("SELECT id, date, text FROM news WHERE date >= date(?, ?)", (last, f"-{a.days} days")).fetchall()
    pool = [(p[0], p[1], p[2]) for p in posts] + [(x["id"], x["date"], (x["title"] or "") + "\n" + x["text"][:1500]) for x in news]
    print(f"Постів і статей для пошуку: {len(pool)}")
    from prizma.events import EventParams, embed      # той самий e5, що й для тем (префікс «passage: »)
    ep = EventParams(max_chars=1200)
    # шукаємо лише для конкретних спростованих тверджень (вердикт «фейк» / «маніпуляція»), а не для аналітики
    cand = [i for i, r in enumerate(refs) if (r["verdict"] or "") in FALSE_VERDICTS and len(r["claim"]) >= 25]
    q = embed([refs[i]["claim"] for i in cand], ep)
    d = embed([t for _, _, t in pool], ep)
    S = q @ d.T
    matches = []
    for qi, i in enumerate(cand):
        r = refs[i]
        for j in np.argsort(-S[qi])[:10]:
            ov = overlap(r["claim"], pool[j][2])
            if S[qi, j] >= a.threshold and ov >= a.min_overlap:
                matches.append({"ref_id": r["id"], "news_id": pool[j][0], "score": round(float(S[qi, j]), 4),
                                "overlap": round(ov, 3), "after": pool[j][1] > r["date"]})
    print(f"Збігів ≥ {a.threshold}: {len(matches)} (спростувань зі збігом: {len({x['ref_id'] for x in matches})})")
    rid = {r["id"]: r for r in refs}
    tid = {p[0]: p[2] for p in pool}
    for x in sorted(matches, key=lambda x: -x["score"])[:15] + sorted(matches, key=lambda x: x["score"])[:5]:
        print(f"  {x['score']:.3f} ov={x['overlap']:.2f} | {rid[x['ref_id']]['claim'][:65]} || "
              f"{tid[x['news_id']][:85].replace(chr(10), ' ')}")
    if a.dry:
        return

    # ---------- нова база ----------
    dst = sqlite3.connect(dst_path)
    app.backup(dst)
    app.close()
    for col in ("kind", "title", "url"):
        add_col(dst, "news", col)
    add_col(dst, "sources", "kind")
    add_col(dst, "sources", "url")
    dst.execute("UPDATE news SET kind = 'telegram' WHERE kind IS NULL")
    dst.execute("UPDATE sources SET kind = 'telegram' WHERE kind IS NULL")
    sites = web.execute("SELECT c.handle, c.title, c.grp, c.ref_label, c.url, COUNT(p.msg_id) FROM channels c "
                        "LEFT JOIN posts p ON p.channel = c.handle AND p.source != 'alt' GROUP BY c.handle").fetchall()
    dst.execute("DELETE FROM sources WHERE kind = 'web'")
    dst.executemany('INSERT INTO sources (channel, title, "group", ref_label, posts, window_posts, kind, url, notes) '
                    "VALUES (?,?,?,?,?,?,'web',?,'SQI сайту ще не обчислено')",
                    [(h, t, GROUP.get(g, "unlabeled"), r, cnt, cnt, u) for h, t, g, r, u, cnt in sites])
    cols = ["id", "channel", "msg_id", "date", "text", "views", "lang", "techniques", "detected", "spans", "k1",
            "relevant_p", "narr_p", "narratives", "targets", "kind", "title", "url"]
    dst.execute("DELETE FROM news WHERE kind = 'web'")
    dst.executemany(f"INSERT INTO news ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    [[x[c] for c in cols] for x in news])
    dst.executescript("""
        DROP TABLE IF EXISTS refutations; DROP TABLE IF EXISTS claim_matches;
        CREATE TABLE refutations (id TEXT PRIMARY KEY, factchecker TEXT, date TEXT, title TEXT, claim TEXT, verdict TEXT,
                                  url TEXT, lang TEXT, alt_url TEXT, lead TEXT);
        CREATE TABLE claim_matches (ref_id TEXT, news_id TEXT, score REAL, overlap REAL, after INTEGER, PRIMARY KEY (ref_id, news_id));
    """)
    rc = ["id", "factchecker", "date", "title", "claim", "verdict", "url", "lang", "alt_url", "lead"]
    dst.executemany(f"INSERT INTO refutations VALUES ({','.join('?' * len(rc))})", [[r[c] for c in rc] for r in refs])
    dst.executemany("INSERT OR IGNORE INTO claim_matches VALUES (?,?,?,?,?)",
                    [(x["ref_id"], x["news_id"], x["score"], x["overlap"], int(x["after"])) for x in matches])
    dst.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", [
        ("web_scores_run", json.dumps(a.scores)), ("claim_match_threshold", json.dumps(a.threshold)),
        ("claim_match_model", json.dumps("intfloat/multilingual-e5-base (прототип, поріг не відкалібровано)"))])
    dst.commit()
    out = REPORTS_DIR / "m11_factcheck" / f"claim_matches_proto_{dst_path.stem}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps({"app_db": dst_path.name, "articles": len(news), "refutations": len(refs),
                                                  "pool": len(pool), "threshold": a.threshold, "matches": len(matches),
                                                  "refs_with_match": len({x['ref_id'] for x in matches})},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Готово: {dst_path}")


if __name__ == "__main__":
    main()

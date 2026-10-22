"""Нова версія бази застосунку з онлайн-виданнями й перевіркою тверджень (кроки 10–11).

Бере найновішу `app_vN.sqlite`, копіює її в `app_v{N+1}.sqlite` (стару не змінюємо — правило «нова назва») і додає:
  • sources: сайти з `articles.sqlite` (колонка kind = 'web'); SQI / SQI-E сайтів з інтервалами — зі звіту
    research/10_online_media/site_sqi.py (--site-sqi sqi_sites_v1; reports/m10_online_media/<run>/sources.csv);
  • news: статті, для яких уже є оцінки моделей (`article_scores`): текст = абзаци через порожній рядок,
    фрагменти підсвітки зсунуто на позицію абзацу, техніки — максимум по абзацах, заголовок і адреса — окремо;
  • refutations: спростування фактчекерів з `refutations.sqlite` (твердження = заголовок без вердикту);
  • claim_matches: ПРОТОТИП пошуку збігів «пост/стаття ↔ спростування» — косинусна схожість ембедінгів
    multilingual-e5 і поріг. Поріг ще не відкалібровано на розмітці (етап 5 кроку 11) — застосунок це позначає;
  • news.topic_id статей (крок 09): стаття належить темі, якщо схожість її ембедінга e5 з центроїдом постів теми ≥ порога
    (0,92 — як у кластеризації подій) і вона вийшла не раніше ніж за --topic-margin-h год до початку теми й не пізніше
    стількох годин після кінця; той самий метод, що й research/09_diffusion_graph/article_events.py (CPU, з кешем);
  • diffusion_sources + meta.diffusion_summary: корпусні показники графа поширення (build_diffusion_graph.py, --diffusion)
    — застосунок показує їх як довідку поруч із числами за вибраний період.

Запуск:  python research/08_app/export_web_factcheck.py --scores articles_scores_v1 --threshold 0.88 --diffusion diffusion_graph_v2
Лише теми статей і граф (без перерахунку оцінок і збігів, без GPU):
         python research/08_app/export_web_factcheck.py --topics-only --diffusion diffusion_graph_v2
Лише SQI сайтів (нова копія найновішої бази, без перерахунку решти):
         python research/08_app/export_web_factcheck.py --site-sqi-only --site-sqi sqi_sites_v1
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


def assign_article_topics(dst: sqlite3.Connection, threshold: float, margin_h: float, device: str = "cpu") -> dict:
    """Теми статтям: центроїд теми — нормоване середнє ембедінгів e5 її постів; стаття → найближча тема, активна в її час."""
    import pandas as pd
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "09_diffusion_graph"))
    from article_events import article_text, assign, embed_cached  # noqa: E402  (той самий метод і кеш, що й у кроці 09)
    from prizma import events as ev
    from prizma.config import CACHE_DIR

    topics = pd.read_sql('SELECT id, start, "end" FROM topics', dst).drop_duplicates("id")
    topics["start"], topics["end"] = (pd.to_datetime(topics[c], utc=True, format="ISO8601") for c in ("start", "end"))
    posts = pd.read_sql("SELECT channel, msg_id, text, topic_id FROM news WHERE kind = 'telegram' AND topic_id IS NOT NULL "
                        "AND topic_id != ''", dst)
    keys = (posts.channel + ":" + posts.msg_id.astype(str)).tolist()
    with np.load(CACHE_DIR / "events_e5_clean.npz", allow_pickle=True) as z:
        have = dict(zip(z["keys"], z["emb"]))
    miss = [i for i, k in enumerate(keys) if k not in have]
    if miss:  # пости живого конвеєра (після пакетного кешу) — рахуємо й кешуємо окремо
        new = embed_cached([keys[i] for i in miss], [ev.clean_text(posts.text[i]) or posts.text[i] for i in miss],
                           CACHE_DIR / "app_posts_e5_clean.npz", ev.EventParams(), device)
        for i, v in zip(miss, new):
            have[keys[i]] = v
    posts["e"] = [have[k] for k in keys]
    cent = posts.groupby("topic_id").e.apply(lambda s: (lambda c: c / np.linalg.norm(c))(np.mean(np.stack(s.to_list()), 0)))
    topics = topics[topics.id.isin(cent.index)].reset_index(drop=True)
    lo = (topics.start.min() - pd.Timedelta(hours=margin_h)).isoformat()
    hi = (topics.end.max() + pd.Timedelta(hours=margin_h)).isoformat()
    arts = pd.read_sql("SELECT id, channel, msg_id, date, title, text FROM news WHERE kind = 'web' AND date >= ? AND date <= ?",
                       dst, params=(lo, hi))
    arts["date"] = pd.to_datetime(arts.date, utc=True, format="ISO8601")
    E = embed_cached((arts.channel + ":" + arts.msg_id.astype(str)).tolist(),
                     [article_text(t, x[:1500]) for t, x in zip(arts.title, arts.text)],
                     CACHE_DIR / "articles_e5_lead700.npz", ev.EventParams(max_chars=700), device)
    best, sim = assign(E, arts.date, np.stack([cent[t] for t in topics.id]), topics.start, topics.end, margin_h)
    ok = sim >= threshold
    tid = topics.id.to_numpy()
    dst.execute("UPDATE news SET topic_id = NULL WHERE kind = 'web'")
    dst.executemany("UPDATE news SET topic_id = ? WHERE id = ?", [(tid[b], i) for i, b, o in zip(arts.id, best, ok) if o])
    res = {"articles_in_window": len(arts), "assigned": int(ok.sum()), "topics_with_articles": int(len(set(best[ok]))),
           "threshold": threshold, "margin_h": margin_h}
    dst.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", [
        ("article_topics", json.dumps({**res, "model": ev.EventParams().model_name,
                                        "method": "центроїд постів теми, вікно теми ± margin_h"}, ensure_ascii=False))])
    print(f"Теми статей: {res}")
    return res


def add_diffusion(dst: sqlite3.Connection, run: str) -> None:
    """Корпусні показники графа поширення (звіт build_diffusion_graph.py) — довідка для застосунку."""
    s = json.loads((REPORTS_DIR / "m9_graph" / run / "summary.json").read_text(encoding="utf-8"))
    dst.execute("DROP TABLE IF EXISTS diffusion_sources")
    dst.execute("CREATE TABLE diffusion_sources (mode TEXT, source TEXT, kind TEXT, grp TEXT, cascades INTEGER, originator INTEGER, "
                "originator_share REAL, share_lo REAL, share_hi REAL, expected_share REAL, lift REAL, median_lag_min REAL, "
                "lag_lo REAL, lag_hi REAL, early_share REAL, manip_pickup_share REAL, manip_validated INTEGER)")
    rows = []
    for mode, m in s["modes"].items():
        for r in m["sources_detail"]:
            rows.append((mode, r["source"], r["kind"], r["group"], r["cascades"], r["originator"], r["originator_share"],
                         *r["originator_share_ci"], r["expected_share_random"], r["lift"], r["median_lag_min"],
                         *r["median_lag_min_ci"], r["early_share"], r["manip_pickup_share"], int(r["manip_validated"])))
    dst.executemany(f"INSERT INTO diffusion_sources VALUES ({','.join('?' * 17)})", rows)
    brief = {"run": run, "events": s["events"], "article_events": s["article_events"], "modes": {
        mode: {k: m[k] for k in ("cascades", "participations", "edges_total", "edges_by_type", "cross_lang_edges", "burst_edges",
                                 "mean_virality", "mean_virality_ci", "mean_virality_evidence", "t1_range", "groups") if k in m}
        for mode, m in s["modes"].items()}}
    dst.execute("DELETE FROM meta WHERE key IN ('diffusion_run', 'diffusion_summary')")
    dst.executemany("INSERT INTO meta (key, value) VALUES (?, ?)",
                    [("diffusion_run", json.dumps(run)), ("diffusion_summary", json.dumps(brief, ensure_ascii=False))])
    print(f"Граф поширення {run}: {len(rows)} рядків джерел")


def add_site_sqi(dst: sqlite3.Connection, run: str) -> None:
    """SQI і SQI-E сайтів з інтервалами (site_sqi.py) у sources (kind = 'web'); notes — одиниця й достатність даних."""
    import pandas as pd
    sq = pd.read_csv(REPORTS_DIR / "m10_online_media" / run / "sources.csv", encoding="utf-8-sig")
    m = json.loads((REPORTS_DIR / "m10_online_media" / run / "metrics.json").read_text(encoding="utf-8"))
    rows = []
    for r in sq.itertuples():
        note = (f"SQI сайту: {int(r.articles)} статей, {int(r.paragraphs)} абзаців (стаття = середнє абзаців), "
                f"W = {r.W:.0f}" + ("" if r.enough_data else " — мало свіжих статей, оцінка ненадійна"))
        rows.append((r.SQI, r.SQI_ci_lo, r.SQI_ci_hi, r.SQI_E, r.SQI_ci_lo_E, r.SQI_ci_hi_E, r.exposure, r.share_ru,
                     note, r.channel))
    n = dst.executemany('UPDATE sources SET SQI = ?, SQI_ci_lo = ?, SQI_ci_hi = ?, SQI_E = ?, SQI_ci_lo_E = ?, SQI_ci_hi_E = ?, '
                        "exposure = ?, share_ru = ?, notes = ? WHERE channel = ? AND kind = 'web'", rows).rowcount
    dst.execute("DELETE FROM meta WHERE key = 'site_sqi'")
    dst.execute("INSERT INTO meta (key, value) VALUES (?, ?)", ("site_sqi", json.dumps(
        {"run": run, "unit": m["main_variant"], "scores": m["scores"], "auc": m["AUC_sanctioned_vs_imi"]}, ensure_ascii=False)))
    print(f"SQI сайтів {run}: оновлено {n} рядків")


def site_sqi_only(a) -> None:
    """Копія найновішої бази лише з SQI сайтів (без перерахунку оцінок, збігів і тем)."""
    src_path, n = newest_app()
    dst_path = APP_DIR / f"app_v{n + 1}.sqlite"
    app, dst = sqlite3.connect(src_path), sqlite3.connect(dst_path)
    app.backup(dst)
    app.close()
    add_site_sqi(dst, a.site_sqi)
    dst.commit()
    dst.close()
    print(f"Готово: {dst_path} (з {src_path.name})")


def topics_only(a) -> None:
    """Копія найновішої бази з темами статей і корпусними показниками графа — без перерахунку оцінок і збігів."""
    src_path, n = newest_app()
    dst_path = APP_DIR / f"app_v{n + 1}.sqlite"
    app, dst = sqlite3.connect(src_path), sqlite3.connect(dst_path)
    app.backup(dst)
    app.close()
    assign_article_topics(dst, a.topic_threshold, a.topic_margin_h)
    if a.diffusion:
        add_diffusion(dst, a.diffusion)
    dst.commit()
    dst.close()
    print(f"Готово: {dst_path} (з {src_path.name})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", default="articles_scores_v1")
    ap.add_argument("--topics-only", action="store_true", help="лише теми статей і граф поширення (нова копія найновішої бази)")
    ap.add_argument("--topic-threshold", type=float, default=0.92, help="схожість статті з центроїдом теми")
    ap.add_argument("--topic-margin-h", type=float, default=24.0)
    ap.add_argument("--site-sqi", default=None, help="запуск site_sqi.py (reports/m10_online_media/<run>/sources.csv)")
    ap.add_argument("--site-sqi-only", action="store_true", help="лише SQI сайтів (нова копія найновішої бази)")
    ap.add_argument("--diffusion", default=None, help="запуск build_diffusion_graph.py (reports/m9_graph/<run>/summary.json)")
    ap.add_argument("--threshold", type=float, default=0.88, help="косинусна схожість e5 для збігу (не відкалібровано)")
    ap.add_argument("--min-overlap", type=float, default=0.5, help="частка основ слів твердження в тексті")
    ap.add_argument("--days", type=int, default=60, help="пости застосунку за останні N днів беруть участь у пошуку")
    ap.add_argument("--article-thresholds", help="JSON з порогами технік для статей (article_thresholds.py); інакше — пороги моделі")
    ap.add_argument("--dry", action="store_true", help="лише показати найкращі збіги, базу не створювати")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.site_sqi_only:
        if not a.site_sqi:
            sys.exit("--site-sqi-only потребує --site-sqi <run>")
        return site_sqi_only(a)
    if a.topics_only:
        return topics_only(a)

    src_path, n = newest_app()
    dst_path = APP_DIR / f"app_v{n + 1}.sqlite"
    web, fc = sqlite3.connect(WEB_DB), sqlite3.connect(FC_DB)

    ath = None
    if a.article_thresholds:
        cfg = json.loads(Path(a.article_thresholds).read_text(encoding="utf-8"))
        ath = cfg["article_thresholds"]
        print(f"Пороги для статей: δ = {cfg.get('chosen_delta', cfg.get('delta'))}")
    # ---------- статті з оцінками ----------
    arts = web.execute(
        "SELECT p.channel, p.msg_id, p.date, p.title, p.url, p.lang, s.tech_max, s.detected, s.k1_max, s.relevant_p "
        "FROM posts p JOIN article_scores s ON s.channel = p.channel AND s.msg_id = p.msg_id AND s.run = ?", (a.scores,)).fetchall()
    site_titles = {h: (t or "").lower() for h, t in web.execute("SELECT handle, title FROM channels")}
    news = []
    for ch, mid, date, title, url, lang, tech, det, k1, rel in arts:
        pars = web.execute("SELECT ps.idx, ap.text, ps.spans, ps.narratives, ps.targets, ps.techniques, ps.detected FROM paragraph_scores ps "
                           "JOIN article_paragraphs ap ON ap.channel = ps.channel AND ap.msg_id = ps.msg_id AND ap.idx = ps.idx "
                           "WHERE ps.channel = ? AND ps.msg_id = ? AND ps.run = ? AND ps.idx >= 0 ORDER BY ps.idx",
                           (ch, mid, a.scores)).fetchall()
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
        m_ = SITE_SUFFIX.search(title or "")          # «… - Ґрати», «… | УНІАН» → без назви сайту (лише якщо це назва сайту)
        if m_ and (site_titles.get(ch, "") in m_.group(1).lower() or ch.split(":")[1].split(".")[0] in m_.group(1).lower()):
            title = title[: m_.start()].strip()
        news.append({"id": f"{ch}/{mid}", "channel": ch, "msg_id": mid, "date": date, "text": text, "views": 0, "lang": lang,
                     "techniques": tech, "detected": ",".join(sorted(dets)), "spans": json.dumps(spans, ensure_ascii=False),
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
                    "VALUES (?,?,?,?,?,?,'web',?,NULL)",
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
        ("claim_match_model", json.dumps("intfloat/multilingual-e5-base (прототип, поріг не відкалібровано)")),
        ("article_thresholds", json.dumps(a.article_thresholds or "пороги моделі"))])
    assign_article_topics(dst, a.topic_threshold, a.topic_margin_h)
    if a.diffusion:
        add_diffusion(dst, a.diffusion)
    if a.site_sqi:
        add_site_sqi(dst, a.site_sqi)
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

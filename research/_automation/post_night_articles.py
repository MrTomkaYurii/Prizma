"""Перевірка після нічної переоцінки статей новою моделлю (articles_scores_art_v1 → app_v8).

    python research/_automation/post_night_articles.py --run post_night_art_v1

Порівнює стару оцінку статей (articles_scores_v1 + пороги для статей article_thresholds_v2, як в app_v7) і нову
(articles_scores_art_v1, модель gemma2_2b_lora_art_v1 без зсуву порогів): частку статей і абзаців з технікою, розподіл
технік, частку за групами сайтів; перевіряє нову базу застосунку (кількість статей, тем, збігів зі спростуваннями).
Звіт: reports/m10_online_media/<run>/summary.json і summary.md; підсумок дописується в reports/automation/LATEST.md.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

WEB = DATA_DIR / "web" / "articles.sqlite"
APP = DATA_DIR / "app"


def ro(p):
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True)


def article_stats(con, run, th=None, limit=0):
    """Частка статей з технікою; th — пороги для статей (якщо None — поле detected як є)."""
    n = hit = 0
    tech = Counter()
    by_grp = Counter(), Counter()
    grp = dict(con.execute("SELECT handle, grp FROM channels").fetchall())
    for ch, mid, det in con.execute("SELECT channel, msg_id, detected FROM article_scores WHERE run=?" + (f" LIMIT {limit}" if limit else ""), (run,)):
        if th is None:
            d = set(json.loads(det or "[]"))
        else:
            d = set()
            for tj, in con.execute("SELECT techniques FROM paragraph_scores WHERE channel=? AND msg_id=? AND run=? AND idx>=0",
                                   (ch, mid, run)):
                d |= {t for t, p in json.loads(tj).items() if p >= th[t]}
        n += 1; hit += bool(d); tech.update(d)
        g = grp.get(ch, "?"); by_grp[0][g] += 1; by_grp[1][g] += bool(d)
    return {"articles": n, "share_with_technique": round(hit / max(1, n), 4),
            "techniques": {t: round(c / max(1, n), 4) for t, c in tech.most_common()},
            "share_by_group": {g: round(by_grp[1][g] / by_grp[0][g], 4) for g in by_grp[0]}}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--old", default="articles_scores_v1")
    ap.add_argument("--new", default="articles_scores_art_v1")
    ap.add_argument("--old-thresholds", default=str(REPORTS_DIR / "m10_online_media" / "article_thresholds_v2" / "thresholds.json"))
    ap.add_argument("--sample", type=int, default=0, help="для швидкої проби: лише N статей (0 — усі)")
    a = ap.parse_args()
    con = ro(WEB)
    th = json.loads(Path(a.old_thresholds).read_text(encoding="utf-8"))["article_thresholds"]
    res = {"run": a.run,
           "new_model": article_stats(con, a.new, limit=a.sample),
           "old_model_with_article_thresholds": article_stats(con, a.old, th, limit=a.sample)}
    res["coverage"] = {"old": con.execute("SELECT count(*) FROM article_scores WHERE run=?", (a.old,)).fetchone()[0],
                       "new": con.execute("SELECT count(*) FROM article_scores WHERE run=?", (a.new,)).fetchone()[0]}
    apps = sorted(APP.glob("app_v*.sqlite"), key=lambda p: int(p.stem[5:]))
    last = apps[-1]
    ac = ro(last)
    meta = dict(ac.execute("SELECT key, value FROM meta").fetchall())
    res["app_db"] = {"file": last.name, "web_scores_run": meta.get("web_scores_run"),
                     "web_news": ac.execute("SELECT count(*) FROM news WHERE kind='web'").fetchone()[0],
                     "web_with_technique": ac.execute("SELECT count(*) FROM news WHERE kind='web' AND detected!=''").fetchone()[0],
                     "web_with_topic": ac.execute("SELECT count(*) FROM news WHERE kind='web' AND topic_id IS NOT NULL AND topic_id!=''").fetchone()[0],
                     "claim_matches": ac.execute("SELECT count(*) FROM claim_matches").fetchone()[0],
                     "uses_new_scores": json.loads(meta.get("web_scores_run", '""')) == a.new}
    out = REPORTS_DIR / "m10_online_media" / a.run
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    n, o = res["new_model"], res["old_model_with_article_thresholds"]
    md = [f"# Після нічної переоцінки статей ({a.run})", "",
          f"- Покриття: нова оцінка {res['coverage']['new']} статей із {res['coverage']['old']}.",
          f"- Частка статей з технікою: нова модель **{n['share_with_technique']:.1%}**, стара з порогами для статей "
          f"{o['share_with_technique']:.1%}.",
          "- За групами сайтів (нова / стара): " + "; ".join(
              f"{g}: {n['share_by_group'].get(g, 0):.1%} / {o['share_by_group'].get(g, 0):.1%}" for g in sorted(n["share_by_group"])),
          f"- База застосунку `{res['app_db']['file']}`: статей {res['app_db']['web_news']}, з технікою "
          f"{res['app_db']['web_with_technique']}, з темою {res['app_db']['web_with_topic']}, збігів зі спростуваннями "
          f"{res['app_db']['claim_matches']}; нові оцінки використано: {'так' if res['app_db']['uses_new_scores'] else 'НІ'}."]
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    latest = REPORTS_DIR / "automation" / "LATEST.md"
    with open(latest, "a", encoding="utf-8") as f:
        f.write("\n\n" + "\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()

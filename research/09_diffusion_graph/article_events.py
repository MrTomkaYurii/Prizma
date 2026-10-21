"""Крок 09: прив'язка статей онлайн-видань до подій Telegram (events_v2 / events_v3) — щоб сайти стали вузлами каскадів.

Метод — той самий, що й для подій ядра (src/prizma/events.py), без LLM:
  1) ембедінг статті multilingual-e5 (префікс «passage: ») з очищеного «заголовок + початок тексту» (≈ 700 символів —
     довжина типового поста; повний текст статті зсуває ембедінг від стилю постів);
  2) центроїд події — нормоване середнє ембедінгів її постів (кеш events_e5_clean.npz, ті самі вектори, що кластеризували);
  3) стаття належить події з найбільшою схожістю серед подій, активних у її час (від початку події − margin до кінця
     події + margin), якщо схожість ≥ порога (за замовчуванням 0,92 — поріг кластеризації подій).
Для КОЖНОЇ статті зберігаємо найкращу подію й схожість (навіть нижче порога) — поріг можна змінити без перерахунку.

GPU не потрібен: ембедінги рахуються на CPU (≈ 7 статей/с) і кешуються в PRIZMA_HOME/cache/articles_e5_lead700.npz.

Запуск:  python research/09_diffusion_graph/article_events.py --run article_events_v1
Результат: таблиця article_events (analysis.sqlite) + reports/m9_graph/<run>/summary.json, samples.tsv (вибірка для перевірки).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma import events as ev  # noqa: E402
from prizma.config import CACHE_DIR, DATA_DIR, REPORTS_DIR  # noqa: E402

POSTS_DB = DATA_DIR / "telegram" / "posts.sqlite"
WEB_DB = DATA_DIR / "web" / "articles.sqlite"
ANALYSIS_DB = DATA_DIR / "analysis.sqlite"
POST_CACHE = CACHE_DIR / "events_e5_clean.npz"


def article_text(title: str | None, text: str | None) -> str:
    t = ((title or "").strip() + "\n" + (text or "")[:1500]).strip()
    return ev.clean_text(t) or t


def embed_cached(keys: list[str], texts: list[str], cache: Path, p: ev.EventParams, device: str = "cpu",
                 chunk: int = 1024) -> np.ndarray:
    """Ембедінги з кешем (ключ «канал:номер»); нові рахуються частинами й одразу дописуються в кеш."""
    have: dict[str, np.ndarray] = {}
    if cache.exists():
        with np.load(cache, allow_pickle=True) as z:
            have = dict(zip(z["keys"], z["emb"]))
    missing = [i for i, k in enumerate(keys) if k not in have]
    print(f"Ембедінги: з кешу {len(keys) - len(missing)}, рахуємо {len(missing)} ({device})", flush=True)
    for s in range(0, len(missing), chunk):
        idx = missing[s:s + chunk]
        for i, v in zip(idx, ev.embed([texts[i] for i in idx], p, device=device)):
            have[keys[i]] = v
        np.savez_compressed(cache, keys=np.array(list(have)), emb=np.stack(list(have.values())))
        print(f"  {min(s + chunk, len(missing))}/{len(missing)}", flush=True)
    return np.stack([have[k] for k in keys]) if keys else np.zeros((0, 768), np.float32)


def event_centroids(events_run: str, min_sources: int) -> pd.DataFrame:
    """Центроїди й часові межі подій з ≥ min_sources каналами."""
    a = sqlite3.connect(f"file:{ANALYSIS_DB.as_posix()}?mode=ro", uri=True)
    pe = pd.read_sql("SELECT channel, msg_id, event FROM post_events WHERE run = ?", a, params=(events_run,))
    a.close()
    p = sqlite3.connect(f"file:{POSTS_DB.as_posix()}?mode=ro", uri=True)
    dates = pd.read_sql("SELECT channel, msg_id, date FROM posts", p)
    p.close()
    pe = pe.merge(dates, on=["channel", "msg_id"])
    pe["date"] = pd.to_datetime(pe.date, utc=True, format="ISO8601")
    n_src = pe.groupby("event").channel.nunique()
    pe = pe[pe.event.isin(n_src[n_src >= min_sources].index)].copy()
    pe["key"] = pe.channel + ":" + pe.msg_id.astype(str)
    with np.load(POST_CACHE, allow_pickle=True) as z:
        pos = {k: i for i, k in enumerate(z["keys"])}
        emb = z["emb"]
    pe = pe[pe.key.isin(pos)]
    rows = []
    for e, g in pe.groupby("event"):
        c = emb[[pos[k] for k in g.key]].mean(0)
        rows.append({"event": int(e), "start": g.date.min(), "end": g.date.max(), "n_sources": g.channel.nunique(),
                     "c": c / np.linalg.norm(c)})
    return pd.DataFrame(rows).sort_values("start").reset_index(drop=True)


def assign(E: np.ndarray, t: pd.Series, C: np.ndarray, start: pd.Series, end: pd.Series, margin_h: float):
    """Для кожної статті — найкраща подія, активна в її час (± margin), і схожість; -1, якщо таких подій немає."""
    ts = t.to_numpy(dtype="datetime64[ns]")
    lo = (start - pd.Timedelta(hours=margin_h)).to_numpy(dtype="datetime64[ns]")
    hi = (end + pd.Timedelta(hours=margin_h)).to_numpy(dtype="datetime64[ns]")
    best = np.full(len(E), -1, np.int64)
    sim = np.full(len(E), -1.0, np.float32)
    for i in range(len(E)):
        m = np.flatnonzero((lo <= ts[i]) & (ts[i] <= hi))
        if len(m):
            s = C[m] @ E[i]
            j = int(np.argmax(s))
            best[i], sim[i] = m[j], s[j]
    return best, sim


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="назва запуску (article_events_v1 …) — старі не перезаписуються")
    ap.add_argument("--events", default="events_v2,events_v3", help="запуски подій через кому")
    ap.add_argument("--threshold", type=float, default=0.92, help="поріг схожості з центроїдом (як у кластеризації подій)")
    ap.add_argument("--margin-h", type=float, default=24.0, help="стаття може бути до початку / після кінця події на стільки годин")
    ap.add_argument("--min-sources", type=int, default=2, help="події з ≥ стількох каналів (з сайтом можуть стати каскадом ≥ 3)")
    ap.add_argument("--max-chars", type=int, default=700)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=12)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import torch
    torch.set_num_threads(a.threads)
    out_dir = REPORTS_DIR / "m9_graph" / a.run
    if out_dir.exists():
        sys.exit(f"{out_dir} уже існує — нова назва запуску (--run)")

    p = sqlite3.connect(f"file:{POSTS_DB.as_posix()}?mode=ro", uri=True)
    t0, t1 = p.execute("SELECT min(date), max(date) FROM posts WHERE date >= '2026-07-01'").fetchone()
    p.close()
    w = sqlite3.connect(f"file:{WEB_DB.as_posix()}?mode=ro", uri=True)
    arts = pd.read_sql("SELECT channel, msg_id, date, title, substr(text, 1, 1500) AS text, lang FROM posts "
                       "WHERE source != 'alt' AND date >= ? AND date <= ?", w, params=(t0, t1))
    w.close()
    arts["date"] = pd.to_datetime(arts.date, utc=True, format="ISO8601")
    arts = arts.sort_values("date").reset_index(drop=True)
    print(f"Статей у вікні Telegram ({t0[:10]} – {t1[:10]}): {len(arts)}, сайтів {arts.channel.nunique()}", flush=True)
    keys = (arts.channel + ":" + arts.msg_id.astype(str)).tolist()
    E = embed_cached(keys, [article_text(x, y) for x, y in zip(arts.title, arts.text)],
                     CACHE_DIR / f"articles_e5_lead{a.max_chars}.npz", ev.EventParams(max_chars=a.max_chars), a.device)

    summary = {"run": a.run, "threshold": a.threshold, "margin_h": a.margin_h, "min_sources": a.min_sources,
               "max_chars": a.max_chars, "articles": len(arts), "window": [t0, t1], "events": {}}
    rows, samples = [], []
    for run in [x.strip() for x in a.events.split(",") if x.strip()]:
        cents = event_centroids(run, a.min_sources)
        C = np.stack(cents.c.to_numpy())
        best, sim = assign(E, arts.date, C, cents.start, cents.end, a.margin_h)
        ev_id = np.where(best >= 0, cents.event.to_numpy()[np.maximum(best, 0)], -1)
        ok = sim >= a.threshold
        per_site = arts.assign(ok=ok).groupby("channel").ok.agg(["sum", "size"])
        summary["events"][run] = {
            "candidate_events": len(cents), "assigned": int(ok.sum()), "share": round(float(ok.mean()), 4),
            "events_with_article": int(len(set(ev_id[ok]))),
            "sim_quantiles": {q: round(float(np.quantile(sim[sim > -1], q)), 4) for q in (0.5, 0.9, 0.95, 0.99)},
            "assigned_at": {str(th): int((sim >= th).sum()) for th in (0.88, 0.90, 0.92, 0.94)},
            "per_site": {ch: {"assigned": int(r["sum"]), "articles": int(r["size"])} for ch, r in per_site.iterrows()},
        }
        print(f"{run}: подій-кандидатів {len(cents)}, статей у подіях {ok.sum()} ({ok.mean():.1%})", flush=True)
        rows += [(ch, int(m), int(e), round(float(s), 4), run, a.run) for ch, m, e, s in zip(arts.channel, arts.msg_id, ev_id, sim)]
        if run == "events_v2":  # вибірка для ручної перевірки: по 20 статей біля порога й вище нього
            p = sqlite3.connect(f"file:{POSTS_DB.as_posix()}?mode=ro", uri=True)
            a2 = sqlite3.connect(f"file:{ANALYSIS_DB.as_posix()}?mode=ro", uri=True)
            rng = np.random.default_rng(2026)
            for lo_, hi_ in ((a.threshold, a.threshold + 0.01), (a.threshold + 0.01, 1.01), (a.threshold - 0.02, a.threshold)):
                idx = np.flatnonzero((sim >= lo_) & (sim < hi_))
                for i in rng.choice(idx, size=min(20, len(idx)), replace=False):
                    ch, mid = a2.execute("SELECT channel, msg_id FROM post_events WHERE run = ? AND event = ? LIMIT 1",
                                         (run, int(ev_id[i]))).fetchone()
                    txt = p.execute("SELECT substr(text, 1, 160) FROM posts WHERE channel = ? AND msg_id = ?", (ch, mid)).fetchone()[0]
                    samples.append({"band": f"{lo_:.2f}–{min(hi_, 1):.2f}", "sim": round(float(sim[i]), 4), "site": arts.channel[i],
                                    "title": arts.title[i], "event": int(ev_id[i]), "event_post": txt.replace("\n", " ")})
            p.close(); a2.close()

    con = sqlite3.connect(ANALYSIS_DB, timeout=60)
    con.execute("CREATE TABLE IF NOT EXISTS article_events (channel TEXT, msg_id INTEGER, event INTEGER, sim REAL, "
                "events_run TEXT, run TEXT)")
    con.execute("DELETE FROM article_events WHERE run = ?", (a.run,))
    con.executemany("INSERT INTO article_events VALUES (?,?,?,?,?,?)", rows)
    con.execute("CREATE INDEX IF NOT EXISTS ix_article_events ON article_events(run, events_run, event)")
    con.commit()
    con.close()
    out_dir.mkdir(parents=True)
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.DataFrame(samples).to_csv(out_dir / "samples.tsv", sep="\t", index=False)
    print(f"Готово: {out_dir}")


if __name__ == "__main__":
    main()

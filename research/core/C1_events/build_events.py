"""Побудова подій із постів Telegram (ядро роботи, крок 3.1; також модуль «Теми» застосунку).

    python research/core/C1_events/build_events.py --run events_v3         # усі пости, параметри за замовчуванням
    python research/core/C1_events/build_events.py --run events_t088 --threshold 0.88   # суворіше (дрібніші події)
    python research/core/C1_events/build_events.py --run events_probe --sample 3000    # швидка проба на випадковій вибірці

Пише в C:\\prizma\\data\\analysis.sqlite таблиці events (подія: час, кількість постів і джерел, ключові слова)
і post_events (пост → подія), а також reports/m3_events/<run>/ — статистику й вибірку подій для ручної перевірки.
Ембедінги кешуються в C:\\prizma\\cache\\events_e5_clean.npz (повторний запуск з іншим порогом — без перерахунку).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import CACHE_DIR, DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma import events as ev  # noqa: E402

POSTS_DB = DATA_DIR / "telegram" / "posts.sqlite"
OUT_DB = DATA_DIR / "analysis.sqlite"
MIN_CHARS = 40


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Кластеризація постів у події")
    ap.add_argument("--threshold", type=float, default=ev.EventParams.threshold)
    ap.add_argument("--window-h", type=float, default=ev.EventParams.window_h)
    ap.add_argument("--max-span-h", type=float, default=ev.EventParams.max_span_h)
    ap.add_argument("--sweep", action="store_true", help="лише перебір порогів на кешованих ембедінгах, без запису")
    ap.add_argument("--sample", type=int, default=None)
    ap.add_argument("--sweep-thresholds", default=None, help="пороги для --sweep через кому")
    ap.add_argument("--lang-center", action="store_true",
                    help="мовно-нейтральні події: від ембедінга віднімається середній вектор його мови (uk/ru)")
    ap.add_argument("--run", required=True, help="назва запуску (нова для кожного перерахунку: events_v3 …) — старі не перезаписуються")
    a = ap.parse_args()
    p = ev.EventParams(threshold=a.threshold, window_h=a.window_h, max_span_h=a.max_span_h)

    src = sqlite3.connect(f"file:{POSTS_DB}?mode=ro", uri=True, timeout=30)
    df = pd.read_sql("select channel, msg_id, date, text from posts where length(text) >= ?", src, params=(MIN_CHARS,))
    grp = pd.read_sql("select handle as channel, grp from channels", src)
    src.close()
    df = df.merge(grp, on="channel", how="left")
    df["date"] = pd.to_datetime(df["date"], utc=True)
    if a.sample:
        df = df.sample(a.sample, random_state=2026)
    df = df.sort_values("date").reset_index(drop=True)
    print(f"Постів: {len(df)} · каналів: {df.channel.nunique()} · {df.date.min():%d.%m.%Y}–{df.date.max():%d.%m.%Y}")

    cache = CACHE_DIR / "events_e5_clean.npz"  # ембедінги очищених текстів
    key = df["channel"] + ":" + df["msg_id"].astype(str)
    E = np.zeros((len(df), 768), dtype=np.float32)
    have = {}
    if cache.exists():
        with np.load(cache, allow_pickle=True) as z:
            have = dict(zip(z["keys"], z["emb"]))
    missing = [i for i, k in enumerate(key) if k not in have]
    print(f"Ембедінги: з кешу {len(df) - len(missing)}, рахуємо {len(missing)}")
    if missing:
        new = ev.embed([ev.clean_text(df.text[i]) or df.text[i] for i in missing], p)
        for i, v in zip(missing, new):
            have[key[i]] = v
        np.savez_compressed(cache, keys=np.array(list(have)), emb=np.stack(list(have.values())))
    E = np.stack([have[k] for k in key])
    if a.lang_center:
        # e5 багатомовний, але рос. і укр. тексти лежать у трохи різних «зонах» простору → рос. пост рідше
        # приєднується до укр.-домінантної події (виявлено в H6). Центрування за мовою прибирає цей напрямок.
        from prizma.data.unlp import guess_lang
        lang = df.text.map(guess_lang).to_numpy()
        for lg in np.unique(lang):
            m = lang == lg
            E[m] = E[m] - E[m].mean(0)
        E = E / np.linalg.norm(E, axis=1, keepdims=True)
        print("Мовне центрування: " + ", ".join(f"{lg} {(lang == lg).sum()}" for lg in np.unique(lang)))

    t_h = (df["date"] - df["date"].min()).dt.total_seconds().to_numpy() / 3600
    if a.sweep:
        from prizma.data.unlp import guess_lang
        lang_all = df.text.map(guess_lang).to_numpy()
        for th in ([float(x) for x in a.sweep_thresholds.split(",")] if a.sweep_thresholds else (0.88, 0.90, 0.92, 0.94)):
            q = ev.EventParams(threshold=th, window_h=p.window_h, max_span_h=p.max_span_h)
            lab = ev.cluster_online(E, t_h, q)
            sz = pd.Series(lab).value_counts()
            src = df.groupby(lab).channel.nunique()
            print(f"поріг {th}: подій {len(sz)}, одиночних {(sz == 1).mean():.0%}, багатоджерельних {(src >= 2).sum()}, "
                  f"постів у них {pd.Series(lab).isin(src[src >= 2].index).mean():.0%}, макс {sz.max()}, p99 {int(sz.quantile(.99))}, "
                  f"двомовних серед багатоджерельних {pd.Series(lang_all).groupby(lab).nunique().loc[src[src >= 2].index].ge(2).mean():.0%}")
        return
    labels = ev.cluster_online(E, t_h, p)
    df["event"] = labels
    kw = ev.keywords([ev.clean_text(t) for t in df.text], labels)

    g = df.groupby("event")
    events = pd.DataFrame({
        "start": g.date.min(), "end": g.date.max(), "n_posts": g.size(), "n_sources": g.channel.nunique(),
        "n_groups": g.grp.nunique(),
    }).reset_index()
    events["keywords"] = events["event"].map(lambda e: ", ".join(kw.get(int(e), [])))

    out = sqlite3.connect(OUT_DB)
    # лише рядки цього запуску: інші запуски (events_v2 — основа результатів) не чіпаємо
    for tab in ("events", "post_events"):
        if out.execute("select count(*) from sqlite_master where name = ?", (tab,)).fetchone()[0]:
            out.execute(f"delete from {tab} where run = ?", (a.run,))
    out.commit()
    events.assign(start=events.start.astype(str), end=events.end.astype(str), run=a.run).to_sql("events", out, if_exists="append", index=False)
    df[["channel", "msg_id", "event"]].assign(run=a.run).to_sql("post_events", out, if_exists="append", index=False)
    out.close()

    multi = events[events.n_sources >= 2]
    stats = {
        "run": a.run, "threshold": p.threshold, "window_h": p.window_h, "lang_center": bool(a.lang_center), "posts": int(len(df)), "events": int(len(events)),
        "singletons_share": round(float((events.n_posts == 1).mean()), 3),
        "events_multi_source": int(len(multi)),
        "posts_in_multi_source_events_share": round(float(df.event.isin(multi.event).mean()), 3),
        "median_posts_multi": float(multi.n_posts.median()) if len(multi) else 0,
        "events_ge5_sources": int((events.n_sources >= 5).sum()),
    }
    rep = REPORTS_DIR / "m3_events" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    # вибірка для ручної перевірки чистоти подій: 30 багатоджерельних подій, по 4 пости
    rng = np.random.default_rng(2026)
    pick = rng.choice(multi.event.values, size=min(30, len(multi)), replace=False) if len(multi) else []
    with open(rep / "review_sample.md", "w", encoding="utf-8") as f:
        f.write(f"# Перевірка подій ({a.run}, поріг {p.threshold}, вікно {p.window_h} год)\n\n"
                "Для кожної події: чи всі пости про ту саму подію? Позначте ✅ / ❌ / ~ (частково).\n\n")
        for e in pick:
            row = events.set_index("event").loc[e]
            f.write(f"## Подія {e} · {row.n_posts} постів · {row.n_sources} джерел · {row.keywords}\n\n")
            for _, r in df[df.event == e].head(4).iterrows():
                f.write(f"- **{r.channel}** {r.date:%d.%m %H:%M}: {r.text[:220].replace(chr(10), ' ')}…\n")
            f.write("\nОцінка: \n\n")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"Готово → {OUT_DB} (events, post_events), звіт: {rep}")


if __name__ == "__main__":
    main()

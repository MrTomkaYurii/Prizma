"""Етап 4–5 кроку 11: кандидатні пари «спростоване твердження ↔ пост / стаття» для розмітки й навчання моделі збігів.

Прототип (e5 + слова) розрізняє тему, а не твердження (README, «Прототип пошуку збігів»). Щоб навчити перехресний
енкодер, потрібні розмічені пари трьох типів: те саме твердження / та сама тема / не пов'язане. Цей скрипт їх готує.

Твердження: спростування з вердиктом «фейк» / «маніпуляція» (заголовок без вердикту), по одному на спростування
(uk-версія, якщо є обидві). Кандидати: пости Telegram і заголовки+початок статей у вікні ±60 днів від спростування;
для кожного твердження — top-5 за e5 (мультимовний: рос. пост знаходить укр. спростування).
Вибірка для розмітки: --n пар, порівну з діапазонів схожості (щоб були й справжні збіги, й «та сама тема», й шум).

    python research/11_factcheck/make_pairs.py --run claim_pairs_v1 --n 300
Вихід: DATA_DIR/annotation/<run>_pairs.jsonl (тексти, поза git); reports/m11_factcheck/<run>/pairs_ids.csv (у git).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

VERDICT = re.compile(r"^\s*(фейк|фотофейк|відеофейк|маніпуляція|неправда|напівправда|манипуляция|полуправда|fake|manipulation)\s*[:.\-–—]\s*", re.I)
FALSE = {"фейк", "фотофейк", "відеофейк", "маніпуляція", "неправда", "манипуляция", "fake", "manipulation"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--window", type=int, default=60, help="дні до й після спростування")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--limit", type=int, default=0, help="проба: лише N тверджень і 30×N постів")
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args()
    out = REPORTS_DIR / "m11_factcheck" / a.run
    if (out / "pairs_ids.csv").exists():
        raise FileExistsError(f"{a.run} уже є — нова назва запуску.")

    fc = sqlite3.connect(f"file:{DATA_DIR / 'factcheck' / 'refutations.sqlite'}?mode=ro", uri=True)
    refs = pd.read_sql("SELECT channel, msg_id, date, title, url, lang, verdict, source FROM posts", fc)
    refs = refs[refs.verdict.isin(FALSE)]
    refs = refs.sort_values("lang", key=lambda s: s.ne("uk")).drop_duplicates("title")   # uk першою
    refs = refs[refs.source != "alt"] if (refs.source != "alt").sum() > 0.6 * len(refs) else refs
    refs["claim"] = refs.title.fillna("").map(lambda t: VERDICT.sub("", t).split(" | ")[0].strip())
    refs = refs[refs.claim.str.len() >= 25].reset_index(drop=True)
    refs["day"] = pd.to_datetime(refs.date, utc=True, format="ISO8601")
    if a.limit:
        refs = refs.sample(a.limit, random_state=a.seed).reset_index(drop=True)
    print(f"Тверджень: {len(refs):,}")

    tg = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    posts = pd.read_sql("SELECT channel, msg_id, date, text FROM posts WHERE length(text) >= 60 AND fwd_from IS NULL", tg)
    posts["kind"] = "telegram"
    web = sqlite3.connect(f"file:{DATA_DIR / 'web' / 'articles.sqlite'}?mode=ro", uri=True)
    arts = pd.read_sql("SELECT channel, msg_id, date, COALESCE(title, '') || '\n' || substr(text, 1, 600) AS text FROM posts "
                       "WHERE source != 'alt'", web)
    arts["kind"] = "web"
    pool = pd.concat([posts, arts], ignore_index=True)
    pool["day"] = pd.to_datetime(pool.date, utc=True, format="ISO8601")
    pool = pool[pool.day >= refs.day.min() - pd.Timedelta(days=a.window)].reset_index(drop=True)
    if a.limit:
        pool = pool.sample(min(len(pool), 30 * a.limit), random_state=a.seed).reset_index(drop=True)
    print(f"Постів і статей у вікні: {len(pool):,}")

    from prizma.events import EventParams, embed
    ep = EventParams(max_chars=800)
    Q = embed(refs.claim.tolist(), ep, device=a.device)
    D = embed(pool.text.tolist(), ep, device=a.device)
    pdays = pool.day.values.astype("datetime64[D]").astype(np.int64)
    cand = []
    for i, r in refs.iterrows():
        d0 = np.datetime64(r.day.date(), "D").astype(np.int64)
        m = np.abs(pdays - d0) <= a.window
        idx = np.flatnonzero(m)
        if len(idx) == 0:
            continue
        s = D[idx] @ Q[i]
        for j in idx[np.argsort(-s)[:5]]:
            cand.append({"ref": i, "pool": int(j), "score": float(D[j] @ Q[i])})
    c = pd.DataFrame(cand)
    print(f"Кандидатних пар: {len(c):,}; схожість: {c.score.describe()[['min', '50%', 'max']].round(3).to_dict()}")
    bins = pd.cut(c.score, [0, 0.85, 0.88, 0.91, 1.0], labels=["<0.85", "0.85-0.88", "0.88-0.91", ">0.91"])
    per = -(-a.n // 4)
    pick = c.groupby(bins, observed=True, group_keys=False).apply(lambda g: g.sample(min(per, len(g)), random_state=a.seed))
    pick = pick.sample(frac=1, random_state=a.seed).head(a.n).reset_index(drop=True)
    pick["pid"] = range(1, len(pick) + 1)

    out.mkdir(parents=True, exist_ok=True)
    rows = []
    with open(DATA_DIR / "annotation" / f"{a.run}_pairs.jsonl", "w", encoding="utf-8") as f:
        for r in pick.itertuples():
            rf, pl = refs.loc[r.ref], pool.loc[r.pool]
            f.write(json.dumps({"pid": r.pid, "claim": rf.claim, "text": re.sub(r"\s+", " ", pl.text)[:700]}, ensure_ascii=False) + "\n")
            rows.append({"pid": r.pid, "ref_channel": rf.channel, "ref_msg_id": rf.msg_id, "ref_date": rf.date, "verdict": rf.verdict,
                         "kind": pl.kind, "channel": pl.channel, "msg_id": pl.msg_id, "date": pl.date, "score": round(r.score, 4)})
    pd.DataFrame(rows).to_csv(out / "pairs_ids.csv", index=False)
    print(f"Готово: {len(pick)} пар для розмітки; за схожістю: {pd.cut(pick.score, [0, .85, .88, .91, 1]).value_counts().sort_index().to_dict()}")


if __name__ == "__main__":
    main()

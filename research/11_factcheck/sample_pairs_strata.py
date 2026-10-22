"""Вибірка пар «твердження ↔ пост» для навчання власної моделі збігів (крок 11, етап 7): страти поза верхом рейтингу lex.

    python research/11_factcheck/sample_pairs_strata.py --out claim_nli_v1c

Верх рейтингу lex (ранги 1–500, claim_nli_v1 / claim_nli_v1b) уже розмічено. Правило ловить ≈ 1/5 збігів, бо пропускає
переказ іншими словами, тому для навчання беремо пари з високою смисловою схожістю e5 і помірним / низьким lex:
  A — lex 0,20–0,42 і e5 ≥ 0,88 (усі);   B — lex 0,10–0,20 і e5 ≥ 0,90 (300 випадкових);
  C — lex < 0,10 і e5 ≥ 0,92 (200 випадкових); D — випадкові з решти (150; для оцінки частки збігів поза стратами).
Вихід: DATA_DIR/annotation/<out>_top_pairs.jsonl (поза git; pid продовжує нумерацію, поле stratum).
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from make_pairs import VERDICT  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", default="claim_nli_v1")
    ap.add_argument("--done", nargs="+", default=["claim_nli_v1", "claim_nli_v1b"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    ann = DATA_DIR / "annotation"
    dst = ann / f"{a.out}_top_pairs.jsonl"
    if dst.exists():
        raise FileExistsError(dst)
    done, last = set(), 0
    for name in a.done:
        for r in map(json.loads, open(ann / f"{name}_top_pairs.jsonl", encoding="utf-8")):
            done.add((r["ref_channel"], r["ref_msg_id"], r["channel"], r["msg_id"]))
            last = max(last, r["pid"])
    c = pd.read_csv(REPORTS_DIR / "m11_factcheck" / a.candidates / "candidates.csv")
    c["key"] = list(zip(c.ref_channel, c.ref_msg_id.astype("int64"), c.channel, c.msg_id.astype("int64")))
    c = c[~c.key.isin(done)].drop_duplicates("key")
    rng = np.random.default_rng(a.seed)
    take = lambda df, n: df if len(df) <= n else df.iloc[rng.choice(len(df), n, replace=False)]  # noqa: E731
    A = c[(c.lex >= 0.20) & (c.lex < 0.42) & (c.e5 >= 0.88)]
    B = take(c[(c.lex >= 0.10) & (c.lex < 0.20) & (c.e5 >= 0.90)], 300)
    C = take(c[(c.lex < 0.10) & (c.e5 >= 0.92)], 200)
    used = set(A.index) | set(B.index) | set(C.index)
    D = take(c[~c.index.isin(used)], 150)
    s = pd.concat([A.assign(stratum="A"), B.assign(stratum="B"), C.assign(stratum="C"), D.assign(stratum="D")])
    s = s.iloc[rng.permutation(len(s))]   # перемішано: розмітник не бачить страт
    fc = sqlite3.connect(f"file:{DATA_DIR / 'factcheck' / 'refutations.sqlite'}?mode=ro", uri=True)
    tg = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    web = sqlite3.connect(f"file:{DATA_DIR / 'web' / 'articles.sqlite'}?mode=ro", uri=True)
    with open(dst, "w", encoding="utf-8") as f:
        for n, r in enumerate(s.itertuples(), last + 1):
            t = fc.execute("SELECT title FROM posts WHERE channel=? AND msg_id=?", (r.ref_channel, int(r.ref_msg_id))).fetchone()
            claim = VERDICT.sub("", (t[0] if t else "") or "").split(" | ")[0].strip()
            if r.kind == "telegram":
                row = tg.execute("SELECT text FROM posts WHERE channel=? AND msg_id=?", (r.channel, int(r.msg_id))).fetchone()
            else:
                row = web.execute("SELECT COALESCE(title, '') || '\n' || substr(text, 1, 600) FROM posts WHERE channel=? AND msg_id=?",
                                  (r.channel, int(r.msg_id))).fetchone()
            text = re.sub(r"\s+", " ", (row[0] if row else "") or "")[:700]
            f.write(json.dumps({"pid": n, "claim": claim, "text": text, "e5": r.e5, "lex": r.lex, "related": r.related,
                                "p_entail": r.p_entail, "ref_channel": r.ref_channel, "ref_msg_id": int(r.ref_msg_id),
                                "channel": r.channel, "msg_id": int(r.msg_id), "kind": r.kind, "stratum": r.stratum},
                               ensure_ascii=False) + "\n")
    print(f"Готово: {dst} — {len(s)} пар, pid {last + 1}…{last + len(s)}; страти: {s.stratum.value_counts().to_dict()}")


if __name__ == "__main__":
    main()

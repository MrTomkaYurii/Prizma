"""Наступна порція кандидатних пар для розмітки (крок 11): ранги [start, end) за lex з candidates.csv.

    python research/11_factcheck/export_more_pairs.py --candidates claim_nli_v1 --start 200 --end 500 --out claim_nli_v1b

Тексти беруться з баз (refutations / posts / articles) за ідентифікаторами; формат — як <candidates>_top_pairs.jsonl
(pid продовжує нумерацію: start + 1 …). Вихід: DATA_DIR/annotation/<out>_top_pairs.jsonl (поза git).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from make_pairs import VERDICT  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", default="claim_nli_v1")
    ap.add_argument("--start", type=int, default=200)
    ap.add_argument("--end", type=int, default=500)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    dst = DATA_DIR / "annotation" / f"{a.out}_top_pairs.jsonl"
    if dst.exists():
        raise FileExistsError(dst)
    c = pd.read_csv(REPORTS_DIR / "m11_factcheck" / a.candidates / "candidates.csv")
    c = c.sort_values("lex", ascending=False, kind="stable").iloc[a.start:a.end]
    fc = sqlite3.connect(f"file:{DATA_DIR / 'factcheck' / 'refutations.sqlite'}?mode=ro", uri=True)
    tg = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    web = sqlite3.connect(f"file:{DATA_DIR / 'web' / 'articles.sqlite'}?mode=ro", uri=True)
    with open(dst, "w", encoding="utf-8") as f:
        for n, r in enumerate(c.itertuples(), a.start + 1):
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
                                "channel": r.channel, "msg_id": int(r.msg_id)}, ensure_ascii=False) + "\n")
    print(f"Готово: {dst} ({len(c)} пар, lex {c.lex.max():.3f} … {c.lex.min():.3f})")


if __name__ == "__main__":
    main()

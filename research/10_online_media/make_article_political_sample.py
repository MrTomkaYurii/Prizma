"""Вибірка лідів статей для перевірки перенесення політичного шару «пост → стаття» (розмітка Claude за кодовою книгою v2).

    python research/10_online_media/make_article_political_sample.py --run political_articles_v1

Стратифікація за сайтом: по 6 статей з кожного сайту з ≥ 100 статтями + по 15 з двох санкційних (ria.ru, ukraina.ru) —
щоб у вибірці були і пропагандистські мішені/наративи, і звичайні новини. Текст — lead() зі score_article_targets.py
(та сама одиниця, яку бачить модель). Без назви сайту в тексті (сліпо).
Вихід: reports/m10_online_media/<run>/sample_ids.csv (idx, channel, msg_id), DATA_DIR/annotation/<run>_texts.jsonl (поза git).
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from score_article_targets import WEB_DB, lead  # noqa: E402

SANCTIONED = {"web:ria.ru": 15, "web:ukraina.ru": 15}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--per-site", type=int, default=6)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    out = REPORTS_DIR / "m10_online_media" / a.run
    if (out / "sample_ids.csv").exists():
        raise FileExistsError(f"{a.run} уже є — нова назва.")
    con = sqlite3.connect(f"file:{WEB_DB}?mode=ro", uri=True)
    d = pd.read_sql("SELECT channel, msg_id, title, text FROM posts WHERE length(COALESCE(text,'')) >= 400", con)
    rng = np.random.default_rng(a.seed)
    parts = []
    for ch, g in d.groupby("channel"):
        n = SANCTIONED.get(ch, a.per_site if len(g) >= 100 else 0)
        if n:
            parts.append(g.iloc[rng.choice(len(g), min(n, len(g)), replace=False)])
    s = pd.concat(parts)
    s = s.iloc[rng.permutation(len(s))].reset_index(drop=True)
    s["idx"] = range(len(s))
    out.mkdir(parents=True, exist_ok=True)
    s[["idx", "channel", "msg_id"]].to_csv(out / "sample_ids.csv", index=False)
    with open(DATA_DIR / "annotation" / f"{a.run}_texts.jsonl", "w", encoding="utf-8") as f:
        for r in s.itertuples():
            f.write(json.dumps({"idx": r.idx, "text": lead(r.title, r.text)}, ensure_ascii=False) + "\n")
    print(f"Вибірка: {len(s)} статей з {s.channel.nunique()} сайтів → {out / 'sample_ids.csv'}")


if __name__ == "__main__":
    main()

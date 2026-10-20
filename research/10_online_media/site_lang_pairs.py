"""Етап 7: мовний ярлик детектора на сайтах — та сама стаття однієї редакції українською й російською.

Пара = стаття і її іншомовна версія (`alt_url`, з <link rel="alternate" hreflang>). Це найчистіша природна пара:
той самий автор, та сама редакція, той самий зміст, різниться лише мова (на відміну від пар з різних каналів).
Порівнюємо оцінки моделі: Δ = ru − uk для k1_mean (середня по абзацах), k1_max і share_tech; бутстреп 95 % ІВ;
окремо за сайтами. Довідково — Telegram: природні пари +0,083 (до H4), +0,030 (модель з перекладами).

    python research/10_online_media/site_lang_pairs.py --run site_lang_pairs_v1 --scores articles_scores_v1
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
from prizma.collect.web_news import DB_PATH  # noqa: E402
from prizma.config import REPORTS_DIR  # noqa: E402

COLS = ["k1_mean", "k1_max", "share_tech"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--scores", default="articles_scores_v1")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    df = pd.read_sql("SELECT p.channel, p.url, p.alt_url, p.lang, s.k1_mean, s.k1_max, s.share_tech, s.n_par FROM posts p "
                     "JOIN article_scores s ON s.channel = p.channel AND s.msg_id = p.msg_id AND s.run = ?", con, params=(a.scores,))
    uk = df[df.lang == "uk"].set_index("url")
    ru = df[df.lang == "ru"].set_index("url")
    pairs = []
    for url, r in uk.iterrows():                       # пара — якщо в обох напрямках є посилання й обидві оцінені
        alt = r.alt_url
        if alt in ru.index:
            o = ru.loc[alt]
            o = o.iloc[0] if isinstance(o, pd.DataFrame) else o
            pairs.append({"channel": r.channel, **{f"uk_{c}": r[c] for c in COLS}, **{f"ru_{c}": o[c] for c in COLS},
                          "uk_n_par": r.n_par, "ru_n_par": o.n_par})
    p = pd.DataFrame(pairs)
    if p.empty:
        print("Пар з оцінками ще немає"); return
    p = p.drop_duplicates()
    rng = np.random.default_rng(13)
    res = {"run": a.run, "scores": a.scores, "pairs": len(p), "sites": int(p.channel.nunique()), "delta_ru_minus_uk": {}}
    for c in COLS:
        d = (p[f"ru_{c}"] - p[f"uk_{c}"]).to_numpy()
        bs = [rng.choice(d, len(d)).mean() for _ in range(2000)]
        res["delta_ru_minus_uk"][c] = {"mean": round(float(d.mean()), 4),
                                       "ci95": [round(float(np.quantile(bs, .025)), 4), round(float(np.quantile(bs, .975)), 4)]}
    res["by_site"] = {ch: {"pairs": len(g), "delta_k1_mean": round(float((g.ru_k1_mean - g.uk_k1_mean).mean()), 4)}
                      for ch, g in p.groupby("channel")}
    res["paragraph_count_ratio_ru_uk"] = round(float((p.ru_n_par / p.uk_n_par.clip(lower=1)).mean()), 3)
    out = REPORTS_DIR / "m10_online_media" / a.run
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

"""Етап 6: вибірка абзаців статей для донавчання моделі технік (розмітка Claude за правилом v2).

    python research/10_online_media/sample_train_paragraphs.py --run art_train_v1 --n 1000

Склад: половина — абзаци, де поточна модель бачить техніку (`paragraph_scores.detected` не порожнє): серед них багато
хибних тривог — саме на них модель має навчитися; половина — випадкові абзаци (природний розподіл). Статті з
тестової вибірки `transfer_v1` повністю виключено (щоб перевірка після навчання була чесною). По одному абзацу на
статтю, 150–900 символів, без службових рядків; сліпі тексти (назви сайтів прибрано), порядок перемішано.
Вихід: reports/m10_online_media/<run>/sample_ids.csv (у git, з позначкою страти), DATA_DIR/annotation/<run>_texts.jsonl.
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
from prizma.collect.web_news import DB_PATH  # noqa: E402
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

SERVICE = re.compile(r"підписуйтесь|подписывайтесь|читайте також|читайте также|джерело:|источник:|фото:|відео:|"
                     r"telegram|instagram|facebook|youtube|tiktok|реклама", re.I)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--scores", default="articles_scores_v1")
    ap.add_argument("--exclude", default="transfer_v1")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    out = REPORTS_DIR / "m10_online_media" / a.run
    if (out / "sample_ids.csv").exists():
        raise FileExistsError(f"{a.run} уже є.")
    excl = pd.read_csv(REPORTS_DIR / "m10_online_media" / a.exclude / "sample_ids.csv")
    excl_keys = set(zip(excl.channel, excl.msg_id))
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    df = pd.read_sql("SELECT ps.channel, ps.msg_id, ps.idx AS par_idx, ps.detected, ap.text, p.lang, c.grp FROM paragraph_scores ps "
                     "JOIN article_paragraphs ap ON ap.channel = ps.channel AND ap.msg_id = ps.msg_id AND ap.idx = ps.idx "
                     "JOIN posts p ON p.channel = ps.channel AND p.msg_id = ps.msg_id JOIN channels c ON c.handle = ps.channel "
                     "WHERE ps.run = ? AND ps.idx >= 0 AND length(ap.text) BETWEEN 150 AND 900 AND p.lang IN ('uk','ru')",
                     con, params=(a.scores,))
    df = df[~df.text.str.contains(SERVICE)]
    df = df[[k not in excl_keys for k in zip(df.channel, df.msg_id)]]
    df = df.sample(frac=1, random_state=a.seed).drop_duplicates(["channel", "msg_id"])
    df["flagged"] = df.detected != "[]"
    half = a.n // 2
    per_grp = lambda d, k: pd.concat([g.head(k) for _, g in d.groupby("grp")])   # порівну з кожної групи сайтів
    pos = per_grp(df[df.flagged], half // 3 + 1).head(half)
    rest = df.drop(pos.index)
    rnd = per_grp(rest, (a.n - len(pos)) // 3 + 1).head(a.n - len(pos))
    s = pd.concat([pos.assign(stratum="model_flagged"), rnd.assign(stratum="random")]).sample(frac=1, random_state=a.seed)
    s = s.reset_index(drop=True); s["idx"] = range(1, len(s) + 1)
    sites = pd.read_sql("SELECT handle, title FROM channels", con)
    names = [re.escape(t) for t in sites.title.dropna() if len(t) >= 3] + [re.escape(h.split(":")[1]) for h in sites.handle] + \
            [re.escape(h.split(":")[1].split(".")[0]) for h in sites.handle]
    rx = re.compile(r"\b(" + "|".join(sorted(set(names), key=len, reverse=True)) + r")\b", re.I)
    out.mkdir(parents=True, exist_ok=True)
    s[["idx", "channel", "msg_id", "par_idx", "grp", "lang", "stratum"]].to_csv(out / "sample_ids.csv", index=False)
    with open(DATA_DIR / "annotation" / f"{a.run}_texts.jsonl", "w", encoding="utf-8") as f:
        for r in s.itertuples():
            f.write(json.dumps({"idx": r.idx, "text": rx.sub("[джерело]", r.text)}, ensure_ascii=False) + "\n")
    print(f"{len(s)} абзаців: {s.stratum.value_counts().to_dict()}; групи {s.grp.value_counts().to_dict()}; мови {s.lang.value_counts().to_dict()}")


if __name__ == "__main__":
    main()

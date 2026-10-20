"""Етап 5, контрольна група: 100 постів Telegram для тієї самої розмітки, що й абзаци статей.

Навіщо: якість моделі на статтях порівнюємо не з UNLP (інший розмітник і інший розподіл), а з якістю на постах
Telegram за ТІЄЮ САМОЮ розміткою (той самий розмітник, ті самі правила). Тоді різниця — це ефект «пост → стаття».

    python research/10_online_media/sample_tg_control.py --run tg_control_v1

Відбір: пости з бази застосунку (у них уже є оцінки моделі — відеокарта не потрібна), 150–900 символів,
40 ІМІ / 30 переліки СБУ-РНБО / 30 без мітки, порівну з каналів; тексти «сліпі» (без назв каналів), порядок перемішано.
Вихід: reports/m10_online_media/<run>/sample_ids.csv (у git), DATA_DIR/annotation/<run>_texts.jsonl (поза git).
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
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

QUOTA = {"imi_white": 40, "official_list": 30, "unlabeled": 30}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    out = REPORTS_DIR / "m10_online_media" / a.run
    if (out / "sample_ids.csv").exists():
        raise FileExistsError(f"Вибірка {a.run} уже є.")
    app = sorted((DATA_DIR / "app").glob("app_v*.sqlite"), key=lambda p: int(p.stem[5:]))[-1]
    con = sqlite3.connect(f"file:{app}?mode=ro", uri=True)
    df = pd.read_sql("SELECT n.id, n.channel, n.text, n.detected, s.\"group\" AS grp, s.title FROM news n "
                     "JOIN sources s ON s.channel = n.channel WHERE COALESCE(n.kind, 'telegram') = 'telegram' "
                     "AND length(n.text) BETWEEN 150 AND 900", con)
    rows = []
    for grp, n in QUOTA.items():
        g = df[df.grp == grp].sample(frac=1, random_state=a.seed)
        per = -(-n // g.channel.nunique())
        rows.append(g.groupby("channel", group_keys=False).head(per).sample(frac=1, random_state=a.seed).head(n))
    s = pd.concat(rows).sample(frac=1, random_state=a.seed).reset_index(drop=True)
    s["idx"] = range(1, len(s) + 1)
    titles = pd.read_sql("SELECT channel, title FROM sources", con)
    names = [re.escape(x) for x in titles.title.dropna() if len(x) >= 3] + [re.escape(x) for x in titles.channel if len(x) >= 4]
    rx = re.compile(r"(@?\b(" + "|".join(sorted(set(names), key=len, reverse=True)) + r")\b)", re.I)
    s["blind"] = s.text.map(lambda t: re.sub(r"https?://\S+", "", rx.sub("[джерело]", t)).strip())
    out.mkdir(parents=True, exist_ok=True)
    s[["idx", "id", "channel", "grp"]].to_csv(out / "sample_ids.csv", index=False)
    p = DATA_DIR / "annotation" / f"{a.run}_texts.jsonl"
    with open(p, "w", encoding="utf-8") as f:
        for r in s.itertuples():
            f.write(json.dumps({"idx": r.idx, "text": r.blind}, ensure_ascii=False) + "\n")
    print(f"{len(s)} постів ({s.grp.value_counts().to_dict()}) → {p}; база {app.name}")


if __name__ == "__main__":
    main()

"""Погоджені мітки політичного шару для навчання власного класифікатора (кодова книга v2).

Правило: якщо пост перевірив автор (сліпо) — беремо мітку автора; інакше поле йде в навчання лише тоді, коли
обидві мовні моделі-передрозмітники (claude і qwen3) дали однакову відповідь. Розбіжні поля маскуються (-1).
Поля: relevant (0/1); N1…N10 (0/1, багатоміткова); A1…A10 — 0 «не мішень», 1 T-, 2 T0, 3 T+.

Запуск:  python research/07_political_layer/build_consensus_v2.py --run consensus_v2
         python research/07_political_layer/build_consensus_v2.py --run labels_claude_v2 --models claude  # порівняння
Результат: reports/m7_political/<run>/labels.csv (без текстів), summary.json, README-таблиця в stdout.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from prizma.annotate.political import ACTORS, NARRATIVES, load_labels  # noqa: E402

TONE_ID = {"T-": 1, "T0": 2, "T+": 3}
TONE_NAME = {0: "немає", 1: "T-", 2: "T0", 3: "T+"}


def fields(row) -> dict:
    """Мітки одного розмітника → плоский словник полів."""
    out = {"relevant": int(row["relevant"])}
    for n in NARRATIVES:
        out[n] = int(n in row["narratives"])
    tg = {t["actor"]: TONE_ID[t["tone"]] for t in row["targets"]}
    for a in ACTORS:
        out[a] = tg.get(a, 0)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--models", default="claude,qwen3",
                    help="два розмітники-моделі, що мають погодитись; одна назва (напр. claude) — мітки лише цієї моделі")
    args = ap.parse_args()
    out_dir = REPO / "reports" / "m7_political" / args.run
    if out_dir.exists():
        sys.exit(f"Запуск {args.run} уже існує — дайте нову назву.")
    m1, m2 = (args.models.split(",") * 2)[:2]  # «claude» → claude,claude (погодження з собою = мітки однієї моделі)

    df = load_labels()
    by = {a: {(r["channel"], int(r["msg_id"])): fields(r) for _, r in g.iterrows()} for a, g in df.groupby("annotator")}
    cols = ["relevant", *NARRATIVES, *ACTORS]
    rows = []
    keys = set(by.get("author", {})) | (set(by.get(m1, {})) & set(by.get(m2, {})))
    for k in sorted(keys):
        if k in by.get("author", {}):
            rec, src = dict(by["author"][k]), "author"
        else:
            a, b = by[m1][k], by[m2][k]
            rec, src = {c: (a[c] if a[c] == b[c] else -1) for c in cols}, "agree"
        rows.append({"channel": k[0], "msg_id": k[1], "source": src, **rec})
    lab = pd.DataFrame(rows)
    out_dir.mkdir(parents=True)
    lab.to_csv(out_dir / "labels.csv", index=False)

    tr = lab[lab.source == "agree"]
    summ = {"run": args.run, "models": [m1, m2], "posts_author": int((lab.source == "author").sum()),
            "posts_agree_pool": len(tr), "n_" + m1: len(by.get(m1, {})), "n_" + m2: len(by.get(m2, {})),
            "field_agreement": {}, "balance": {}}
    for c in cols:
        known = tr[c] >= 0
        summ["field_agreement"][c] = round(float(known.mean()), 3) if len(tr) else None
        vc = tr.loc[known, c].value_counts().sort_index()
        summ["balance"][c] = {(TONE_NAME[int(i)] if c in ACTORS else str(int(i))): int(v) for i, v in vc.items()}
    # Скільки постів мають хоч одне корисне поле
    summ["posts_with_relevant_known"] = int((tr.relevant >= 0).sum())
    (out_dir / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Автор: {summ['posts_author']} постів (лише для перевірки якості); пул погоджених: {len(tr)} постів")
    print("| Поле | частка погоджених | баланс класів (погоджені) |\n|---|---|---|")
    for c in cols:
        print(f"| {c} | {summ['field_agreement'][c]} | {summ['balance'][c]} |")
    print(f"Звіт: {out_dir}")


if __name__ == "__main__":
    main()

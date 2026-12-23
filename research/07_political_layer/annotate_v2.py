"""Передрозмітка вибірки політичного шару локальною мовною моделлю (Ollama) за кодовою книгою v2.

    python research/07_political_layer/annotate_v2.py --run political_v2 --annotator qwen3 --model qwen3:14b

Промпт = повний текст `configs/codebooks/codebook_v2.md` + «сліпий» текст поста. Відповідь — JSON; невідомі коди відкидаються
(`prizma.annotate.political.normalize`). Пишеться в таблицю annotations_v2 (posts.sqlite) з моделлю, версією кодової
книги й датою. Повторний запуск продовжує з місця зупинки (уже розмічені пости пропускаються).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.annotate import llm, political as P  # noqa: E402
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

SYSTEM = ("Ти — розмітник новинних постів для наукового дослідження. Дотримуйся кодової книги буквально. "
          "Відповідай лише JSON-об'єктом.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="запуск вибірки (make_sample_v2.py)")
    ap.add_argument("--annotator", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--base-url", default="http://localhost:11434")
    a = ap.parse_args()

    ids = pd.read_csv(REPORTS_DIR / "m7_political" / a.run / "sample_ids.csv")
    texts = {}
    with open(DATA_DIR / "annotation" / f"{a.run}_texts.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line); texts[r["idx"]] = r["text"]
    con = P.connect()
    done = {(c, m) for c, m in con.execute("select channel, msg_id from annotations_v2 where annotator = ?", (a.annotator,))}
    todo = [r for r in ids.itertuples() if (r.channel, r.msg_id) not in done]
    if a.limit:
        todo = todo[: a.limit]
    print(f"{a.annotator}: до розмітки {len(todo)} (уже {len(done)})")
    codebook = P.codebook_text()
    t0, ok, bad = time.time(), 0, 0
    for i, r in enumerate(todo):
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"{codebook}\n\n---\nПОСТ:\n{texts[r.idx][:2500]}\n---\nJSON:"}]
        out = None
        for _ in range(3):
            try:
                out = P.parse_json(llm._THINK.sub("", llm._request(msgs, a.model, a.base_url, "ollama", 0.0, 300, think=False)))
            except Exception:  # noqa: BLE001 — мережа / сервер; повтор
                out = None
            if out is not None:
                break
        if out is None:
            bad += 1; continue
        P.save_labels(con, [{"channel": r.channel, "msg_id": r.msg_id, **out}], a.annotator, a.model)
        ok += 1
        if i % 50 == 0:
            rate = (i + 1) / (time.time() - t0)
            print(f"  {i + 1}/{len(todo)} · {rate * 60:.0f} пост/хв · лишилось ≈ {(len(todo) - i - 1) / rate / 60:.0f} хв", flush=True)
    print(f"Готово: ok {ok}, не розібрано {bad}")


if __name__ == "__main__":
    main()

"""Перенесення розмітки фрагментів UNLP у переклади навчальних постів (для донавчання моделі підсвітки на перекладах).

    python research/02_spans/project_translations.py

Вхід: переклади `DATA_DIR/processed/unlp_train_translated.parquet` (research/core/C4_translation_aug/translate_unlp_train.py).
Вирівнювання слів — `prizma.text.align` (XLM-R, взаємно найкращий збіг, штраф за віддаленість позицій).
Вихід: `DATA_DIR/processed/unlp_train_translated_spans.parquet` (id, translated, spans — JSON-список [початок, кінець])
і статистика якості перенесення в reports/m1_spans/projection_v1.json.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text.align import AlignConfig, Aligner  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d = unlp.load()
    tr = pd.read_parquet(DATA_DIR / "processed" / "unlp_train_translated.parquet").set_index("id")["translated"]
    al = Aligner(AlignConfig())
    rows, stats, t0 = [], [], time.time()
    for i, r in enumerate(d.train.itertuples()):
        tgt = tr.get(r.id)
        spans = r.trigger_words if r.trigger_words is not None else []
        if tgt is None:
            continue
        if len(spans) == 0:
            rows.append({"id": r.id, "translated": tgt, "spans": "[]"}); continue
        sp, st = al.project(r.content, tgt, spans)
        src_share = sum(int(e) - int(s) for s, e in spans) / max(len(r.content), 1)
        stats.append({**st, "src_share": src_share, "tgt_share": sum(b - a for a, b in sp) / max(len(tgt), 1)})
        rows.append({"id": r.id, "translated": tgt, "spans": json.dumps([[int(a), int(b)] for a, b in sp])})
        if i % 300 == 0:
            print(f"  {i}/{len(d.train)} · {(time.time() - t0) / 60:.1f} хв", flush=True)
    out = pd.DataFrame(rows)
    out.to_parquet(DATA_DIR / "processed" / "unlp_train_translated_spans.parquet", index=False)
    s = pd.DataFrame(stats)
    res = {"posts": int(len(out)), "posts_with_gold_spans": int(len(s)),
           "spans_projected_share": round(float(s.spans_projected.sum() / max(s.spans_in.sum(), 1)), 3),
           "posts_with_any_projected": round(float((s.spans_projected > 0).mean()), 3),
           "mean_word_cover": round(float(s.mean_cover.mean()), 3),
           "char_share_src": round(float(s.src_share.mean()), 3), "char_share_tgt": round(float(s.tgt_share.mean()), 3),
           "align_config": AlignConfig().__dict__}
    (REPORTS_DIR / "m1_spans").mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "m1_spans" / "projection_v1.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

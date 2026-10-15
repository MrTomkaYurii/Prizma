"""Оцінка постів Telegram іншими детекторами технік — для перевірки стійкості висновків ядра (абляції SQI-E).

    python research/04_index_sqi/score_posts_other.py --detector tfidf      # TF-IDF + LR (CPU, ≈ 5 хв)
    python research/04_index_sqi/score_posts_other.py --detector xlmr       # XLM-R-large, фолд 0 (GPU)

Як і для Gemma: модель фолду 0 (навчена без фолду 0), Платт і пороги — з повних OOF цієї моделі
(reports/m1_text/<run>/logits.npz). Пише в analysis.sqlite → technique_scores з тегом <run>_fold0.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import DATA_DIR, MODELS_DIR, REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.data.unlp import guess_lang  # noqa: E402
from prizma.text import baseline  # noqa: E402
from prizma.text import postprocess as pp  # noqa: E402

RUNS = {"tfidf": "baseline_tfidf", "xlmr": "xlmr_large_v1"}
POSTS_DB, OUT_DB, MIN_CHARS = DATA_DIR / "telegram" / "posts.sqlite", DATA_DIR / "analysis.sqlite", 20


def logits_tfidf(d, texts):
    folds = baseline.make_folds(d.y_train)
    tr = np.where(folds != 0)[0]
    (z,) = baseline._fit_predict([d.train["content"].iloc[i] for i in tr], d.y_train[tr], [texts], C=4.0)
    return z


def logits_xlmr(texts, batch=32):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    path = MODELS_DIR / "m1_text" / RUNS["xlmr"] / "model_fold0"
    tok = AutoTokenizer.from_pretrained(path)
    model = AutoModelForSequenceClassification.from_pretrained(path).cuda().eval()
    order = np.argsort([len(t) for t in texts])
    out = np.zeros((len(texts), 10), dtype=np.float32)
    t0 = time.time()
    for i in range(0, len(texts), batch):
        idx = order[i:i + batch]
        enc = tok([texts[j] for j in idx], truncation=True, max_length=512, padding=True, return_tensors="pt").to("cuda")
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            out[idx] = model(**enc).logits.float().cpu().numpy()
        if (i // batch) % 200 == 0:
            print(f"  {i + len(idx)}/{len(texts)} · {(time.time() - t0) / 60:.1f} хв", flush=True)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--detector", choices=list(RUNS), required=True)
    a = ap.parse_args()
    run = RUNS[a.detector]
    tag = f"{run}_fold0"
    d = unlp.load()
    z = np.load(REPORTS_DIR / "m1_text" / run / "logits.npz")
    calib = pp.fit_platt(z["oof"], d.y_train)
    th = pp.tune_thresholds(d.y_train, pp.apply_platt(z["oof"], calib))

    src = sqlite3.connect(f"file:{POSTS_DB}?mode=ro", uri=True)
    rows = src.execute("select channel, msg_id, text from posts where length(text) >= ?", (MIN_CHARS,)).fetchall()
    src.close()
    texts = [r[2] for r in rows]
    print(f"{tag}: {len(texts)} постів")
    Z = logits_tfidf(d, texts) if a.detector == "tfidf" else logits_xlmr(texts)
    P = pp.apply_platt(Z, calib)

    out = sqlite3.connect(OUT_DB)
    ncol = len(out.execute("select * from technique_scores limit 1").description)
    assert ncol == 17, ncol
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out.execute("delete from technique_scores where model = ?", (tag,))
    out.executemany(f"insert into technique_scores values ({', '.join('?' * 17)})", [
        (c, m, tag, guess_lang(t), *map(float, p), float(p.max()), int((p >= th).sum()), now)
        for (c, m, t), p in zip(rows, P)])
    out.commit(); out.close()
    print(f"Готово: {len(rows)} постів → {OUT_DB} (model = {tag})")


if __name__ == "__main__":
    main()

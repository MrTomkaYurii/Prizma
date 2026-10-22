"""Етап 8 кроку 11: власна модель збігів (train_claim_matcher.py) → ймовірність «те саме твердження» для всіх кандидатів.

    python research/11_factcheck/score_claim_pairs.py --model-run claim_xenc_v1 --run claim_xenc_scores_v1

Кандидати — reports/m11_factcheck/<candidates>/candidates.csv (top-10 e5 для кожного твердження). Тексти — як при
навчанні: твердження = заголовок спростування без вердикту, пост повністю, стаття — заголовок + 1 500 символів.
Вихід: reports/m11_factcheck/<run>/scores.csv (ключі пари + p_xenc) і summary.json (скільки пар вище порогу моделі).
Далі — apply_matches.py --scores <run> (нова база застосунку).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prizma.config import DATA_DIR, MODELS_DIR, REPORTS_DIR  # noqa: E402
from make_pairs import VERDICT  # noqa: E402
from train_claim_matcher import Enc, post_texts, predict  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-run", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--candidates", default="claim_nli_v1")
    ap.add_argument("--batch-size", type=int, default=64)
    ap.add_argument("--limit", type=int, default=0, help="лише для перевірки")
    a = ap.parse_args()
    out = REPORTS_DIR / "m11_factcheck" / a.run
    if (out / "summary.json").exists():
        raise FileExistsError(f"{a.run} уже є — нова назва запуску.")
    mdir = MODELS_DIR / "m11_factcheck" / a.model_run
    cfg = json.loads((mdir / "config_prizma.json").read_text(encoding="utf-8"))
    t0 = time.time()
    c = pd.read_csv(REPORTS_DIR / "m11_factcheck" / a.candidates / "candidates.csv")
    if a.limit:
        c = c.head(a.limit)
    fc = sqlite3.connect(f"file:{DATA_DIR / 'factcheck' / 'refutations.sqlite'}?mode=ro", uri=True)
    claims = {}
    for ch, mid in set(zip(c.ref_channel, c.ref_msg_id.astype("int64"))):
        t = fc.execute("SELECT title FROM posts WHERE channel=? AND msg_id=?", (ch, int(mid))).fetchone()
        claims[(ch, mid)] = VERDICT.sub("", (t[0] if t else "") or "").split(" | ")[0].strip()
    txt = post_texts(set(zip(c.channel, c.msg_id.astype("int64"))))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    bf16 = device.type == "cuda" and torch.cuda.is_bf16_supported()
    tok = AutoTokenizer.from_pretrained(mdir)
    model = AutoModelForSequenceClassification.from_pretrained(mdir, torch_dtype=torch.bfloat16 if bf16 else torch.float32).to(device)
    enc = Enc(tok, [claims[(r, int(m))] for r, m in zip(c.ref_channel, c.ref_msg_id)],
              [txt[(ch, int(m))] for ch, m in zip(c.channel, c.msg_id)], cfg["max_len"])
    order = np.argsort([len(x) for x in enc.e["input_ids"]])   # довжини поруч — менше доповнення, швидше
    p = np.zeros(len(c))
    p[order] = predict(model, enc, order, a.batch_size, tok.pad_token_id, device, bf16)
    c["p_xenc"] = np.round(p, 5)
    out.mkdir(parents=True, exist_ok=True)
    c[["ref_channel", "ref_msg_id", "kind", "channel", "msg_id", "e5", "lex", "p_xenc"]].to_csv(out / "scores.csv", index=False)
    thr = cfg["threshold"]
    summ = {"run": a.run, "model_run": a.model_run, "threshold": thr, "candidates": int(len(c)),
            "above_threshold": int((c.p_xenc >= thr).sum()) if thr is not None else None,
            "above_and_rule": int(((c.p_xenc >= thr) & (c.lex >= 0.60) & (c.e5 >= 0.90)).sum()) if thr is not None else None,
            "minutes": round((time.time() - t0) / 60, 1)}
    (out / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

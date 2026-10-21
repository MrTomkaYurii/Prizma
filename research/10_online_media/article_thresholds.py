"""Етап 6 (швидке виправлення): пороги технік для статей — спільний зсув δ, підібраний крос-валідацією.

Перевірка перенесення (`transfer_eval_v1`) показала: на абзацах статей модель бачить техніку вдвічі частіше, ніж вона є
(30 % проти 12,5 %), micro-F1 0,22 проти 0,45 на постах. До донавчання — найпростіше виправлення: підняти всі пороги
моделі (пороги з OOF на UNLP) на ОДНУ спільну величину δ. Один параметр на 200 абзацах — мала небезпека перенавчання;
δ обирається 5-кратною крос-валідацією (підбір на 4 частинах, оцінка на п'ятій), остаточне δ — на всіх 200.

    python research/10_online_media/article_thresholds.py --run article_thresholds_v1
Вихід: reports/m10_online_media/<run>/thresholds.json — пороги для статей і метрики до / після (CV).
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
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

OUT = REPORTS_DIR / "m10_online_media"


def base_thresholds() -> dict[str, float]:
    from prizma.data import unlp
    from prizma.text import infer
    post = json.loads((REPORTS_DIR / "m1_text" / "postprocess_Gemma_2-2B_plus_LoRA.json").read_text(encoding="utf-8"))
    z = np.load(REPORTS_DIR / "m1_text" / "gemma2_2b_lora_aug_v1" / "logits.npz")
    _, th = infer.calibration_from_oof(z["oof"], unlp.load().y_train)
    return {t: float(v) for t, v in zip(post["techniques"], th)}


def micro_f1(gold, P, th, techs, delta):
    pred = [{t for t in techs if p[t] >= min(th[t] + delta, 0.99)} for p in P]
    TP = sum(len(g & q) for g, q in zip(gold, pred)); FP = sum(len(q - g) for g, q in zip(gold, pred))
    FN = sum(len(g - q) for g, q in zip(gold, pred))
    anyg = np.array([bool(g) for g in gold]); anyp = np.array([bool(q) for q in pred])
    tp, fp, fn = (anyg & anyp).sum(), (~anyg & anyp).sum(), (anyg & ~anyp).sum()
    return {"micro_f1": 2 * TP / max(1, 2 * TP + FP + FN), "any_f1": 2 * tp / max(1, 2 * tp + fp + fn),
            "neutral_fpr": fp / max(1, (~anyg).sum()), "pred_any_share": float(anyp.mean())}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--scores", default="articles_scores_v1")
    ap.add_argument("--sample", default="transfer_v1")
    ap.add_argument("--labels", default="claude", help="версія розмітки статей: claude (v1) або claude_v2")
    a = ap.parse_args()
    th = base_thresholds()
    techs = list(th)
    ids = pd.read_csv(OUT / a.sample / "sample_ids.csv")
    gold = {r["idx"]: set(r["techniques"]) for r in map(json.loads, open(DATA_DIR / "annotation" / f"{a.sample}_labels_{a.labels}.jsonl", encoding="utf-8")) if "idx" in r}
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    G, P = [], []
    for r in ids.itertuples():
        row = con.execute("SELECT techniques FROM paragraph_scores WHERE channel=? AND msg_id=? AND idx=? AND run=?",
                          (r.channel, int(r.msg_id), int(r.par_idx), a.scores)).fetchone()
        if row:
            G.append(gold[r.idx]); P.append(json.loads(row[0]))
    if len(P) < len(ids):        # абзаци поза першими 40 — їх дорахувала transfer_eval у metrics; тут беремо наявні
        print(f"⚠ оцінки є для {len(P)} з {len(ids)} абзаців")
    grid = np.round(np.arange(0, 0.42, 0.02), 2)
    rng = np.random.default_rng(13); folds = rng.permutation(len(P)) % 5
    cv = []
    for k in range(5):
        tr = [i for i in range(len(P)) if folds[i] != k]; te = [i for i in range(len(P)) if folds[i] == k]
        best = max(grid, key=lambda d: micro_f1([G[i] for i in tr], [P[i] for i in tr], th, techs, d)["micro_f1"])
        cv.append({"delta": float(best), **micro_f1([G[i] for i in te], [P[i] for i in te], th, techs, best)})
    final = max(grid, key=lambda d: micro_f1(G, P, th, techs, d)["micro_f1"])
    res = {"run": a.run, "n": len(P), "base_thresholds": {t: round(v, 4) for t, v in th.items()},
           "delta": float(final), "article_thresholds": {t: round(min(v + final, 0.99), 4) for t, v in th.items()},
           "before_all": {k: round(v, 3) for k, v in micro_f1(G, P, th, techs, 0).items()},
           "after_all_in_sample": {k: round(v, 3) for k, v in micro_f1(G, P, th, techs, final).items()},
           "cv_5fold": {"deltas": [c["delta"] for c in cv],
                        **{k: round(float(np.mean([c[k] for c in cv])), 3) for k in ("micro_f1", "any_f1", "neutral_fpr", "pred_any_share")}},
           "note": "after_all_in_sample — оптимістична оцінка (δ підібрано на тих самих 200); чесна — cv_5fold."}
    (OUT / a.run).mkdir(parents=True, exist_ok=True)
    (OUT / a.run / "thresholds.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("n", "delta", "before_all", "after_all_in_sample", "cv_5fold")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

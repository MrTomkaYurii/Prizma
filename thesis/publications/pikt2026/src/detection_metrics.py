"""Якість виявлення маніпуляцій на закритому тесті UNLP 2025 (Private) для тез ПІКТ-2026.

Запуск з кореня репозиторію:  C:\\prizma\\.venv\\Scripts\\python.exe publications/pikt2026/src/detection_metrics.py
Логіти й процедура — як у research/core/C4_translation_aug/h4_full_eval.py (Платт і пороги з OOF, тест — середнє 5 моделей).
Результат: publications/pikt2026/src/detection_metrics.json (звіти в reports/ не змінюються).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))

from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import evaluate as ev  # noqa: E402

RUNS = {"TF-IDF + LR": "baseline_tfidf", "XLM-R-large": "xlmr_large_v1", "Gemma 2-2B + LoRA": "gemma2_2b_lora_v1",
        "Gemma 2-2B + LoRA + переклади": "gemma2_2b_lora_aug_v1"}


def ci(fn, n, seed=2026, n_boot=1000):
    """90 % бутстреп за постами, як у prizma.text.metrics.bootstrap_ci."""
    rng = np.random.default_rng(seed)
    v = [fn(rng.integers(0, n, n)) for _ in range(n_boot)]
    return [round(float(np.quantile(v, .05)), 4), round(float(np.quantile(v, .95)), 4)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d = unlp.load()
    priv = (d.test["usage"] == "Private").to_numpy()
    y = d.y_test[priv]
    names = json.load(open(REPORTS_DIR / "m1_text" / "postprocess_Gemma_2-2B_plus_LoRA.json", encoding="utf-8"))["techniques"]
    res = {"n_private": int(priv.sum()), "share_manipulative_private": round(float((y.sum(1) > 0).mean()), 4),
           "always_yes_f1": round(float(2 * (y.sum(1) > 0).mean() / (1 + (y.sum(1) > 0).mean())), 4), "models": {}}
    for label, run in RUNS.items():
        z = np.load(REPORTS_DIR / "m1_text" / run / "logits.npz")
        r = ev.evaluate(run, z["oof"], z["test"], d.y_train, d.y_test, d.test["usage"], d.test["lang"])
        p = r.test_pred[priv]
        is_m, flag = y.sum(1) > 0, p.any(1)
        s = {
            "macro_f1": round(float(r.summary["test_private_macro_f1"]), 4),
            "macro_f1_ci90": [round(float(r.summary["test_private_ci_lo"]), 4), round(float(r.summary["test_private_ci_hi"]), 4)],
            "micro_f1": round(float(f1_score(y, p, average="micro", zero_division=0)), 4),
            "ece_raw": round(float(r.summary["test_ece_raw"]), 4),
            "ece_calibrated": round(float(r.summary["test_ece_calibrated"]), 4),
            "binary_precision": round(float(precision_score(is_m, flag)), 4),
            "binary_recall": round(float(recall_score(is_m, flag)), 4),
            "binary_f1": round(float(f1_score(is_m, flag)), 4),
            "binary_f1_ci90": ci(lambda i: f1_score(is_m[i], flag[i]), len(y)),
            "binary_fpr": round(float(flag[~is_m].mean()), 4),
        }
        s["binary_auc"] = round(float(roc_auc_score(is_m, r.test_probs[priv].max(1))), 4)
        s["per_technique_f1"] = {names[j]: round(float(f1_score(y[:, j], p[:, j], zero_division=0)), 3)
                                 for j in range(y.shape[1])}
        res["models"][label] = s
    out = Path(__file__).resolve().parent / "detection_metrics.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

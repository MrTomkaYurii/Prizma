"""H4: повне порівняння (5 фолдів) базової Gemma і Gemma з перекладами на тесті UNLP.

    python research/core/C4_translation_aug/h4_full_eval.py

Платт і пороги — з повних OOF кожної моделі; тест — середнє логітів 5 моделей фолдів (як у модулі 1).
Метрики: macro-F1 Private з бутстреп-ДІ, парна різниця з бутстрепом, uk/ru, FPR нейтральних постів за мовою.
Звіт: reports/m1_translation/h4_full_eval.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import evaluate as ev  # noqa: E402
from prizma.text import metrics as M  # noqa: E402

RUNS = {"base": "gemma2_2b_lora_v1", "aug": "gemma2_2b_lora_aug_v1"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d = unlp.load()
    lang = d.test["lang"]
    res, preds = {}, {}
    for key, run in RUNS.items():
        z = np.load(REPORTS_DIR / "m1_text" / run / "logits.npz")
        r = ev.evaluate(run, z["oof"], z["test"], d.y_train, d.y_test, d.test["usage"], lang)
        neutral = d.y_test.sum(1) == 0
        flag = r.test_pred.any(1)
        fpr = {l: round(float(flag[neutral & (lang == l).to_numpy()].mean()), 4) for l in ("uk", "ru")}
        s = {k: round(float(v), 4) if isinstance(v, float) else v for k, v in r.summary.items()}
        s["test_fpr_neutral"] = fpr
        s["test_fpr_gap_ru_minus_uk"] = round(fpr["ru"] - fpr["uk"], 4)
        res[key], preds[key] = s, r.test_pred
    # парна різниця Private (бутстреп по постах)
    priv = (d.test["usage"] == "Private").to_numpy()
    yb, pb, pa = d.y_test[priv], preds["base"][priv], preds["aug"][priv]
    rng = np.random.default_rng(2026)
    diffs = []
    for _ in range(1000):
        i = rng.integers(0, len(yb), len(yb))
        diffs.append(M.macro_f1(yb[i], pa[i]) - M.macro_f1(yb[i], pb[i]))
    diffs = np.array(diffs)
    res["private_diff_aug_minus_base"] = {
        "mean": round(float(M.macro_f1(yb, pa) - M.macro_f1(yb, pb)), 4),
        "ci95": [round(float(np.quantile(diffs, .025)), 4), round(float(np.quantile(diffs, .975)), 4)],
        "p_le_0": round(float((diffs <= 0).mean()), 4)}
    out = REPORTS_DIR / "m1_translation" / "h4_full_eval.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

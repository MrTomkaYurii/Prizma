"""H4: порівняння моделей технік за якістю і мовним зсувом на UNLP (фолд 0, однакове калібрування).

    python research/core/C4_translation_aug/language_bias_check.py gemma2_2b_lora_v1 gemma2_2b_lora_aug_v1

Для кожної моделі: Платт і пороги з OOF фолду 0 → macro-F1 на валідації фолду 0 і на всьому тесті (модель фолду 0),
частка хибних спрацювань на нейтральних постах (немає жодної техніки) окремо для uk і ru — на валідації фолду 0
і на тесті. Мовний «ярлик» = FPR(ru) − FPR(uk). Звіт: reports/m1_translation/language_bias_<моделі>.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import postprocess as pp  # noqa: E402
from prizma.text.metrics import macro_f1  # noqa: E402


def fpr_by_lang(P, th, Y, lang):
    neutral = Y.sum(1) == 0
    flag = (P >= th).any(1)
    return {l: {"n": int((neutral & (lang == l)).sum()), "fpr": round(float(flag[neutral & (lang == l)].mean()), 4)}
            for l in ("uk", "ru")}


def check(run: str, d) -> dict:
    z = np.load(REPORTS_DIR / "m1_text" / run / "logits.npz")
    f0 = z["folds"] == 0
    calib = pp.fit_platt(z["oof"][f0], d.y_train[f0])
    Pv = pp.apply_platt(z["oof"][f0], calib)
    th = pp.tune_thresholds(d.y_train[f0], Pv)
    Pt = pp.apply_platt(z["test_by_fold"][0], calib)
    lv, lt = d.train["lang"].to_numpy()[f0], d.test["lang"].to_numpy()
    res = {"val_macro_f1_fold0": round(float(macro_f1(d.y_train[f0], (Pv >= th).astype(int))), 4),
           "test_macro_f1_fold0": round(float(macro_f1(d.y_test, (Pt >= th).astype(int))), 4),
           "val_fpr_neutral": fpr_by_lang(Pv, th, d.y_train[f0], lv),
           "test_fpr_neutral": fpr_by_lang(Pt, th, d.y_test, lt)}
    for k in ("val", "test"):
        f = res[f"{k}_fpr_neutral"]
        res[f"{k}_fpr_gap_ru_minus_uk"] = round(f["ru"]["fpr"] - f["uk"]["fpr"], 4)
        res[f"{k}_macro_f1_by_lang"] = {}
    for l in ("uk", "ru"):
        m = lt == l
        res["test_macro_f1_by_lang"][l] = round(float(macro_f1(d.y_test[m], (Pt[m] >= th).astype(int))), 4)
    del res["val_macro_f1_by_lang"]
    return res


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    runs = sys.argv[1:] or ["gemma2_2b_lora_v1", "gemma2_2b_lora_aug_v1"]
    d = unlp.load()
    res = {r: check(r, d) for r in runs}
    out = REPORTS_DIR / "m1_translation" / f"language_bias_{'_vs_'.join(runs)}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(f"Звіт: {out}")


if __name__ == "__main__":
    main()

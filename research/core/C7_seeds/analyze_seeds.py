"""Зведення macro-F1 за трьома зернами (research/core/C7_seeds/PLAN.md).

    python research/core/C7_seeds/analyze_seeds.py --run seeds_c7_v1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT / "src"))

from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import postprocess as pp  # noqa: E402

MODELS = {"base": "gemma2_2b_lora_v1", "aug": "gemma2_2b_lora_aug_v1"}
SEEDS = (2026, 2027, 2028)


def scores(run: str, d) -> dict:
    z = np.load(REPORTS_DIR / "m1_text" / run / "logits.npz")
    done = ~np.isnan(z["oof"]).any(axis=1)
    assert done.all(), f"{run}: пораховано не всі фолди"
    platt = pp.fit_platt(z["oof"], d.y_train)
    p_oof = pp.apply_platt(z["oof"], platt)
    thr = pp.tune_thresholds(d.y_train, p_oof)
    pred = pp.predict(pp.apply_platt(z["test"], platt), thr)
    f = lambda y, x: float(f1_score(y, x, average="macro", zero_division=0))
    out = {"oof": f(d.y_train, pp.predict(p_oof, thr))}
    for part in ("Private", "Public"):
        m = (d.test["usage"] == part).to_numpy()
        out[part.lower()] = f(d.y_test[m], pred[m])
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    d = unlp.load()
    M = {"run": a.run, "models": {}}
    for tag, base in MODELS.items():
        runs = {s: base if s == 2026 else f"{base}_s{s}" for s in SEEDS}
        per = {s: scores(r, d) for s, r in runs.items() if (REPORTS_DIR / "m1_text" / r / "logits.npz").exists()}
        M["models"][tag] = {"per_seed": per, **{k: {"mean": float(np.mean([v[k] for v in per.values()])),
                            "sd": float(np.std([v[k] for v in per.values()], ddof=1)) if len(per) > 1 else None}
                            for k in ("oof", "private", "public")}}
    M["aug_minus_base"] = {k: M["models"]["aug"][k]["mean"] - M["models"]["base"][k]["mean"] for k in ("oof", "private", "public")}
    rep = REPORTS_DIR / "m1_text" / a.run
    rep.mkdir(parents=True, exist_ok=False)
    (rep / "metrics.json").write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(M, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

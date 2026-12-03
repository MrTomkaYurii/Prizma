"""C6: SQI-E каналів у формі (2.13) (поправка на подію лише на двомовних подіях) з двома 90 % інтервалами.

    python research/core/C6_review_dec/review_dec_channels.py --run review_dec_channels_v1

Інтервали як у review_checks.py (A9): узгоджений бета-інтервал моделі SQI і блоковий бутстреп за днями.
Звіт: reports/m3_sqi_e/<run>/channels.csv (+ metrics.json з параметрами агрегації) — для рис. 3.8.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "research" / "core" / "C2_sqi_e"))

from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.index import sqi  # noqa: E402
import review_dec_corpus as rd  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    rng = np.random.default_rng(2026)
    d, ch = rd.build("events_v2")
    d["x5"], _, _ = rd.event_base(d, "k1_a", valid_only=True)
    t, pr = sqi.source_scores(d, signal="x5", bootstrap=False)
    T = t.set_index("channel")[["SQI", "SQI_ci_lo", "SQI_ci_hi", "W", "posts"]].rename(
        columns={"SQI": "5_valid", "SQI_ci_lo": "ci_lo", "SQI_ci_hi": "ci_hi"})
    T = T.join(ch.set_index("channel")[["grp", "ref_label"]])
    d["_w"] = sqi.post_weights(d["date"], d["date"].max(), 30.0)
    d["_day"] = d["date"].dt.floor("D")
    rows = {}
    for c, g in d.groupby("channel"):
        day = g.groupby("_day").apply(lambda z: pd.Series({"S": (z._w * z.x5).sum(), "W": z._w.sum()}))
        Sd, Wd = day.S.to_numpy(), day.W.to_numpy()
        i = rng.integers(0, len(day), (1000, len(day)))
        rb = (pr["alpha"] + Sd[i].sum(1)) / (pr["alpha"] + pr["beta"] + Wd[i].sum(1))
        rows[c] = {"block_lo": 100 * (1 - np.quantile(rb, 0.95)), "block_hi": 100 * (1 - np.quantile(rb, 0.05)), "days": len(day)}
    T = T.join(pd.DataFrame(rows).T)
    rep = REPORTS_DIR / "m3_sqi_e" / a.run
    rep.mkdir(parents=True, exist_ok=False)
    T.sort_values("5_valid").round(3).to_csv(rep / "channels.csv", encoding="utf-8-sig")
    M = {"run": a.run, "signal": "5_valid (SQI-E, поправка лише на двомовних подіях)",
         "prior": {k: round(float(v), 4) for k, v in pr.items() if k in ("alpha", "beta", "m", "n0", "within_var")},
         "median_by_group": {g: round(float(v), 1) for g, v in T.groupby("grp")["5_valid"].median().items()},
         "ratio_block_to_beta_median": round(float(((T.block_hi - T.block_lo) / (T.ci_hi - T.ci_lo)).median()), 2)}
    (rep / "metrics.json").write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(M, ensure_ascii=False, indent=1))
    print("Звіт:", rep)


if __name__ == "__main__":
    main()

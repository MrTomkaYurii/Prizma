"""Підсумковий індекс SQI-L (лише корекція мови, без поправки на подію): рейтинг каналів з двома 90 % інтервалами
та перевірки стійкості, які раніше рахувались для форми з поправкою на подію.

    python research/core/C6_review_dec/sqil_channels.py --run sqil_channels_v1

Сигнал поста — оцінка детектора, донавченого на перекладах (варіант 3). Звіт: reports/m3_sqi_e/<run>/.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2, kendalltau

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
    t, pr = sqi.source_scores(d, signal="k1_a", bootstrap=False)
    T = t.set_index("channel")[["SQI", "SQI_ci_lo", "SQI_ci_hi", "W", "posts"]].rename(
        columns={"SQI": "3_lang", "SQI_ci_lo": "ci_lo", "SQI_ci_hi": "ci_hi"})
    T = T.join(ch.set_index("channel")[["grp", "ref_label"]])
    T["raw"] = sqi.source_scores(d, signal="k1_b", bootstrap=False)[0].set_index("channel")["SQI"]
    T["share_ru"] = d.groupby("channel")["lang"].apply(lambda s: (s == "ru").mean())
    d["_w"] = sqi.post_weights(d["date"], d["date"].max(), 30.0)
    d["_day"] = d["date"].dt.floor("D")
    rows = {}
    for c, g in d.groupby("channel"):
        day = g.assign(_s=g._w * g.k1_a).groupby("_day")[["_s", "_w"]].sum()
        Sd, Wd = day._s.to_numpy(), day._w.to_numpy()
        i = rng.integers(0, len(day), (1000, len(day)))
        rb = (pr["alpha"] + Sd[i].sum(1)) / (pr["alpha"] + pr["beta"] + Wd[i].sum(1))
        rows[c] = {"block_lo": 100 * (1 - np.quantile(rb, 0.95)), "block_hi": 100 * (1 - np.quantile(rb, 0.05))}
    T = T.join(pd.DataFrame(rows).T)

    L = T[T.ref_label.isin(["high", "low"])]
    low = (L.ref_label == "low").to_numpy()
    s = L["3_lang"].to_numpy()
    pairs = int(sum(h > l for h in s[~low] for l in s[low]))
    ratio = (T.block_hi - T.block_lo) / (T.ci_hi - T.ci_lo)
    order = T["3_lang"].sort_values()
    M = {"run": a.run, "signal": "3_lang (SQI-L)",
         "prior": {k: round(float(v), 4) for k, v in pr.items() if k in ("alpha", "beta", "m", "n0", "within_var")},
         "post_mean": round(float(d.k1_a.mean()), 4),
         "median_by_group": {g: round(float(v), 1) for g, v in T.groupby("grp")["3_lang"].median().items()},
         "lowest": [[c, round(float(v), 1), T.grp[c]] for c, v in order.head(5).items()],
         "highest": [[c, round(float(v), 1), T.grp[c]] for c, v in order.tail(14)[::-1].items()],
         "named": {c: round(float(T["3_lang"][c]), 1) for c in ("textyorgua", "radiosvoboda", "nabludatels", "openukraine")},
         "pairs_correct": f"{pairs} з {int(low.sum() * (~low).sum())}",
         "auc": round(rd.rc.auc_pairs(s, low), 4),
         "auc_without": {c: {v: round(rd.rc.auc_pairs(L.drop(c)[v].to_numpy(), (L.drop(c).ref_label == "low").to_numpy()), 4)
                             for v in ("raw", "3_lang")} for c in ("textyorgua", "radiosvoboda")},
         "kendall_vs_raw": round(float(kendalltau(T["raw"], T["3_lang"]).statistic), 3),
         "ratio_block_to_beta": {"median": round(float(ratio.median()), 2), "min": round(float(ratio.min()), 2),
                                 "max": round(float(ratio.max()), 2)}}

    def z_(v):
        return (v - v.mean()) / v.std()
    X1 = np.column_stack([np.ones(len(L)), z_(L.share_ru.to_numpy())])
    X2 = np.column_stack([X1, z_(L["3_lang"].to_numpy())])
    y = low.astype(float)
    (_, l1), (b2, l2) = rd.firth(X1, y), rd.firth(X2, y)
    M["firth"] = {"coef_sqi_l": round(float(b2[2]), 3), "p": round(float(chi2.sf(max(2 * (l2 - l1), 0), 1)), 3)}

    M["tau_days"] = {}
    for tau in (15.0, 60.0):
        u = sqi.source_scores(d, signal="k1_a", params=sqi.SQIParams(tau_days=tau), bootstrap=False)[0].set_index("channel")["SQI"]
        M["tau_days"][str(int(tau))] = {"auc": round(rd.rc.auc_pairs(u[L.index].to_numpy(), low), 4),
                                        "kendall_vs_30": round(float(kendalltau(u[T.index], T["3_lang"]).statistic), 3)}
    rep = REPORTS_DIR / "m3_sqi_e" / a.run
    rep.mkdir(parents=True, exist_ok=False)
    T.sort_values("3_lang").round(3).to_csv(rep / "channels.csv", encoding="utf-8-sig")
    (rep / "metrics.json").write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(M, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

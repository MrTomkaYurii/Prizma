"""Узгодженість розмітників політичного шару (кодова книга v2): автор ↔ моделі, модель ↔ модель.

    python research/07_political_layer/agreement_v2.py --run agreement_v1

На спільних постах для кожної пари розмітників: α Кріппендорфа (номінальна) і частка збігів для
  * relevant (0/1);
  * «є наратив» (0/1) і кожен наратив окремо (якщо трапляється);
  * мішені: для кожного актора A1–A10 — категорія «немає / T- / T0 / T+» (одиниця — пара пост × актор, лише політичні
    пости за обома розмітниками) і окремо «згаданий як мішень чи ні»;
  * тон за умови, що обидва назвали актора мішенню.
Звіт: reports/m7_political/<run>/metrics.json.
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
sys.path.insert(0, str(ROOT / "src"))

from prizma.annotate import political as P  # noqa: E402
from prizma.annotate.core import NARRATIVES, krippendorff_alpha_nominal  # noqa: E402
from prizma.config import REPORTS_DIR  # noqa: E402

CAT = {None: 0, "T-": 1, "T0": 2, "T+": 3}


def stats(x: np.ndarray, y: np.ndarray) -> dict:
    data = np.vstack([x, y]).astype(float)
    a = krippendorff_alpha_nominal(data) if len(set(data.ravel())) > 1 else float("nan")
    return {"n": int(len(x)), "alpha": round(float(a), 3), "agree": round(float((x == y).mean()), 3)}


def compare(L, a1: str, a2: str) -> dict:
    A = L[L.annotator == a1].set_index(["channel", "msg_id"])
    B = L[L.annotator == a2].set_index(["channel", "msg_id"])
    common = A.index.intersection(B.index)
    A, B = A.loc[common], B.loc[common]
    res = {"posts": int(len(common)), "relevant": stats(A.relevant.to_numpy(), B.relevant.to_numpy())}
    both = (A.relevant.to_numpy() == 1) & (B.relevant.to_numpy() == 1)
    na = np.array([len(n) > 0 for n in A.narratives])[both]; nb = np.array([len(n) > 0 for n in B.narratives])[both]
    res["any_narrative"] = stats(na.astype(int), nb.astype(int))
    res["narratives"] = {}
    for n in NARRATIVES:
        xa = np.array([n in v for v in A.narratives])[both].astype(int); xb = np.array([n in v for v in B.narratives])[both].astype(int)
        if xa.sum() + xb.sum() > 0:
            res["narratives"][n] = {**stats(xa, xb), "count": [int(xa.sum()), int(xb.sum())]}
    ta = [{t["actor"]: t["tone"] for t in v} for v in A.targets[both]]
    tb = [{t["actor"]: t["tone"] for t in v} for v in B.targets[both]]
    cat_a = np.array([CAT[d.get(ac)] for d in ta for ac in P.ACTORS]); cat_b = np.array([CAT[d.get(ac)] for d in tb for ac in P.ACTORS])
    res["target_tone_all_actors"] = stats(cat_a, cat_b)
    res["target_presence"] = stats((cat_a > 0).astype(int), (cat_b > 0).astype(int))
    m = (cat_a > 0) & (cat_b > 0)
    res["tone_given_both_target"] = stats(cat_a[m], cat_b[m])
    res["by_actor"] = {}
    for k, ac in enumerate(P.ACTORS):
        xa, xb = cat_a[k::len(P.ACTORS)], cat_b[k::len(P.ACTORS)]
        if (xa > 0).sum() + (xb > 0).sum() > 0:
            res["by_actor"][ac] = {**stats(xa, xb), "count": [int((xa > 0).sum()), int((xb > 0).sum())]}
    return res


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    L = P.load_labels()
    annot = sorted(L.annotator.unique())
    out = {"annotators": {k: int(v) for k, v in L.groupby("annotator").size().items()}, "pairs": {}}
    for x, y in itertools.combinations(annot, 2):
        r = compare(L, x, y)
        if r["posts"] >= 20:
            out["pairs"][f"{x}~{y}"] = r
            print(f"{x} ~ {y}: постів {r['posts']} · relevant α {r['relevant']['alpha']} ({r['relevant']['agree']:.0%}) · "
                  f"наратив α {r['any_narrative']['alpha']} · мішень+тон α {r['target_tone_all_actors']['alpha']} · "
                  f"наявність мішені α {r['target_presence']['alpha']} · тон за спільної мішені α {r['tone_given_both_target']['alpha']} "
                  f"({r['tone_given_both_target']['agree']:.0%}, n={r['tone_given_both_target']['n']})")
    rep = REPORTS_DIR / "m7_political" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "metrics.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Звіт: {rep}")


if __name__ == "__main__":
    main()

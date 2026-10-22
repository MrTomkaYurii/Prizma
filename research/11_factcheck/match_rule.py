"""Етап 5 кроку 11: вибір правила «те саме твердження» на розмічених парах claim_nli_v1 (Claude, 200 верхніх за lex).

    python research/11_factcheck/match_rule.py --run match_rule_v1
    python research/11_factcheck/match_rule.py --run match_rule_v2 --pairs claim_nli_v1 claim_nli_v1b   # 500 пар

Ознаки пари: lex (частка IDF-ваги основ твердження, що є в тексті), e5 (косинус), p_entail (NLI: текст → твердження).
Мітки: spread / debunk / topic / none. «Збіг» = spread ∪ debunk (те саме твердження).
Перебір простих порогових правил «lex ≥ a і p_entail ≥ b і e5 ≥ c»: найбільше збігів за точності ≥ 0,70 (критерій
README кроку 11), з бутстреп-інтервалом точності. Окремо: чи відрізняє p_entail «поширює» від «спростовує».
Застереження: розмічено лише верх рейтингу (lex ≥ 0,56), тому повноту (recall) по всьому корпусу не оцінено.
Звіт: reports/m11_factcheck/<run>/rule.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--pairs", nargs="+", default=["claim_nli_v1"])
    ap.add_argument("--min-precision", type=float, default=0.70)
    a = ap.parse_args()
    ann = DATA_DIR / "annotation"
    rows, lab = [], {}
    for name in a.pairs:   # pid у порціях не перетинаються (наступна порція продовжує нумерацію)
        rows += [json.loads(l) for l in open(ann / f"{name}_top_pairs.jsonl", encoding="utf-8")]
        lab.update({r["pid"]: r["label"] for r in map(json.loads, open(ann / f"{name}_labels_claude.jsonl", encoding="utf-8")) if "pid" in r})
    rows = [r for r in rows if r["pid"] in lab]
    X = np.array([[r["lex"], r["e5"], r["p_entail"]] for r in rows])
    y = np.array([lab[r["pid"]] in ("spread", "debunk") for r in rows])
    sp = np.array([lab[r["pid"]] == "spread" for r in rows])
    rng = np.random.default_rng(2026)
    cands = []
    for lt in np.round(np.arange(0.40, 1.0001, 0.025), 3):
        for et in (0.0, 0.3, 0.5, 0.7, 0.9):
            for ce in (0.0, 0.88, 0.9, 0.92):
                m = (X[:, 0] >= lt) & (X[:, 2] >= et) & (X[:, 1] >= ce)
                if m.sum() >= 15:
                    cands.append({"lex": float(lt), "p_entail": et, "e5": ce, "n": int(m.sum()),
                                  "precision": round(float(y[m].mean()), 3), "spread_share": round(float(sp[m].mean()), 3)})
    ok = [c for c in cands if c["precision"] >= a.min_precision]
    best = max(ok, key=lambda c: (c["n"], c["precision"])) if ok else max(cands, key=lambda c: c["precision"])
    m = (X[:, 0] >= best["lex"]) & (X[:, 2] >= best["p_entail"]) & (X[:, 1] >= best["e5"])
    boots = [y[m][rng.integers(0, m.sum(), m.sum())].mean() for _ in range(2000)]
    best["precision_ci95"] = [round(float(np.quantile(boots, .025)), 3), round(float(np.quantile(boots, .975)), 3)]
    res = {"run": a.run, "pairs": a.pairs, "n_labeled": int(len(y)), "n_match": int(y.sum()), "n_spread": int(sp.sum()),
           "baseline_precision_labeled": round(float(y.mean()), 3), "rule": best,
           "top_rules": sorted(ok, key=lambda c: -c["n"])[:10],
           "p_entail_mean": {"spread": round(float(X[sp, 2].mean()), 3), "debunk": round(float(X[y & ~sp, 2].mean()), 3),
                             "topic": round(float(X[~y, 2].mean()), 3)}}
    out = REPORTS_DIR / "m11_factcheck" / a.run
    out.mkdir(parents=True, exist_ok=True)
    (out / "rule.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("n_labeled", "n_match", "n_spread", "baseline_precision_labeled", "rule", "p_entail_mean")},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

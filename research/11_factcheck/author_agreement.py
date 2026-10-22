"""Узгодженість сліпої перевірки автора з розміткою Claude для пар «твердження ↔ пост» (крок 11).

    python research/11_factcheck/author_agreement.py --form author_check_claims_v1 --run author_agreement_v1

Вхід: заповнена форма DATA_DIR/annotation/<form>_filled.xlsx, ключ reports/m11_factcheck/<form>/author_key.csv,
мітки Claude <pairs>_labels_claude.jsonl. Метрики:
- збіг міток і α Кріппендорфа (номінальна) — для 4 класів і для «той самий / ні» (spread ∪ debunk);
- матриця «Claude × автор»;
- частка «той самий» за автором серед «так» і «ні» Claude і перезважена оцінка для всіх 200 розмічених пар
  (вибірка форми — 25 / 25, а не пропорційна);
- точність правила (lex ≥ 0,60 і e5 ≥ 0,90 з rule.json) за мітками автора на парах форми, що проходять правило;
- позиція: словник маркерів спростування (prizma.service.claims) проти «spread / debunk» автора.
Звіт: reports/m11_factcheck/<run>/agreement.json і pairs.csv (без текстів).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

LABELS = ["spread", "debunk", "topic", "none"]


def kripp_alpha_nominal(a, b):
    """α Кріппендорфа для двох розмітників, номінальна шкала, без пропусків."""
    pairs = list(zip(a, b)) + list(zip(b, a))
    n = len(pairs)
    cats = Counter(x for x, _ in pairs)
    d_o = sum(x != y for x, y in pairs) / n
    d_e = sum(cats[c] * cats[k] for c in cats for k in cats if c != k) / (n * (n - 1))
    return 1.0 - d_o / d_e if d_e > 0 else float("nan")


def boot_ci(f, n, rng, b=2000):
    v = [f(rng.integers(0, n, n)) for _ in range(b)]
    return [round(float(np.nanquantile(v, .025)), 3), round(float(np.nanquantile(v, .975)), 3)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--form", default="author_check_claims_v1")
    ap.add_argument("--pairs", default="claim_nli_v1")
    ap.add_argument("--rule", default="match_rule_v2")
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    ann = DATA_DIR / "annotation"
    rep = REPORTS_DIR / "m11_factcheck"
    form = pd.read_excel(ann / f"{a.form}_filled.xlsx", sheet_name="пари")
    key = pd.read_csv(rep / a.form / "author_key.csv")
    rows = {r["pid"]: r for r in map(json.loads, open(ann / f"{a.pairs}_top_pairs.jsonl", encoding="utf-8"))}
    claude = {r["pid"]: r["label"] for r in map(json.loads, open(ann / f"{a.pairs}_labels_claude.jsonl", encoding="utf-8")) if "pid" in r}
    rule = json.loads((rep / a.rule / "rule.json").read_text(encoding="utf-8"))["rule"]

    d = form.merge(key, on="form_id")
    d["author"] = d["мітка"].astype(str).str.strip().str.lower()
    assert d["author"].isin(LABELS).all(), d.loc[~d["author"].isin(LABELS), "author"].tolist()
    d["claude"] = d["pid"].map(claude)
    d["lex"] = d["pid"].map(lambda p: rows[p]["lex"])
    d["e5"] = d["pid"].map(lambda p: rows[p]["e5"])
    d["p_entail"] = d["pid"].map(lambda p: rows[p]["p_entail"])
    same = lambda s: s.isin(["spread", "debunk"])  # noqa: E731
    d["author_same"], d["claude_same"] = same(d["author"]), same(d["claude"])
    d["in_rule"] = (d["lex"] >= rule["lex"]) & (d["e5"] >= rule["e5"]) & (d["p_entail"] >= rule["p_entail"])
    from prizma.service.claims import DEBUNK  # словник маркерів, як у застосуванні правила
    d["marker_debunk"] = d["pid"].map(lambda p: bool(DEBUNK.search(rows[p]["text"])))

    rng = np.random.default_rng(2026)
    n = len(d)
    A, C = d["author"].to_numpy(), d["claude"].to_numpy()
    As, Cs = d["author_same"].to_numpy(), d["claude_same"].to_numpy()
    res = {"run": a.run, "form": a.form, "n": n, "author_counts": d["author"].value_counts().to_dict(),
           "claude_counts": d["claude"].value_counts().to_dict(),
           "agree_4": round(float((A == C).mean()), 3), "alpha_4": round(kripp_alpha_nominal(A, C), 3),
           "alpha_4_ci95": boot_ci(lambda i: kripp_alpha_nominal(A[i], C[i]), n, rng),
           "agree_same": round(float((As == Cs).mean()), 3), "alpha_same": round(kripp_alpha_nominal(As, Cs), 3),
           "alpha_same_ci95": boot_ci(lambda i: kripp_alpha_nominal(As[i], Cs[i]), n, rng),
           "confusion_claude_rows_author_cols": pd.crosstab(d["claude"], d["author"]).reindex(index=LABELS, columns=LABELS, fill_value=0).to_dict("index")}
    # перезважена частка «той самий» для 200 пар: форма бере 25 «так» / 25 «ні» Claude, а не пропорційно
    p_yes = float(d.loc[d.claude_same, "author_same"].mean())
    p_no = float(d.loc[~d.claude_same, "author_same"].mean())
    share_yes = float(np.mean([claude[p] in ("spread", "debunk") for p in claude]))
    res["author_same_given_claude_yes"] = round(p_yes, 3)
    res["author_same_given_claude_no"] = round(p_no, 3)
    res["top200_same_share_claude"] = round(share_yes, 3)
    res["top200_same_share_author_reweighted"] = round(p_yes * share_yes + p_no * (1 - share_yes), 3)
    r = d[d.in_rule]
    res["rule"] = {k: rule[k] for k in ("lex", "e5", "p_entail")}
    res["rule_pairs_in_form"] = int(len(r))
    if len(r):
        res["rule_precision_author"] = round(float(r["author_same"].mean()), 3)
        res["rule_precision_claude_same_pairs"] = round(float(r["claude_same"].mean()), 3)
        ri = r["author_same"].to_numpy()
        res["rule_precision_author_ci95"] = boot_ci(lambda i: ri[i].mean(), len(ri), rng)
    s = d[d.author_same]
    res["stance_author_same_n"] = int(len(s))
    res["stance_marker_vs_author"] = {
        "debunk_precision": round(float((s.loc[s.marker_debunk, "author"] == "debunk").mean()), 3) if s.marker_debunk.any() else None,
        "debunk_recall": round(float(s.loc[s.author == "debunk", "marker_debunk"].mean()), 3) if (s.author == "debunk").any() else None,
        "agree": round(float(((s.author == "debunk") == s.marker_debunk).mean()), 3)}
    out = rep / a.run
    out.mkdir(parents=True, exist_ok=True)
    (out / "agreement.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    d[["form_id", "pid", "claude", "author", "lex", "e5", "in_rule", "marker_debunk"]].to_csv(out / "pairs.csv", index=False)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

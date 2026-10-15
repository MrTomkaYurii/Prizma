"""Порівняння моделі підсвітки з таблицею лідерів UNLP 2025 (Subtask 2) за двома визначеннями F1.

Організатори (Sydorskyi et al., 2025, розд. 5.2) рахують «token-level F1»: токени виділяються з еталонних і
передбачених фрагментів, TP/FP/FN — за перетином токенів; код метрики опубліковано лише як ноутбук Kaggle (без
доступу до тексту). Переможці (GA, 0,641) валідувались за character-level F1. Тому рахуємо обидва:
  • char-F1 (micro): символи всередині фрагментів;
  • word-F1 (micro): слово = послідовність непробільних символів; слово позитивне, якщо перетинається з фрагментом;
  • word-F1 (macro по постах) — додатковий варіант усереднення.
Довірчі інтервали — бутстреп за постами (2 000 повторів). Нічого не перенавчає: беремо збережені передбачення тесту.

    python research/02_spans/official_metric.py --run spans_metric_v1
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402

LEADERBOARD = {"1. GA": 0.64058, "2. CVisBetter_SEU": 0.60456, "3. MolodiAmbitni": 0.60001, "4. OpenBabylon": 0.59096,
               "5. KCRL": 0.58434, "6. CUET_DuoVation": 0.58023}
WORD = re.compile(r"\S+")


def counts_char(text, gold, pred):
    g = np.zeros(len(text), bool); p = np.zeros(len(text), bool)
    for s, e in gold: g[s:e] = True
    for s, e in pred: p[s:e] = True
    return int((g & p).sum()), int((~g & p).sum()), int((g & ~p).sum())


def counts_word(text, gold, pred):
    def lab(spans):
        return np.array([any(s < m.end() and m.start() < e for s, e in spans) for m in WORD.finditer(text)], bool)
    g, p = lab(gold), lab(pred)
    return int((g & p).sum()), int((~g & p).sum()), int((g & ~p).sum())


def f1(tp, fp, fn):
    return 0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn)


def evaluate(C: np.ndarray, rng, n_boot=2000) -> dict:
    """C — матриця (пост × [TP, FP, FN]). micro-F1, macro-F1 по постах, 90 % бутстреп-інтервал micro."""
    micro = f1(*C.sum(0))
    per_post = [f1(*c) if c.sum() else 1.0 for c in C]  # пост без фрагментів і без передбачень — повний збіг
    boots = [f1(*C[rng.integers(0, len(C), len(C))].sum(0)) for _ in range(n_boot)]
    return {"micro": round(micro, 4), "ci90": [round(float(np.quantile(boots, .05)), 4), round(float(np.quantile(boots, .95)), 4)],
            "macro_posts": round(float(np.mean(per_post)), 4), "n_posts": int(len(C))}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--models", default="spans_xlmr_v1,spans_xlmr_aug_v1")
    a = ap.parse_args()
    out = REPORTS_DIR / "m1_spans" / a.run
    if out.exists():
        sys.exit(f"Запуск {a.run} уже існує — дайте нову назву.")
    d = unlp.load()
    sol = pd.read_csv(DATA_DIR / "raw" / "unlp2025" / "span_detection" / "solution.csv").set_index("id")
    gold = {i: ([] if not isinstance(v, str) else [tuple(map(int, x)) for x in ast.literal_eval(v)]) for i, v in sol.trigger_words.items()}
    text = dict(zip(d.test["id"], d.test["content"]))
    usage = dict(zip(d.test["id"], d.test["usage"]))
    lang = dict(zip(d.test["id"], d.test["lang"]))
    rng = np.random.default_rng(2026)
    res = {"run": a.run, "leaderboard_private": LEADERBOARD, "models": {}}
    for m in a.models.split(","):
        pred = {}
        for line in (REPORTS_DIR / "m1_spans" / m / "test_spans.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line); pred[r["id"]] = [tuple(x) for x in r["spans"]]
        ids = [i for i in d.test["id"] if i in pred]
        cc = {i: counts_char(text[i], gold.get(i, []), pred[i]) for i in ids}
        cw = {i: counts_word(text[i], gold.get(i, []), pred[i]) for i in ids}
        mr = {}
        for name, sel in [("private", lambda i: usage[i] == "Private"), ("public", lambda i: usage[i] == "Public"),
                          ("private_uk", lambda i: usage[i] == "Private" and lang[i] == "uk"),
                          ("private_ru", lambda i: usage[i] == "Private" and lang[i] == "ru")]:
            sid = [i for i in ids if sel(i)]
            mr[name] = {"char": evaluate(np.array([cc[i] for i in sid]), rng), "word": evaluate(np.array([cw[i] for i in sid]), rng)}
        p = mr["private"]
        mr["rank_private"] = {k: int(1 + sum(v > p[k]["micro"] for v in LEADERBOARD.values())) for k in ("char", "word")}
        res["models"][m] = mr
        print(f"{m}: Private char-F1 {p['char']['micro']} {p['char']['ci90']} · word-F1 {p['word']['micro']} {p['word']['ci90']}"
              f" · місце за char {mr['rank_private']['char']}, за word {mr['rank_private']['word']}")
    out.mkdir(parents=True)
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

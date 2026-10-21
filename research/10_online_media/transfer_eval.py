"""Етап 5–6: чи працює модель технік на статтях так само, як на постах? Рішення про донавчання.

Порівнюємо модель із ТІЄЮ САМОЮ розміткою (Claude, правила однакові) на двох вибірках:
  • статті: 200 абзаців (`transfer_v1`, оцінки — `paragraph_scores` запуску --scores; відсутні можна дорахувати --score-missing);
  • контроль: 100 постів Telegram (`tg_control_v1`, оцінки моделі — з бази застосунку).
Метрики: «є хоч одна техніка» (precision / recall / F1), частка хибних тривог на нейтральних текстах (FPR),
micro-F1 за мітками технік; бутстреп 2 000 повторів — 95 % інтервали й різниця «статті − пости».
Якщо є заповнена форма автора (author_check_transfer_v1.xlsx) — ще й узгодженість автор ~ Claude (κ Коена, «є техніка»).

Правило рішення (зафіксовано до підрахунку): донавчання, якщо micro-F1 на статтях нижчий, ніж на постах, більш ніж на 0,05
(і верхня межа 95 % інтервалу різниці < 0) АБО FPR на нейтральних абзацах вищий більш ніж на 10 п. п.;
інакше — лише перекалібрування порогів для статей.

    python research/10_online_media/transfer_eval.py --run transfer_eval_v1 --scores articles_scores_v1
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.collect.web_news import DB_PATH  # noqa: E402
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

TECH = ["appeal_to_fear", "fud", "loaded_language", "euphoria", "glittering_generalities", "bandwagon", "cliche",
        "cherry_picking", "whataboutism", "straw_man"]
ANN = DATA_DIR / "annotation"
OUT = REPORTS_DIR / "m10_online_media"


def labels(path: Path) -> dict[int, set[str]]:
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    return {r["idx"]: set(r["techniques"]) for r in rows if "idx" in r}


def metrics(gold: list[set], pred: list[set]) -> dict:
    g_any = np.array([bool(x) for x in gold]); p_any = np.array([bool(x) for x in pred])
    tp = int((g_any & p_any).sum()); fp = int((~g_any & p_any).sum()); fn = int((g_any & ~p_any).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0; rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    fpr = fp / max(1, int((~g_any).sum()))
    TP = sum(len(g & p) for g, p in zip(gold, pred)); FP = sum(len(p - g) for g, p in zip(gold, pred))
    FN = sum(len(g - p) for g, p in zip(gold, pred))
    micro = 2 * TP / (2 * TP + FP + FN) if TP + FP + FN else 0.0
    per = {}
    for t in TECH:
        tp_, fp_, fn_ = (sum((t in g) and (t in p) for g, p in zip(gold, pred)), sum((t not in g) and (t in p) for g, p in zip(gold, pred)),
                         sum((t in g) and (t not in p) for g, p in zip(gold, pred)))
        if tp_ + fn_ >= 3:
            per[t] = {"support": tp_ + fn_, "f1": round(2 * tp_ / (2 * tp_ + fp_ + fn_), 3)}
    return {"n": len(gold), "gold_any_share": round(float(g_any.mean()), 3), "pred_any_share": round(float(p_any.mean()), 3),
            "any_precision": round(prec, 3), "any_recall": round(rec, 3), "any_f1": round(f1, 3), "neutral_fpr": round(fpr, 3),
            "micro_f1": round(micro, 3), "per_technique": per}


def boot(gold_a, pred_a, gold_b, pred_b, key, n=2000, seed=13):
    rng = np.random.default_rng(seed)
    ia, ib = np.arange(len(gold_a)), np.arange(len(gold_b))
    da, db = [], []
    for _ in range(n):
        sa, sb = rng.choice(ia, len(ia)), rng.choice(ib, len(ib))
        da.append(metrics([gold_a[i] for i in sa], [pred_a[i] for i in sa])[key])
        db.append(metrics([gold_b[i] for i in sb], [pred_b[i] for i in sb])[key])
    da, db = np.array(da), np.array(db)
    q = lambda x: [round(float(np.quantile(x, .025)), 3), round(float(np.quantile(x, .975)), 3)]
    return {"articles_ci": q(da), "telegram_ci": q(db), "diff": round(float(np.mean(da - db)), 3), "diff_ci": q(da - db)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--scores", default="articles_scores_v1")
    ap.add_argument("--sample", default="transfer_v1")
    ap.add_argument("--control", default="tg_control_v1")
    ap.add_argument("--labels", default="claude", help="версія розмітки статей: claude (v1) або claude_v2")
    ap.add_argument("--score-missing", action="store_true", help="дорахувати моделями абзаци без оцінок (GPU)")
    a = ap.parse_args()

    # --- статті ---
    ids = pd.read_csv(OUT / a.sample / "sample_ids.csv")
    gold_art = labels(ANN / f"{a.sample}_labels_{a.labels}.jsonl")
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    pred_art, missing = {}, []
    for r in ids.itertuples():
        row = con.execute("SELECT detected FROM paragraph_scores WHERE channel=? AND msg_id=? AND idx=? AND run=?",
                          (r.channel, int(r.msg_id), int(r.par_idx), a.scores)).fetchone()
        if row is None:
            missing.append(r)
        else:
            pred_art[r.idx] = set(json.loads(row[0]))
    if missing and a.score_missing:
        from prizma.service.models import Models
        m = Models()
        texts = [json.loads(l)["text"] for l in open(ANN / f"{a.sample}_texts.jsonl", encoding="utf-8")]
        res = m.analyze([texts[r.idx - 1] for r in missing])
        for r, x in zip(missing, res):
            pred_art[r.idx] = set(x["detected"])
        missing = []
    keys = sorted(pred_art)
    ga, pa = [gold_art[i] for i in keys], [pred_art[i] for i in keys]

    # --- контроль: пости Telegram ---
    ctrl = pd.read_csv(OUT / a.control / "sample_ids.csv")
    gold_tg = labels(ANN / f"{a.control}_labels_claude.jsonl")
    app = sorted((DATA_DIR / "app").glob("app_v*.sqlite"), key=lambda p: int(p.stem[5:]))[-1]
    ac = sqlite3.connect(f"file:{app}?mode=ro", uri=True)
    det = dict(ac.execute("SELECT id, detected FROM news WHERE id IN (%s)" % ",".join("?" * len(ctrl)), list(ctrl.id)).fetchall())
    gt = [gold_tg[r.idx] for r in ctrl.itertuples()]
    pt = [set(filter(None, (det.get(r.id) or "").split(","))) for r in ctrl.itertuples()]

    res = {"run": a.run, "scores": a.scores, "articles": metrics(ga, pa), "telegram": metrics(gt, pt),
           "articles_missing_scores": len(missing),
           "bootstrap": {k: boot(ga, pa, gt, pt, k) for k in ("micro_f1", "any_f1", "neutral_fpr")}}
    d_micro = res["bootstrap"]["micro_f1"]; d_fpr = res["bootstrap"]["neutral_fpr"]
    retrain = (d_micro["diff"] < -0.05 and d_micro["diff_ci"][1] < 0) or d_fpr["diff"] > 0.10
    res["decision"] = {"retrain": bool(retrain),
                       "rule": "micro-F1 статей нижчий на > 0,05 (95 % ІВ різниці < 0) або FPR нейтральних вищий на > 10 п. п.",
                       "text": "донавчання на абзацах статей" if retrain else "без донавчання; перекалібрувати пороги для статей"}

    form = ANN / f"author_check_{a.sample}.xlsx"
    if form.exists():
        f = pd.read_excel(form)
        cols = [c for c in f.columns if c not in ("form_id", "text", "коментар")]
        filled = f[cols].notna().any(axis=1) | f["коментар"].notna()
        if filled.sum() >= 10:
            key = pd.read_csv(OUT / a.sample / "author_key.csv").set_index("form_id").idx
            au = f[filled].apply(lambda r: f[cols].loc[r.name].notna().any() and (f[cols].loc[r.name].astype(str).str.strip() != "").any(), axis=1)
            cl = [bool(gold_art[key[fid]]) for fid in f[filled].form_id]
            from sklearn.metrics import cohen_kappa_score
            res["author_vs_claude"] = {"n": int(filled.sum()), "kappa_any": round(float(cohen_kappa_score(list(au), cl)), 3)}

    OUT.joinpath(a.run).mkdir(parents=True, exist_ok=True)
    (OUT / a.run / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("articles", "telegram", "decision")}, ensure_ascii=False, indent=1))
    if missing:
        print(f"⚠ без оцінок {len(missing)} абзаців (запустіть із --score-missing або дочекайтесь оцінювання)")


if __name__ == "__main__":
    main()

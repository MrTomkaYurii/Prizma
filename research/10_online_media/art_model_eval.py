"""Крок 10: чи допомогло донавчання на абзацах статей? Порівняння «до / після» на тих самих вибірках.

Моделі: --base (чинна, `gemma2_2b_lora_aug_v1`) і --new (UNLP + переклади + 1 000 абзаців статей `art_train_v1`,
розмітка Claude за правилом v2). Для обох — Платт і пороги з власних OOF на UNLP (як у застосунку), модель фолду 0.
Вибірки (жодна не входила до навчання):
  • статті: 200 відкладених абзаців `transfer_v1` (розмітка claude_v2);
  • контроль: 100 постів Telegram `tg_control_v1` (розмітка claude) — чи не зіпсувалися пости;
  • UNLP Private — середнє логітів 5 фолдів, macro-F1 і парна різниця з бутстрепом.
Довідково — чинна модель зі зсувом порогів для статей δ (article_thresholds_v2; δ підібрано на цих самих 200 абзацах,
тож оцінка оптимістична).

Правило рішення (зафіксовано до підрахунку): нова модель стає основною, якщо (1) micro-F1 на статтях зростає
(нижня межа 95 % ІВ різниці > 0) або FPR нейтральних абзаців знижується щонайменше на 10 п. п.; (2) micro-F1 на постах
Telegram падає не більше ніж на 0,05; (3) macro-F1 UNLP Private падає не більше ніж на 0,01.

    python research/10_online_media/art_model_eval.py --run art_model_eval_v1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import evaluate as ev  # noqa: E402
from prizma.text import infer  # noqa: E402
from prizma.text import metrics as M  # noqa: E402
from transfer_eval import ANN, OUT, labels, metrics  # noqa: E402

TECH = unlp.TECHNIQUES


def texts_of(name: str) -> dict[int, str]:
    return {r["idx"]: r["text"] for r in map(json.loads, open(ANN / f"{name}_texts.jsonl", encoding="utf-8"))}


def predict(run: str, texts: list[str], y_train) -> tuple[np.ndarray, np.ndarray]:
    z = np.load(REPORTS_DIR / "m1_text" / run / "logits.npz")
    calib, th = infer.calibration_from_oof(z["oof"], y_train)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tok, model = infer.load_gemma(dev, run=run)
    P = infer.score(texts, tok, model, calib, dev, batch=8)
    del model
    torch.cuda.empty_cache()
    return P, np.asarray(th)


def sets(P, th):
    return [{t for k, t in enumerate(TECH) if p[k] >= th[k]} for p in P]


def paired(gold, pa, pb, key, n=2000, seed=13):
    """Бутстреп різниці new − base на тих самих текстах."""
    rng = np.random.default_rng(seed)
    d = []
    for _ in range(n):
        i = rng.integers(0, len(gold), len(gold))
        g = [gold[j] for j in i]
        d.append(metrics(g, [pa[j] for j in i])[key] - metrics(g, [pb[j] for j in i])[key])
    full = metrics(gold, pa)[key] - metrics(gold, pb)[key]
    return {"diff": round(float(full), 4), "ci95": [round(float(np.quantile(d, .025)), 4), round(float(np.quantile(d, .975)), 4)]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--base", default="gemma2_2b_lora_aug_v1")
    ap.add_argument("--new", default="gemma2_2b_lora_art_v1")
    ap.add_argument("--sample", default="transfer_v1")
    ap.add_argument("--control", default="tg_control_v1")
    ap.add_argument("--train", default="art_train_v1")
    ap.add_argument("--control-labels", default="claude",
                    help="розмітка контрольних постів: claude (правило v1) або claude_v2 (переразмітка post hoc)")
    ap.add_argument("--article-thresholds", default="article_thresholds_v2")
    a = ap.parse_args()
    d = unlp.load()

    art, tg = texts_of(a.sample), texts_of(a.control)
    leak = set(art.values()) & set(texts_of(a.train).values())
    # однакові абзаци-шаблони (підписи видань, повтори з інших статей) могли потрапити в обидві вибірки — їх не оцінюємо
    ka = sorted(i for i in art if art[i] not in leak)
    kt = sorted(tg)
    gold_art = labels(ANN / f"{a.sample}_labels_claude_v2.jsonl")
    gold_tg = labels(ANN / f"{a.control}_labels_{a.control_labels}.jsonl")
    ga, gt = [gold_art[i] for i in ka], [gold_tg[i] for i in kt]

    res = {"run": a.run, "base": a.base, "new": a.new, "n_articles": len(ka), "n_telegram": len(kt),
           "excluded_duplicates_of_train": sorted(i for i in art if art[i] in leak),
           "control_labels": a.control_labels, "post_hoc": a.control_labels != "claude"}
    pred = {}
    for key, run in (("base", a.base), ("new", a.new)):
        P, th = predict(run, [art[i] for i in ka] + [tg[i] for i in kt], d.y_train)
        pa, pt = sets(P[:len(ka)], th), sets(P[len(ka):], th)
        pred[key] = (pa, pt)
        res[key] = {"articles": metrics(ga, pa), "telegram": metrics(gt, pt)}
        if key == "base":
            at = json.loads((OUT / a.article_thresholds / "thresholds.json").read_text(encoding="utf-8"))
            th_a = np.array([at["article_thresholds"][t] for t in TECH])
            res["base_article_thresholds_ref"] = {"delta": at["delta"], "articles": metrics(ga, sets(P[:len(ka)], th_a)),
                                                  "note": "δ підібрано на цих самих абзацах — оцінка оптимістична"}
    for k in ("micro_f1", "any_f1", "neutral_fpr"):
        res.setdefault("diff_new_minus_base", {})[k] = {
            "articles": paired(ga, pred["new"][0], pred["base"][0], k),
            "telegram": paired(gt, pred["new"][1], pred["base"][1], k)}

    # UNLP: середнє логітів 5 фолдів, Платт і пороги з OOF
    priv = (d.test["usage"] == "Private").to_numpy()
    up = {}
    for key, run in (("base", a.base), ("new", a.new)):
        z = np.load(REPORTS_DIR / "m1_text" / run / "logits.npz")
        r = ev.evaluate(run, z["oof"], z["test"], d.y_train, d.y_test, d.test["usage"], d.test["lang"])
        res[key]["unlp"] = {k: round(float(v), 4) if isinstance(v, float) else v for k, v in r.summary.items()}
        up[key] = r.test_pred[priv]
    yb = d.y_test[priv]
    rng = np.random.default_rng(2026)
    dd = []
    for _ in range(1000):
        i = rng.integers(0, len(yb), len(yb))
        dd.append(M.macro_f1(yb[i], up["new"][i]) - M.macro_f1(yb[i], up["base"][i]))
    res["diff_new_minus_base"]["unlp_private_macro_f1"] = {
        "diff": round(float(M.macro_f1(yb, up["new"]) - M.macro_f1(yb, up["base"])), 4),
        "ci95": [round(float(np.quantile(dd, .025)), 4), round(float(np.quantile(dd, .975)), 4)]}

    D = res["diff_new_minus_base"]
    c1 = D["micro_f1"]["articles"]["ci95"][0] > 0 or D["neutral_fpr"]["articles"]["diff"] <= -0.10
    c2 = D["micro_f1"]["telegram"]["diff"] >= -0.05
    c3 = D["unlp_private_macro_f1"]["diff"] >= -0.01
    res["decision"] = {"articles_better": bool(c1), "telegram_ok": bool(c2), "unlp_ok": bool(c3),
                       "adopt_new": bool(c1 and c2 and c3),
                       "rule": "статті: нижня межа ІВ micro-F1 > 0 або FPR −10 п. п.; пости: micro-F1 ≥ −0,05; UNLP Private ≥ −0,01"}
    OUT.joinpath(a.run).mkdir(parents=True, exist_ok=True)
    (OUT / a.run / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

"""Перевірка перенесення політичного шару «пост → стаття» на розмітці Claude (132 ліди статей, кодова книга v2).

    python research/10_online_media/article_targets_eval.py --run article_targets_eval_v1

Порівнюються дві одиниці оцінювання статті тим самим ансамблем targets_xlmr_claude_aug_v2:
  • «абзаци» — як зараз у застосунку (score_articles.py / service/articles.py): політичність = max по абзацах
    (article_scores.relevant_p), мішені й наративи — об'єднання по абзацах (найвища ймовірність на актора);
  • «лід» — score_article_targets.py: заголовок + перші 1 000 символів, одна оцінка на статтю.
Еталон — мітки Claude на тих самих лідах (configs/labels/labels_claude_political_articles_v1.tsv). Застереження: мітки
поставлено на лід, тож для «абзаців» мішені з глибини статті рахуються як хибні спрацювання — це консервативно щодо
«абзаців», але саме так застосунок показує статтю (блок мішеней поруч із заголовком).
Метрики — ті самі, що для постів (train_targets.scores: macro-F1 політичності, мішень+тон, «є наратив»;
α Кріппендорфа — author_agreement). Орієнтир — OOF на постах (reports/m7_political/targets_xlmr_claude_aug_v2).
**Правило (до підрахунку):** одиниця для застосунку — з вищим composite; перенесення прийнятне, якщо в обраної
одиниці relevant_f1 і actor_tone_macro_f1 не нижчі за постові OOF більш ніж на 0,10; інакше політичний блок статей
у застосунку позначається як «експериментальний».
Звіт: reports/m10_online_media/<run>/metrics.json.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "research" / "07_political_layer"))
from prizma.annotate.political import ACTORS, NARRATIVES  # noqa: E402
from prizma.config import PRIZMA_HOME, REPORTS_DIR  # noqa: E402
from load_claude_labels_v2 import parse  # noqa: E402
from train_targets import author_agreement, scores  # noqa: E402

TONE = {"T-": 1, "T0": 2, "T+": 3, "neg": 1, "neu": 2, "pos": 3}
REL_TH, NARR_SHOW, TARGET_TH = 0.7, 0.6, 0.5   # як у застосунку (export_app_db.py)


def labels(path: Path, ids: pd.DataFrame):
    rows = {r["idx"]: r for r in parse(path)}
    n = len(ids)
    Y_rel = np.zeros(n, int); Y_narr = np.zeros((n, len(NARRATIVES)), int); Y_act = np.zeros((n, len(ACTORS)), int)
    for i, idx in enumerate(ids.idx):
        r = rows[idx]
        Y_rel[i] = r["relevant"]
        for c in r["narratives"]:
            Y_narr[i, NARRATIVES.index(c)] = 1
        for t in r["targets"]:
            Y_act[i, ACTORS.index(t["actor"])] = TONE[t["tone"]]
    return Y_rel, Y_narr, Y_act


def lead_preds(ids, tag, rel_th):
    an = sqlite3.connect(f"file:{PRIZMA_HOME / 'data' / 'analysis.sqlite'}?mode=ro", uri=True)
    d = pd.read_sql("SELECT * FROM article_target_scores WHERE model = ?", an, params=(tag,))
    d = ids.merge(d, on=["channel", "msg_id"], how="left")
    if d.relevant_p.isna().any():
        raise SystemExit(f"Немає оцінок лідів для {int(d.relevant_p.isna().sum())} статей — спершу score_article_targets.py --keys …")
    rel = (d.relevant_p.to_numpy() >= rel_th).astype(int)
    narr = (d[NARRATIVES].to_numpy() >= NARR_SHOW).astype(int) * rel[:, None]
    act = np.zeros((len(d), len(ACTORS)), int)
    for k, ac in enumerate(ACTORS):
        P = d[[f"{ac}_{s}" for s in ["none", "neg", "neu", "pos"]]].to_numpy()
        act[:, k] = np.where(P[:, 0] < TARGET_TH, P[:, 1:].argmax(1) + 1, 0) * rel
    return rel, narr, act, d.relevant_p.to_numpy()


def paragraph_preds(ids, run, rel_th):
    web = sqlite3.connect(f"file:{PRIZMA_HOME / 'data' / 'web' / 'articles.sqlite'}?mode=ro", uri=True)
    n = len(ids)
    rel = np.zeros(n, int); narr = np.zeros((n, len(NARRATIVES)), int); act = np.zeros((n, len(ACTORS)), int); prel = np.zeros(n)
    for i, (ch, mid) in enumerate(zip(ids.channel, ids.msg_id)):
        s = web.execute("SELECT relevant_p FROM article_scores WHERE channel=? AND msg_id=? AND run=?", (ch, int(mid), run)).fetchone()
        prel[i] = s[0] if s and s[0] is not None else 0.0
        rel[i] = int(prel[i] >= rel_th)
        best = {}
        for nj, tj in web.execute("SELECT narratives, targets FROM paragraph_scores WHERE channel=? AND msg_id=? AND run=? AND idx >= 0",
                                  (ch, int(mid), run)):
            for x in json.loads(nj or "[]"):
                if x["p"] >= NARR_SHOW:
                    narr[i, NARRATIVES.index(x["code"])] = 1
            for x in json.loads(tj or "[]"):
                if x["p"] > best.get(x["actor"], (0, ""))[0]:
                    best[x["actor"]] = (x["p"], x["tone"])
        for ac, (_, tone) in best.items():
            act[i, ACTORS.index(ac)] = TONE[tone]
        narr[i] *= rel[i]; act[i] *= rel[i]
    return rel, narr, act, prel


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--sample", default="political_articles_v1")
    ap.add_argument("--labels", default="configs/labels/labels_claude_political_articles_v1.tsv")
    ap.add_argument("--lead-tag", default="targets_xlmr_claude_aug_v2_ens_lead")
    ap.add_argument("--paragraph-run", default="articles_scores_art_v1")
    ap.add_argument("--posts-ref", default="targets_xlmr_claude_aug_v2")
    a = ap.parse_args()
    out = REPORTS_DIR / "m10_online_media" / a.run
    if (out / "metrics.json").exists():
        raise FileExistsError(f"{a.run} уже є — нова назва.")
    ids = pd.read_csv(REPORTS_DIR / "m10_online_media" / a.sample / "sample_ids.csv")
    Y_rel, Y_narr, Y_act = labels(REPO / a.labels, ids)
    ref = json.loads((REPORTS_DIR / "m7_political" / a.posts_ref / "metrics.json").read_text(encoding="utf-8"))["oof"]
    res = {"run": a.run, "n": int(len(ids)), "claude_relevant_share": round(float(Y_rel.mean()), 3),
           "claude_with_targets": int((Y_act > 0).any(1).sum()), "claude_with_narratives": int(Y_narr.any(1).sum()),
           "posts_oof_reference": {k: ref[k] for k in ("relevant_f1", "actor_tone_macro_f1", "any_narrative_f1", "composite")},
           "units": {}}
    for name, fn, arg in [("paragraphs_max", paragraph_preds, a.paragraph_run), ("lead", lead_preds, a.lead_tag)]:
        rel, narr, act, prel = fn(ids, arg, REL_TH)
        sc = {k: round(float(v), 3) for k, v in scores(Y_rel, Y_narr, Y_act, rel, narr, act).items()}
        res["units"][name] = {"scores": sc, "alpha_vs_claude": author_agreement(Y_rel, Y_act, Y_narr, rel, act, narr),
                              "predicted_relevant_share": round(float(rel.mean()), 3),
                              "mean_relevant_p_on_claude_nonpolitical": round(float(prel[Y_rel == 0].mean()), 3) if (Y_rel == 0).any() else None,
                              "targets_per_article": round(float((act > 0).sum(1).mean()), 2)}
    best = max(res["units"], key=lambda u: res["units"][u]["scores"]["composite"])
    b = res["units"][best]["scores"]
    res["decision"] = {"unit": best,
                       "transfer_ok": bool(b["relevant_f1"] >= ref["relevant_f1"] - 0.10 and b["actor_tone_macro_f1"] >= ref["actor_tone_macro_f1"] - 0.10),
                       "rule": "одиниця з вищим composite; прийнятно, якщо relevant_f1 і actor_tone_macro_f1 ≥ постові OOF − 0,10"}
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()

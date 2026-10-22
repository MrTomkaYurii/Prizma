"""Етап 7 кроку 11: власна модель збігів «спростоване твердження ↔ пост» — перехресний енкодер XLM-R-large.

    python research/11_factcheck/train_claim_matcher.py --run claim_xenc_v1
    python research/11_factcheck/train_claim_matcher.py --run claim_xenc_smoke --smoke     # перевірка за 2–3 хв

Навіщо: правило (lex ≥ 0,60 і e5 ≥ 0,90) точне (0,70 за Claude, 0,92 за автором), але ловить ≈ 1/5 розмічених збігів,
бо спирається на спільні рідкісні слова. Перехресний енкодер читає твердження й текст разом і може впізнати переказ.

Дані: усі розмічені Claude пари (claim_nli_v1 — верх рейтингу lex, v1b — ранги 201–500, v1c — страти з високим e5
і нижчим lex); «збіг» = spread ∪ debunk. Тексти постів беруться з баз повністю (як при застосуванні), твердження —
заголовок спростування без вердикту. 50 пар форми автора (author_check_claims_v1) у навчання НЕ входять: це
незалежний тест із мітками автора.
Оцінювання: 5 фолдів, згруповано за твердженням (одне твердження не буває і в навчанні, і в перевірці) → OOF-
ймовірності. Поріг — найменший, за якого OOF-точність ≥ --min-precision (0,80); порівняння з правилом на тих самих
парах: точність, повнота (серед розмічених збігів), PR-AUC. Застереження: розмічені пари — не випадкова вибірка
корпусу (верх рейтингу + страти), тож повнота — частка від розмічених збігів, а не від усіх збігів корпусу.
Потім фінальна модель на всіх розмічених парах (крім форми) → тест на формі автора → ваги для apply.
Звіт: reports/m11_factcheck/<run>/metrics.json, oof.csv; ваги: MODELS_DIR/m11_factcheck/<run>/.
"""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupKFold
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, MODELS_DIR, REPORTS_DIR  # noqa: E402

PAIRS = ["claim_nli_v1", "claim_nli_v1b", "claim_nli_v1c"]
SAME = {"spread", "debunk"}


def post_texts(keys) -> dict:
    """Тексти постів / статей так само, як при застосуванні (apply_matches.texts_for): пост повністю, стаття — заголовок + 1 500 симв."""
    tg = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    web = sqlite3.connect(f"file:{DATA_DIR / 'web' / 'articles.sqlite'}?mode=ro", uri=True)
    out = {}
    for ch, mid in keys:
        if ch.startswith("web:"):
            row = web.execute("SELECT COALESCE(title,'') || ' ' || substr(text, 1, 1500) FROM posts WHERE channel=? AND msg_id=?", (ch, int(mid))).fetchone()
        else:
            row = tg.execute("SELECT text FROM posts WHERE channel=? AND msg_id=?", (ch, int(mid))).fetchone()
        out[(ch, int(mid))] = (row[0] if row else "") or ""
    return out


def load_pairs(names, form_key: Path | None):
    ann = DATA_DIR / "annotation"
    rows, lab = [], {}
    for n in names:
        rows += [json.loads(l) for l in open(ann / f"{n}_top_pairs.jsonl", encoding="utf-8")]
        lab.update({r["pid"]: r["label"] for r in map(json.loads, open(ann / f"{n}_labels_claude.jsonl", encoding="utf-8")) if "pid" in r})
    d = pd.DataFrame([r for r in rows if r["pid"] in lab])
    d["label"] = d.pid.map(lab)
    d["y"] = d.label.isin(SAME).astype(int)
    d["group"] = d.ref_channel + "/" + d.ref_msg_id.astype("int64").astype(str)
    d["in_form"] = d.pid.isin(set(pd.read_csv(form_key).pid)) if form_key and form_key.exists() else False
    return d


class Enc:
    def __init__(self, tok, claims, texts, max_len):
        self.e = tok(list(claims), list(texts), truncation="only_second", max_length=max_len)

    def batch(self, idx, pad_id):
        ids = [self.e["input_ids"][i] for i in idx]
        L = max(map(len, ids))
        x = torch.full((len(ids), L), pad_id, dtype=torch.long)
        m = torch.zeros((len(ids), L), dtype=torch.long)
        for j, s in enumerate(ids):
            x[j, :len(s)] = torch.tensor(s)
            m[j, :len(s)] = 1
        return x, m


def predict(model, enc, idx, bs, pad_id, device, bf16):
    model.eval()
    out = []
    with torch.no_grad():
        for k in range(0, len(idx), bs):
            x, m = enc.batch(idx[k:k + bs], pad_id)
            with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=bf16):
                lo = model(input_ids=x.to(device), attention_mask=m.to(device)).logits[:, 0]
            out.append(torch.sigmoid(lo.float()).cpu().numpy())
    return np.concatenate(out) if out else np.zeros(0)


def train(a, tok, enc, tr, y, device, bf16, seed):
    torch.manual_seed(seed)
    model = AutoModelForSequenceClassification.from_pretrained(a.model, num_labels=1).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    steps = a.epochs * math.ceil(len(tr) / a.batch_size)
    sch = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    pos = max(1, int(y[tr].sum()))
    lossf = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(min(a.max_pos_weight, (len(tr) - pos) / pos), device=device))
    rng = np.random.default_rng(seed)
    for ep in range(a.epochs):
        model.train()
        perm = rng.permutation(tr)
        tot = 0.0
        for k in range(0, len(perm), a.batch_size):
            b = perm[k:k + a.batch_size]
            x, m = enc.batch(b, tok.pad_token_id)
            with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=bf16):
                lo = model(input_ids=x.to(device), attention_mask=m.to(device)).logits[:, 0]
            loss = lossf(lo.float(), torch.tensor(y[b], dtype=torch.float, device=device))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sch.step(); opt.zero_grad()
            tot += float(loss) * len(b)
        print(f"    епоха {ep + 1}/{a.epochs}: втрата {tot / len(perm):.4f}", flush=True)
    return model


def at_threshold(p, y, t):
    pred = p >= t
    tp = int((pred & (y == 1)).sum())
    return {"threshold": round(float(t), 4), "n_pred": int(pred.sum()), "tp": tp,
            "precision": round(tp / max(1, int(pred.sum())), 3), "recall": round(tp / max(1, int(y.sum())), 3)}


def pick_threshold(p, y, min_prec):
    """Найнижчий поріг з OOF-точністю ≥ min_prec серед порогів, що дають ≥ 10 спрацювань (найбільша повнота)."""
    best = None
    for t in np.unique(np.round(p, 4))[::-1]:
        r = at_threshold(p, y, t)
        if r["n_pred"] >= 10 and r["precision"] >= min_prec:
            best = r
    return best


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--pairs", nargs="+", default=PAIRS)
    ap.add_argument("--form", default="author_check_claims_v1")
    ap.add_argument("--model", default="xlm-roberta-large")
    ap.add_argument("--rule", default="match_rule_v2")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--max-len", type=int, default=320)
    ap.add_argument("--max-pos-weight", type=float, default=5.0)
    ap.add_argument("--min-precision", type=float, default=0.80)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--smoke", action="store_true", help="2 фолди, 1 епоха, 120 пар, max_len 128 — лише перевірка коду")
    a = ap.parse_args()
    rep = REPORTS_DIR / "m11_factcheck"
    out = rep / a.run
    if (out / "metrics.json").exists():
        raise FileExistsError(f"{a.run} уже є — нова назва запуску.")
    if a.smoke:
        a.folds, a.epochs, a.max_len = 2, 1, 128
    t0 = time.time()
    d = load_pairs(a.pairs, rep / a.form / "author_key.csv")
    if a.smoke:
        d = pd.concat([d[d.y == 1].head(30), d[(d.y == 0) & ~d.in_form].head(80), d[d.in_form].head(10)]).reset_index(drop=True)
    txt = post_texts(set(zip(d.channel, d.msg_id.astype("int64"))))
    d["post"] = [txt[(c, int(m))] or t for c, m, t in zip(d.channel, d.msg_id, d.text)]
    print(f"Пар: {len(d)} (збігів {int(d.y.sum())}), тверджень {d.group.nunique()}, у формі автора {int(d.in_form.sum())}", flush=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    bf16 = device.type == "cuda" and torch.cuda.is_bf16_supported()
    tok = AutoTokenizer.from_pretrained(a.model)
    enc = Enc(tok, d.claim, d.post, a.max_len)
    y = d.y.to_numpy()
    pool = np.where(~d.in_form.to_numpy())[0]          # навчання / OOF — без пар форми автора
    oof = np.full(len(d), np.nan)
    for f, (tr, va) in enumerate(GroupKFold(n_splits=a.folds).split(pool, y[pool], d.group.to_numpy()[pool])):
        tr, va = pool[tr], pool[va]
        print(f"Фолд {f + 1}/{a.folds}: навчання {len(tr)} (збігів {int(y[tr].sum())}), перевірка {len(va)}", flush=True)
        model = train(a, tok, enc, tr, y, device, bf16, a.seed + f)
        oof[va] = predict(model, enc, va, a.batch_size * 2, tok.pad_token_id, device, bf16)
        del model; torch.cuda.empty_cache()

    rule = json.loads((rep / a.rule / "rule.json").read_text(encoding="utf-8"))["rule"]
    d["rule"] = ((d.lex >= rule["lex"]) & (d.e5 >= rule["e5"]) & (d.p_entail >= rule["p_entail"])).astype(int)
    P, Y, R = oof[pool], y[pool], d.rule.to_numpy()[pool]
    res = {"run": a.run, "model": a.model, "pairs": a.pairs, "n_pairs": int(len(pool)), "n_match": int(Y.sum()),
           "n_claims": int(d.group.iloc[pool].nunique()), "params": {k: getattr(a, k.replace("-", "_")) for k in
                                                                   ["epochs", "lr", "batch_size", "max_len", "folds", "seed", "min_precision"]},
           "oof": {"roc_auc": round(float(roc_auc_score(Y, P)), 3), "pr_auc": round(float(average_precision_score(Y, P)), 3),
                   "pr_auc_e5": round(float(average_precision_score(Y, d.e5.to_numpy()[pool])), 3),
                   "pr_auc_lex": round(float(average_precision_score(Y, d.lex.to_numpy()[pool])), 3)},
           "rule": {**rule, **at_threshold(R.astype(float), Y, 0.5)}}
    thr = pick_threshold(P, Y, a.min_precision) or pick_threshold(P, Y, 0.70)
    res["model_at_threshold"] = thr
    if thr:
        res["model_at_rule_precision"] = pick_threshold(P, Y, res["rule"]["precision"])
        u = ((P >= thr["threshold"]) | (R == 1)).astype(float)
        res["rule_or_model"] = at_threshold(u, Y, 0.5)
    by = {}
    if "stratum" in d:
        for s, g in d.iloc[pool].assign(p=P).groupby(d.stratum.fillna("top500").iloc[pool]):
            by[s] = {"n": int(len(g)), "match": int(g.y.sum()),
                     "found": int(((g.p >= (thr or {}).get("threshold", 1.1)) & (g.y == 1)).sum())}
    res["by_stratum"] = by
    out.mkdir(parents=True, exist_ok=True)
    d.assign(p_oof=oof)[["pid", "group", "channel", "msg_id", "label", "y", "e5", "lex", "rule", "in_form", "p_oof"]].to_csv(out / "oof.csv", index=False)
    print(json.dumps({k: res[k] for k in ("oof", "rule", "model_at_threshold")}, ensure_ascii=False, indent=1), flush=True)

    # фінальна модель на всіх розмічених парах (крім форми) → тест на формі автора → ваги
    print("Фінальна модель на всіх парах…", flush=True)
    model = train(a, tok, enc, pool, y, device, bf16, a.seed)
    form = np.where(d.in_form.to_numpy())[0]
    if len(form) and thr:
        key = pd.read_csv(rep / a.form / "author_key.csv")
        filled = DATA_DIR / "annotation" / f"{a.form}_filled.xlsx"
        if filled.exists():
            fa = pd.read_excel(filled, sheet_name="пари").merge(key, on="form_id")
            auth = dict(zip(fa.pid, fa["мітка"].astype(str).str.strip().str.lower()))
            pf = predict(model, enc, form, a.batch_size * 2, tok.pad_token_id, device, bf16)
            ya = d.pid.iloc[form].map(auth).isin(SAME).astype(int).to_numpy()
            res["author_form"] = {"n": int(len(form)), "author_match": int(ya.sum()),
                                  "model": at_threshold(pf, ya, thr["threshold"]),
                                  "rule": at_threshold(d.rule.to_numpy()[form].astype(float), ya, 0.5),
                                  "pr_auc": round(float(average_precision_score(ya, pf)), 3) if 0 < ya.sum() < len(ya) else None}
    if True:   # і в --smoke: щоб перевірити score_claim_pairs.py / apply_matches.py (ваги проби потім видалити)
        mdir = MODELS_DIR / "m11_factcheck" / a.run
        mdir.mkdir(parents=True, exist_ok=True)
        model.half().save_pretrained(mdir)
        tok.save_pretrained(mdir)
        (mdir / "config_prizma.json").write_text(json.dumps({"threshold": (thr or {}).get("threshold"), "max_len": a.max_len,
                                                              "base": a.model, "run": a.run}, ensure_ascii=False, indent=1), encoding="utf-8")
        res["weights"] = str(mdir)
    res["minutes"] = round((time.time() - t0) / 60, 1)
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res.get(k) for k in ("model_at_threshold", "rule_or_model", "author_form", "minutes")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

"""Власний класифікатор політичного шару: релевантність, наративи, мішень-актор і тон (кодова книга v2).

Модель: XLM-R (за замовчуванням large) + багатозадачна голова поверх усередненого представлення тексту:
  * relevant — 2 класи (CE);
  * наративи N1…N10 — 10 незалежних виходів (BCE) + похідне «є наратив» (максимум імовірностей);
  * для кожного з 10 акторів — 4 класи: 0 «не мішень», 1 T-, 2 T0, 3 T+ (CE).
Незгоджені між мовними моделями поля мають мітку -1 і не входять у втрату (маска).

Навчання — на погоджених мітках claude ∩ qwen3 (`build_consensus_v2.py`), 5 фолдів, епоха обирається за
валідацією (середнє macro-F1 трьох задач). 100 постів сліпої перевірки автора в навчання НЕ входять — на них
окремо рахуються macro-F1 і α Кріппендорфа «модель ~ автор» (ансамбль 5 фолдів і лише фолд 0).
Ваги фолду 0 зберігаються в PRIZMA_HOME/models/m7_political/<run>/fold0 (для оцінювання всіх постів).

З --augment-translations (H4, як у ядрі): до навчальної частини кожного фолду додаються переклади NLLB тих самих
постів іншою мовою (uk↔ru) з тими самими мітками; валідація й пости автора — лише оригінали. Кеш перекладів —
PRIZMA_HOME/cache/political_v2_nllb.jsonl.

Запуск:  python research/07_political_layer/train_targets.py --run targets_xlmr_v1 --labels consensus_v2
         python research/07_political_layer/train_targets.py --run targets_xlmr_claude_aug_v1 --labels labels_claude_v2 --augment-translations
         (--smoke — швидка перевірка на крихітній моделі)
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
from sklearn.metrics import f1_score
from sklearn.model_selection import KFold
from torch import nn
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from prizma.annotate.core import krippendorff_alpha_nominal  # noqa: E402
from prizma.annotate.political import ACTORS, NARRATIVES  # noqa: E402
from prizma.config import CACHE_DIR, MODELS_DIR, PRIZMA_HOME, set_seed  # noqa: E402
from prizma.data.unlp import guess_lang  # noqa: E402

POSTS_DB = PRIZMA_HOME / "data" / "telegram" / "posts.sqlite"


class TargetModel(nn.Module):
    """Кодувальник + три голови. forward → (logits_rel [B,2], logits_narr [B,10], logits_act [B,10,4])."""

    def __init__(self, name: str, grad_ckpt: bool = True):
        super().__init__()
        self.enc = AutoModel.from_pretrained(name)
        if grad_ckpt:
            self.enc.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        h = self.enc.config.hidden_size
        self.drop = nn.Dropout(0.1)
        self.rel = nn.Linear(h, 2)
        self.narr = nn.Linear(h, len(NARRATIVES))
        self.act = nn.Linear(h, len(ACTORS) * 4)

    def forward(self, input_ids, attention_mask):
        out = self.enc(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        m = attention_mask.unsqueeze(-1).to(out.dtype)
        z = self.drop((out * m).sum(1) / m.sum(1).clamp(min=1))  # усереднення по токенах
        return self.rel(z), self.narr(z), self.act(z).view(-1, len(ACTORS), 4)


def load_texts(keys: pd.DataFrame) -> list[str]:
    con = sqlite3.connect(POSTS_DB)
    d = {(c, int(m)): t for c, m, t in con.execute("SELECT channel, msg_id, text FROM posts")}
    con.close()
    return [d[(c, int(m))] or "" for c, m in zip(keys.channel, keys.msg_id)]


def translations(lab: pd.DataFrame, texts: list[str], idx: np.ndarray, device) -> dict[int, str]:
    """Переклад постів idx на іншу мову (uk→ru, ru→uk) з кешем; ключ кешу — channel:msg_id."""
    from prizma.text.infer import translate
    path = CACHE_DIR / "political_v2_nllb.jsonl"
    cache = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line); cache[r["key"]] = r["text"]
    key = lambda i: f"{lab.channel.iloc[i]}:{int(lab.msg_id.iloc[i])}"
    todo = [i for i in idx if key(i) not in cache]
    for src, tgt in [("uk", "ru"), ("ru", "uk")]:
        part = [i for i in todo if guess_lang(texts[i]) == src]
        if part:
            tr = translate([texts[i] for i in part], src, tgt, device)
            with path.open("a", encoding="utf-8") as f:
                for i, t in zip(part, tr):
                    cache[key(i)] = t
                    f.write(json.dumps({"key": key(i), "src": src, "text": t}, ensure_ascii=False) + "\n")
    return {int(i): cache[key(i)] for i in idx}


def batches(enc, idx, bs, pad_id):
    for s in range(0, len(idx), bs):
        b = idx[s:s + bs]
        L = max(len(enc["input_ids"][i]) for i in b)
        ids = torch.full((len(b), L), pad_id, dtype=torch.long)
        att = torch.zeros((len(b), L), dtype=torch.long)
        for j, i in enumerate(b):
            x = enc["input_ids"][i]
            ids[j, :len(x)] = torch.tensor(x); att[j, :len(x)] = 1
        yield b, ids, att


@torch.no_grad()
def predict(model, enc, idx, bs, pad_id, device, bf16):
    model.eval()
    P_rel, P_narr, P_act = [], [], []
    for _, ids, att in batches(enc, idx, bs, pad_id):
        with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=bf16):
            r, n, a = model(ids.to(device), att.to(device))
        P_rel.append(torch.softmax(r.float(), -1)[:, 1].cpu()); P_narr.append(torch.sigmoid(n.float()).cpu())
        P_act.append(torch.softmax(a.float(), -1).cpu())
    return torch.cat(P_rel).numpy(), torch.cat(P_narr).numpy(), torch.cat(P_act).numpy()


def decode(p_rel, p_narr, p_act, thr_narr=0.5):
    """Імовірності → дискретні мітки в тому ж форматі, що й погоджені (мішені — лише для релевантних)."""
    rel = (p_rel >= 0.5).astype(int)
    narr = (p_narr >= thr_narr).astype(int) * rel[:, None]
    act = p_act.argmax(-1) * rel[:, None]
    return rel, narr, act


def scores(Y_rel, Y_narr, Y_act, rel, narr, act) -> dict:
    """macro-F1 трьох задач лише на відомих (не замаскованих) полях."""
    out = {}
    m = Y_rel >= 0
    out["relevant_f1"] = float(f1_score(Y_rel[m], rel[m], average="macro", zero_division=0)) if m.any() else float("nan")
    m = Y_narr >= 0
    yn = (np.where(m, Y_narr, 0).max(1) > 0).astype(int); pn = narr.max(1)
    known_any = m.all(1) | (np.where(m, Y_narr, 0).max(1) > 0)
    out["any_narrative_f1"] = float(f1_score(yn[known_any], pn[known_any], average="macro", zero_division=0))
    f1s = [f1_score(Y_narr[m[:, k], k], narr[m[:, k], k], zero_division=0) for k in range(len(NARRATIVES))
           if (Y_narr[m[:, k], k] == 1).sum() >= 3]
    out["narratives_macro_f1"] = float(np.mean(f1s)) if f1s else float("nan")
    m = Y_act >= 0
    out["actor_tone_macro_f1"] = float(f1_score(Y_act[m], act[m], average="macro", labels=[0, 1, 2, 3], zero_division=0))
    yt, pt = Y_act[m] > 0, act[m] > 0
    out["target_presence_f1"] = float(f1_score(yt, pt, zero_division=0))
    both = (Y_act > 0) & (act > 0)
    out["tone_given_target_acc"] = float((Y_act[both] == act[both]).mean()) if both.any() else float("nan")
    out["composite"] = float(np.nanmean([out["relevant_f1"], out["any_narrative_f1"], out["actor_tone_macro_f1"]]))
    return out


def alpha(x, y) -> dict:
    x, y = np.asarray(x), np.asarray(y)
    data = np.vstack([x, y]).astype(float)
    a = krippendorff_alpha_nominal(data) if len(set(data.ravel())) > 1 else float("nan")
    return {"n": int(len(x)), "alpha": round(float(a), 3), "agree": round(float((x == y).mean()), 3)}


def author_agreement(Y_rel, Y_act, Y_narr, rel, act, narr) -> dict:
    """Ті самі міри, що в agreement_v2.py: мішені/тон — на постах, релевантних для обох."""
    both = (Y_rel == 1) & (rel == 1)
    ca, cb = Y_act[both].ravel(), act[both].ravel()
    m = (ca > 0) & (cb > 0)
    return {"relevant": alpha(Y_rel, rel),
            "any_narrative": alpha((Y_narr[both].max(1) > 0).astype(int), narr[both].max(1)),
            "target_tone_all_actors": alpha(ca, cb), "target_presence": alpha((ca > 0).astype(int), (cb > 0).astype(int)),
            "tone_given_both_target": alpha(ca[m], cb[m]) if m.any() else None}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--labels", default="consensus_v2")
    ap.add_argument("--model", default="xlm-roberta-large")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--max-len", type=int, default=384)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--augment-translations", action="store_true")
    ap.add_argument("--save-all-folds", action="store_true", help="зберегти ваги всіх фолдів (ансамбль для оцінювання)")
    a = ap.parse_args()
    out = REPO / "reports" / "m7_political" / a.run
    mdir = MODELS_DIR / "m7_political" / a.run
    if out.exists() and not a.smoke:
        sys.exit(f"Запуск {a.run} уже існує — дайте нову назву.")
    out.mkdir(parents=True, exist_ok=True)
    set_seed(2026)
    if a.smoke:
        a.model, a.epochs, a.max_len, a.folds = "hf-tiny-model-private/tiny-random-XLMRobertaXLForSequenceClassification", 1, 64, 2

    lab = pd.read_csv(REPO / "reports" / "m7_political" / a.labels / "labels.csv")
    texts = load_texts(lab)
    Y_rel = lab["relevant"].to_numpy(); Y_narr = lab[NARRATIVES].to_numpy(); Y_act = lab[ACTORS].to_numpy()
    pool = np.where(lab.source.to_numpy() == "agree")[0]
    auth = np.where(lab.source.to_numpy() == "author")[0]
    if a.smoke:
        pool, auth = pool[:40], auth[:10]

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    bf16 = device.type == "cuda" and torch.cuda.is_bf16_supported() and not a.smoke
    tok = AutoTokenizer.from_pretrained(a.model)
    if a.augment_translations:  # копії постів пулу іншою мовою: індекси n … n+len(pool)−1, ті самі мітки
        tr_txt = translations(lab, texts, pool, device)
        n0 = len(texts)
        aug_of = {int(i): n0 + j for j, i in enumerate(pool)}
        texts = texts + [tr_txt[int(i)] for i in pool]
        Y_rel = np.concatenate([Y_rel, Y_rel[pool]]); Y_narr = np.concatenate([Y_narr, Y_narr[pool]])
        Y_act = np.concatenate([Y_act, Y_act[pool]])
    enc = tok(texts, truncation=True, max_length=a.max_len)

    # Ваги класів «актор»: «не мішень» переважає → корінь із оберненої частоти, нормовано
    ya = Y_act[pool]; cnt = np.array([(ya == k).sum() for k in range(4)], float).clip(min=1)
    w_act = torch.tensor(np.sqrt(cnt.sum() / cnt) / np.sqrt(cnt.sum() / cnt).min(), dtype=torch.float32, device=device)
    yn = Y_narr[pool]; pos = np.array([(yn[:, k] == 1).sum() for k in range(yn.shape[1])], float).clip(min=1)
    neg = np.array([(yn[:, k] == 0).sum() for k in range(yn.shape[1])], float)
    w_narr = torch.tensor(np.minimum(neg / pos, 10.0), dtype=torch.float32, device=device)
    ce_rel = nn.CrossEntropyLoss(ignore_index=-1)
    ce_act = nn.CrossEntropyLoss(weight=w_act, ignore_index=-1)
    bce = nn.BCEWithLogitsLoss(pos_weight=w_narr, reduction="none")

    kf = KFold(a.folds, shuffle=True, random_state=2026)
    oof = {"rel": np.zeros(len(texts)), "narr": np.zeros((len(texts), len(NARRATIVES))), "act": np.zeros((len(texts), len(ACTORS), 4))}
    auth_preds, fold_info = [], []
    t_start = time.time()
    for k, (tr_i, va_i) in enumerate(kf.split(pool)):
        tr, va = pool[tr_i], pool[va_i]
        if a.augment_translations:
            tr = np.concatenate([tr, [aug_of[int(i)] for i in tr]])
        model = TargetModel(a.model, grad_ckpt=not a.smoke).to(device)
        head = [p for n, p in model.named_parameters() if not n.startswith("enc.")]
        opt = torch.optim.AdamW([{"params": model.enc.parameters(), "lr": a.lr},
                                 {"params": head, "lr": a.lr * 20}], weight_decay=0.01)
        steps = math.ceil(len(tr) / a.batch_size) * a.epochs
        sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
        best = {"score": -1}
        rng = np.random.default_rng(2026 + k)
        for ep in range(a.epochs):
            model.train(); t0 = time.time(); losses = []
            for b, ids, att in batches(enc, rng.permutation(tr), a.batch_size, tok.pad_token_id):
                with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=bf16):
                    r, n, ac = model(ids.to(device), att.to(device))
                yr = torch.tensor(Y_rel[b], device=device); yn_ = torch.tensor(Y_narr[b], device=device, dtype=torch.float32)
                ya_ = torch.tensor(Y_act[b], device=device)
                mn = (yn_ >= 0).float()
                l_n = (bce(n.float(), yn_.clamp(min=0)) * mn).sum() / mn.sum().clamp(min=1)
                l_a = ce_act(ac.float().reshape(-1, 4), ya_.reshape(-1)) if (ya_ >= 0).any() else torch.zeros((), device=device)
                l_r = ce_rel(r.float(), yr) if (yr >= 0).any() else torch.zeros((), device=device)
                loss = l_r + l_n + l_a
                loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step(); sched.step(); opt.zero_grad(); losses.append(loss.item())
            pr, pn, pa = predict(model, enc, va, a.batch_size * 2, tok.pad_token_id, device, bf16)
            s = scores(Y_rel[va], Y_narr[va], Y_act[va], *decode(pr, pn, pa))
            print(f"фолд {k} епоха {ep + 1}: втрата {np.mean(losses):.3f} · вал. composite {s['composite']:.3f} "
                  f"(rel {s['relevant_f1']:.3f}, наратив {s['any_narrative_f1']:.3f}, актор+тон {s['actor_tone_macro_f1']:.3f})"
                  f" · {time.time() - t0:.0f} с", flush=True)
            if s["composite"] > best["score"]:
                best = {"score": s["composite"], "epoch": ep + 1, "scores": s, "pred": (pr, pn, pa),
                        "state": {n_: p.detach().to("cpu", copy=True) for n_, p in model.state_dict().items()}}
        model.load_state_dict(best["state"])
        oof["rel"][va], oof["narr"][va], oof["act"][va] = best["pred"]
        auth_preds.append(predict(model, enc, auth, a.batch_size * 2, tok.pad_token_id, device, bf16))
        fold_info.append({"fold": k, "best_epoch": best["epoch"], **{kk: round(v, 4) for kk, v in best["scores"].items()}})
        if (k == 0 or a.save_all_folds) and not a.smoke:
            mdir.mkdir(parents=True, exist_ok=True)
            torch.save(best["state"], mdir / f"fold{k}.pt")
            (mdir / "config.json").write_text(json.dumps({"model_name": a.model, "max_len": a.max_len,
                                                         "actors": ACTORS, "narratives": NARRATIVES}, indent=2), encoding="utf-8")
        del model, opt, best; torch.cuda.empty_cache()

    res = {"run": a.run, "labels": a.labels, "model": a.model, "augment_translations": a.augment_translations, "epochs_max": a.epochs, "lr": a.lr, "max_len": a.max_len,
           "n_pool": int(len(pool)), "n_author": int(len(auth)), "minutes": round((time.time() - t_start) / 60, 1),
           "folds": fold_info}
    res["oof"] = {kk: round(v, 4) for kk, v in scores(Y_rel[pool], Y_narr[pool], Y_act[pool],
                                                     *decode(oof["rel"][pool], oof["narr"][pool], oof["act"][pool])).items()}
    ens = [np.mean([p[j] for p in auth_preds], axis=0) for j in range(3)]
    for name, pr in [("author_ensemble", ens), ("author_fold0", auth_preds[0])]:
        d = decode(*pr)
        res[name] = {"scores": {kk: round(v, 4) for kk, v in scores(Y_rel[auth], Y_narr[auth], Y_act[auth], *d).items()},
                     "alpha_vs_author": author_agreement(Y_rel[auth], Y_act[auth], Y_narr[auth], d[0], d[2], d[1])}
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({kk: res[kk] for kk in ["oof", "author_ensemble", "author_fold0"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

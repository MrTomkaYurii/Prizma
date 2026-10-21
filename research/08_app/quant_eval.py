"""Розгортання на VPS без GPU: скільки якості втрачають моделі після стиснення до int8 на процесорі?

Для кожної моделі робочого конвеєра порівнюємо дві версії на тих самих текстах:
  • еталон — як зараз у застосунку: відеокарта, bf16;
  • int8 — процесор, динамічне квантування лінійних шарів (torch.ao.quantization.quantize_dynamic, qint8) —
    так модель працюватиме на VPS. Платт, пороги й поріг підсвітки — ті самі, що в застосунку (не перепідбираються).
Що міряємо:
  • техніки (Gemma 2-2B + LoRA, фолд 0): macro-F1 на UNLP Private, частка хибних тривог на нейтральних постах uk/ru
    і розрив ru − uk (мовний ярлик, H4), збіг виявлених технік з еталоном;
  • підсвітка (XLM-R, фолд 0): char-F1 на UNLP Private;
  • політичний шар (XLM-R × 5 фолдів): збіг «політичний / ні», мішені з тоном, наративів з еталоном на N постах Telegram;
  • e5 (теми й події): косинус ембедінгів int8 ~ еталон, збіг найближчого сусіда.
Для кожної — швидкість на процесорі (с/текст, потоків: усі ядра) і пам'ять процесу.
Правило (зафіксовано до підрахунку): модель придатна для CPU-int8, якщо основна метрика падає не більше ніж на 0,01
(для e5 — середній косинус ≥ 0,99) і розрив FPR ru − uk зростає не більше ніж на 3 п. п.

    python research/08_app/quant_eval.py --run quant_eval_v1 --tech-run auto
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import psutil
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "research" / "02_spans"))
from prizma.config import DATA_DIR, MODELS_DIR, REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import infer  # noqa: E402
from prizma.text import metrics as M  # noqa: E402
from prizma.text import spans as S  # noqa: E402

GPU, CPU = torch.device("cuda"), torch.device("cpu")
OUT = REPORTS_DIR / "m8_app" / "quant"


def q8(model):
    return torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)


def rss_gb():
    return round(psutil.Process().memory_info().rss / 2**30, 2)


def timed(fn, n):
    t = time.time(); r = fn(); dt = time.time() - t
    return r, round(dt / max(1, n), 3)


def tech_run(arg: str) -> str:
    if arg != "auto":
        return arg
    f = REPORTS_DIR / "m10_online_media" / "art_model_eval_v1" / "metrics.json"
    if f.exists() and json.loads(f.read_text(encoding="utf-8"))["decision"]["adopt_new"]:
        return "gemma2_2b_lora_art_v1"
    return "gemma2_2b_lora_aug_v1"


def eval_techniques(run, d, priv, limit, log):
    texts = [d.test["content"][i] for i in priv]
    y, lang = d.y_test[priv], d.test["lang"].to_numpy()[priv]
    z = np.load(REPORTS_DIR / "m1_text" / run / "logits.npz")
    calib, th = infer.calibration_from_oof(z["oof"], d.y_train)

    def summary(P):
        pred = (P >= np.asarray(th)).astype(int)
        neutral, flag = y.sum(1) == 0, pred.any(1)
        fpr = {l: round(float(flag[neutral & (lang == l)].mean()), 4) for l in ("uk", "ru")}
        return pred, {"macro_f1": round(float(M.macro_f1(y, pred)), 4), "fpr_neutral": fpr,
                      "fpr_gap_ru_minus_uk": round(fpr["ru"] - fpr["uk"], 4)}

    log("техніки: еталон (GPU, bf16)")
    tok, model = infer.load_gemma(GPU, run=run)
    P_ref = infer.score(texts, tok, model, calib, GPU, batch=8)
    del model; torch.cuda.empty_cache()
    log("техніки: int8 на процесорі")
    from peft import PeftModel
    from transformers import AutoModelForSequenceClassification
    base = AutoModelForSequenceClassification.from_pretrained(infer.GEMMA_BASE, num_labels=10,
                                                              problem_type="multi_label_classification",
                                                              dtype=torch.float32, attn_implementation="eager")
    base.config.pad_token_id = tok.pad_token_id
    m = PeftModel.from_pretrained(base, MODELS_DIR / "m1_text" / run / "model_fold0").merge_and_unload().eval()
    mq = q8(m); del m, base
    P_q, sec = timed(lambda: infer.score(texts, tok, mq, calib, CPU, batch=8), len(texts))
    pr, sr = summary(P_ref); pq, sq = summary(P_q)
    res = {"run": run, "n": len(texts), "reference": sr, "int8_cpu": sq, "sec_per_text_cpu": sec, "rss_gb": rss_gb(),
           "agreement_detected": round(float((pr == pq).all(1).mean()), 4),
           "drop_macro_f1": round(sr["macro_f1"] - sq["macro_f1"], 4),
           "gap_change_pp": round(100 * (sq["fpr_gap_ru_minus_uk"] - sr["fpr_gap_ru_minus_uk"]), 2)}
    res["ok"] = res["drop_macro_f1"] <= 0.01 and res["gap_change_pp"] <= 3
    del mq
    # запасний варіант без стиснення: bf16 на процесорі (≈ 5 ГБ ОЗП) — збіг з еталоном і швидкість на 300 текстах
    k = min(300, len(texts))
    tok_b, mb = infer.load_gemma(CPU, run=run)
    Pb, secb = timed(lambda: infer.score(texts[:k], tok_b, mb, calib, CPU, batch=8), k)
    pb = (Pb >= np.asarray(th)).astype(int)
    res["bf16_cpu_fallback"] = {"n": k, "agreement_detected": round(float((pr[:k] == pb).all(1).mean()), 4),
                                "sec_per_text_cpu": secb, "rss_gb": rss_gb()}
    del mb
    return res


def eval_spans(d, priv, log):
    from train_spans import gold_test
    from transformers import AutoModelForTokenClassification, AutoTokenizer
    run = "spans_xlmr_aug_v1"
    th = json.loads((REPORTS_DIR / "m1_spans" / run / "metrics.json").read_text(encoding="utf-8"))["threshold"]
    path = MODELS_DIR / "m1_spans" / run / "model_fold0"
    tok, cfg = AutoTokenizer.from_pretrained(path), S.SpanConfig()
    texts, gold = [d.test["content"][i] for i in priv], [gold_test(d)[i] for i in priv]
    log("підсвітка: еталон і int8")
    m = AutoModelForTokenClassification.from_pretrained(path).eval()
    ref = S.char_f1(texts, gold, S.probs_to_spans(texts, S.predict_char_probs(m.to(GPU), tok, texts, cfg, GPU, True), th))
    mq = q8(m.to(CPU).float())
    probs, sec = timed(lambda: S.predict_char_probs(mq, tok, texts, cfg, CPU, False), len(texts))
    qq = S.char_f1(texts, gold, S.probs_to_spans(texts, probs, th))
    res = {"n": len(texts), "reference": ref, "int8_cpu": qq, "sec_per_text_cpu": sec, "rss_gb": rss_gb(),
           "drop_char_f1": {k: round(float(ref[k] - qq[k]), 4) for k in ("char_f1_micro", "char_f1_post")}}
    res["ok"] = max(res["drop_char_f1"].values()) <= 0.01
    return res


def corpus(n):
    con = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    rows = con.execute("SELECT text FROM posts WHERE length(text) > 80 ORDER BY random() LIMIT ?", (n,)).fetchall()
    return [r[0] for r in rows]


def eval_political(texts, log):
    from prizma.service._targets import TargetModel, predict
    from transformers import AutoTokenizer
    mdir = MODELS_DIR / "m7_political" / "targets_xlmr_claude_aug_v2"
    cfg = json.loads((mdir / "config.json").read_text(encoding="utf-8"))
    tok = AutoTokenizer.from_pretrained(cfg["model_name"])
    enc = tok(texts, truncation=True, max_length=cfg["max_len"])
    states = [torch.load(w, map_location="cpu") for w in sorted(mdir.glob("fold*.pt"))]
    model = TargetModel(cfg["model_name"], grad_ckpt=False).eval()
    idx = list(range(len(texts)))

    def run(device, quant):
        outs = []
        for st in states:
            model.load_state_dict(st)
            m = q8(copy.deepcopy(model).to(CPU).float()) if quant else model.to(device)
            outs.append(predict(m, enc, idx, 16, tok.pad_token_id, device, not quant))
        return [sum(o[j] for o in outs) / len(outs) for j in range(3)]

    log("політичний шар: еталон і int8")
    pr, pn, pa = run(GPU, False)
    (qr, qn, qa), sec = timed(lambda: run(CPU, True), len(texts))
    rel_r, rel_q = pr >= 0.7, qr >= 0.7
    both = rel_r & rel_q
    res = {"n": len(texts), "sec_per_text_cpu_5folds": sec, "rss_gb": rss_gb(),
           "agree_relevant": round(float((rel_r == rel_q).mean()), 4),
           "agree_target_tone_on_relevant": round(float((pa[both].argmax(-1) == qa[both].argmax(-1)).mean()), 4),
           "agree_narratives": round(float(((pn >= 0.6) == (qn >= 0.6)).mean()), 4),
           "mean_abs_diff_p_relevant": round(float(np.abs(pr - qr).mean()), 4)}
    res["ok"] = res["agree_relevant"] >= 0.98 and res["agree_target_tone_on_relevant"] >= 0.97
    return res


def eval_e5(texts, log):
    from prizma.events import EventParams
    from transformers import AutoModel, AutoTokenizer
    p = EventParams()
    tok = AutoTokenizer.from_pretrained(p.model_name)

    def emb(model, device, bf16):
        out = []
        for i in range(0, len(texts), 32):
            enc = tok(["passage: " + t[: p.max_chars] for t in texts[i:i + 32]], truncation=True, max_length=512,
                      padding=True, return_tensors="pt").to(device)
            with torch.no_grad(), torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=bf16):
                h = model(**enc).last_hidden_state.float()
            mk = enc["attention_mask"].unsqueeze(-1).float()
            out.append(torch.nn.functional.normalize((h * mk).sum(1) / mk.sum(1), dim=-1).cpu().numpy())
        return np.concatenate(out)

    log("e5: еталон і int8")
    m = AutoModel.from_pretrained(p.model_name).eval()
    E_ref = emb(m.to(GPU), GPU, True)
    m = m.to(CPU).float()
    E_32, sec32 = timed(lambda: emb(m, CPU, False), len(texts))   # fp32 на процесорі — без стиснення
    mq = q8(m)
    E_q, sec = timed(lambda: emb(mq, CPU, False), len(texts))
    cos = (E_ref * E_q).sum(1)
    cos32 = (E_ref * E_32).sum(1)
    nn_r = np.argsort(-(E_ref @ E_ref.T), 1)[:, 1]; nn_q = np.argsort(-(E_q @ E_q.T), 1)[:, 1]
    res = {"n": len(texts), "sec_per_text_cpu": sec, "rss_gb": rss_gb(),
           "cos_mean": round(float(cos.mean()), 4), "cos_min": round(float(cos.min()), 4),
           "fp32_cpu": {"cos_mean": round(float(cos32.mean()), 4), "sec_per_text_cpu": sec32},
           "agree_nearest_neighbour": round(float((nn_r == nn_q).mean()), 4),
           "share_pairs_above_0_92_ref_vs_q": [round(float(((E_ref @ E_ref.T) > 0.92).mean()), 5),
                                               round(float(((E_q @ E_q.T) > 0.92).mean()), 5)]}
    res["ok"] = res["cos_mean"] >= 0.99
    return res


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--tech-run", default="auto", help="запуск моделі технік або «auto» (рішення art_model_eval_v1)")
    ap.add_argument("--limit", type=int, default=0, help="обмежити кількість текстів UNLP Private (0 — усі)")
    ap.add_argument("--corpus", type=int, default=1000, help="постів Telegram для політичного шару й e5")
    ap.add_argument("--only", default="techniques,spans,political,e5")
    ap.add_argument("--ref-device", default="cuda", help="де рахувати еталон; «cpu» — лише для швидкої перевірки коду")
    a = ap.parse_args()
    global GPU
    GPU = torch.device(a.ref_device)
    torch.set_num_threads(os.cpu_count())
    out = OUT / a.run
    out.mkdir(parents=True, exist_ok=True)
    log = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)  # noqa: E731
    d = unlp.load()
    priv = np.where((d.test["usage"] == "Private").to_numpy())[0]
    if a.limit:
        priv = np.random.default_rng(2026).choice(priv, a.limit, replace=False)
    texts = corpus(a.corpus)
    res = {"run": a.run, "cpu_threads": os.cpu_count(), "cpu": os.environ.get("PROCESSOR_IDENTIFIER", ""),
           "rule": "основна метрика −0,01 максимум; e5 cos ≥ 0,99; розрив FPR ru−uk +3 п. п. максимум"}
    jobs = {"techniques": lambda: eval_techniques(tech_run(a.tech_run), d, priv, a.limit, log),
            "spans": lambda: eval_spans(d, priv, log), "political": lambda: eval_political(texts, log),
            "e5": lambda: eval_e5(texts, log)}
    for k in a.only.split(","):
        res[k] = jobs[k]()
        (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"{k}: {json.dumps(res[k], ensure_ascii=False)}")
        torch.cuda.empty_cache()
    res["all_ok"] = all(res[k]["ok"] for k in a.only.split(","))
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

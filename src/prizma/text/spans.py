"""Модель фрагментів: XLM-RoBERTa позначає кожен токен як «маніпулятивний фрагмент / ні» (UNLP 2025, trigger_words).

Роль у конвеєрі: ансамбль класифікаторів відповідає, ЧИ є маніпуляція і ЯКІ техніки; ця модель — ДЕ в тексті
маніпулятивні фрагменти (для підсвітки). Фрагменти в UNLP розмічено без назв технік, тому модель бінарна;
колір фрагмента (техніку) визначає ансамбль на етапі поєднання.

Протокол такий самий, як для класифікатора технік (xlmr.py): ті самі 5 фолдів, OOF-прогнози для підбору порогу,
прогноз тесту — середнє моделей фолдів. Метрика — F1 на рівні символів (мікро за всіма постами) і середній F1 поста.
Довгі пости обробляються вікнами з перекриттям; імовірність символу — максимум з усіх вікон, що його покривають.
"""
from __future__ import annotations

import json
import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForTokenClassification, AutoTokenizer, get_linear_schedule_with_warmup

from prizma.text.xlmr import _Progress

Span = tuple[int, int]


@dataclass
class SpanConfig:
    model_name: str = "xlm-roberta-large"
    max_len: int = 512
    stride: int = 128          # перекриття сусідніх вікон для довгих постів
    batch_size: int = 8
    grad_accum: int = 2
    lr: float = 2e-5
    weight_decay: float = 0.01
    epochs: int = 3
    warmup_ratio: float = 0.1
    grad_checkpointing: bool = True
    bf16: bool = True
    seed: int = 2026
    max_steps: int | None = None   # лише для smoke-тесту


# ----------------------------------------------------------------------------- символи ↔ фрагменти

def char_mask(text: str, spans) -> np.ndarray:
    m = np.zeros(len(text), dtype=bool)
    for s, e in spans:
        m[max(0, int(s)):min(len(text), int(e))] = True
    return m


def mask_to_spans(text: str, mask: np.ndarray, max_gap: int = 2) -> list[Span]:
    """Позначені символи → фрагменти: склеюємо розриви з пробілів/розділових знаків (≤ max_gap), обрізаємо пробіли."""
    m = mask.copy()
    i, n = 0, len(text)
    while i < n:  # заповнюємо короткі розриви між позначеними ділянками
        if not m[i] and i > 0 and m[i - 1]:
            j = i
            while j < n and not m[j] and j - i < max_gap + 1:
                j += 1
            if j < n and m[j] and j - i <= max_gap and all(not c.isalnum() for c in text[i:j]):
                m[i:j] = True
            i = j
        else:
            i += 1
    spans, i = [], 0
    while i < n:
        if m[i]:
            j = i
            while j < n and m[j]:
                j += 1
            s, e = i, j
            while s < e and text[s].isspace():
                s += 1
            while e > s and text[e - 1].isspace():
                e -= 1
            if e > s:
                spans.append((s, e))
            i = j
        else:
            i += 1
    return spans


def char_f1(texts, gold_spans, pred_spans) -> dict:
    """F1 на рівні символів: мікро (за всіма символами корпусу) і середнє за постами (порожній-порожній = 1)."""
    tp = fp = fn = 0
    per_post = []
    for t, g, p in zip(texts, gold_spans, pred_spans):
        gm, pm = char_mask(t, g), char_mask(t, p)
        a, b, c = int((gm & pm).sum()), int((~gm & pm).sum()), int((gm & ~pm).sum())
        tp, fp, fn = tp + a, fp + b, fn + c
        per_post.append(1.0 if a + b + c == 0 else 2 * a / (2 * a + b + c))
    micro = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 1.0
    return {"char_f1_micro": micro, "char_f1_post": float(np.mean(per_post)),
            "precision": tp / (tp + fp) if tp + fp else 0.0, "recall": tp / (tp + fn) if tp + fn else 0.0}


# ----------------------------------------------------------------------------- токенізація вікнами

class _Windows(Dataset):
    def __init__(self, enc, labels=None):
        self.enc, self.labels = enc, labels

    def __len__(self):
        return len(self.enc["input_ids"])

    def __getitem__(self, i):
        item = {"input_ids": torch.tensor(self.enc["input_ids"][i]), "attention_mask": torch.tensor(self.enc["attention_mask"][i])}
        if self.labels is not None:
            item["labels"] = torch.tensor(self.labels[i])
        return item


def _collate(batch, pad_id):
    L = max(len(b["input_ids"]) for b in batch)
    out = {}
    for k in batch[0]:
        pad = pad_id if k == "input_ids" else (-100 if k == "labels" else 0)
        out[k] = torch.stack([torch.cat([b[k], torch.full((L - len(b[k]),), pad, dtype=b[k].dtype)]) for b in batch])
    return out


def encode(tok, texts, cfg: SpanConfig, gold=None):
    """Вікна токенів з офсетами; мітка токена = 1, якщо він перетинається з будь-яким фрагментом."""
    enc = tok(list(texts), truncation=True, max_length=cfg.max_len, stride=cfg.stride,
              return_overflowing_tokens=True, return_offsets_mapping=True)
    labels = None
    if gold is not None:
        masks = [char_mask(t, g) for t, g in zip(texts, gold)]
        labels = []
        for w, offs in enumerate(enc["offset_mapping"]):
            m = masks[enc["overflow_to_sample_mapping"][w]]
            labels.append([-100 if e <= s else int(m[s:e].any()) for s, e in offs])
    return enc, labels


@torch.no_grad()
def predict_char_probs(model, tok, texts, cfg: SpanConfig, device, use_bf16) -> list[np.ndarray]:
    """Імовірність «маніпулятивний» для кожного символу кожного поста (максимум з вікон)."""
    enc, _ = encode(tok, texts, cfg)
    ds = _Windows({"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"]})
    dl = DataLoader(ds, batch_size=cfg.batch_size * 2, shuffle=False, collate_fn=lambda b: _collate(b, tok.pad_token_id))
    probs = [np.zeros(len(t), dtype=np.float32) for t in texts]
    model.eval()
    w = 0
    for batch in dl:
        batch = {k: v.to(device) for k, v in batch.items()}
        with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=use_bf16):
            p = torch.softmax(model(**batch).logits.float(), -1)[..., 1].cpu().numpy()
        for row in p:
            sample, offs = enc["overflow_to_sample_mapping"][w], enc["offset_mapping"][w]
            for (s, e), v in zip(offs, row):
                if e > s:
                    probs[sample][s:e] = np.maximum(probs[sample][s:e], v)
            w += 1
    model.train()
    return probs


def probs_to_spans(texts, probs, th: float) -> list[list[Span]]:
    return [mask_to_spans(t, p >= th) for t, p in zip(texts, probs)]


def tune_threshold(texts, gold, probs, grid=np.arange(0.2, 0.81, 0.05)) -> tuple[float, float]:
    best = max(((float(th), char_f1(texts, gold, probs_to_spans(texts, probs, th))["char_f1_micro"]) for th in grid), key=lambda x: x[1])
    return best


# ----------------------------------------------------------------------------- навчання

def train_fold(cfg: SpanConfig, tok, tr_texts, tr_gold, va_texts, va_gold, device, log=print, prog: _Progress | None = None):
    enc, labels = encode(tok, tr_texts, cfg, tr_gold)
    ds = _Windows({"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"]}, labels)
    dl = DataLoader(ds, batch_size=cfg.batch_size, shuffle=True, collate_fn=lambda b: _collate(b, tok.pad_token_id))

    model = AutoModelForTokenClassification.from_pretrained(cfg.model_name, num_labels=2, ignore_mismatched_sizes=True).to(device)
    if cfg.grad_checkpointing and device.type == "cuda":
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    use_bf16 = cfg.bf16 and device.type == "cuda" and torch.cuda.is_bf16_supported()

    no_decay = ["bias", "LayerNorm.weight"]
    params = [{"params": [p for n, p in model.named_parameters() if not any(nd in n for nd in no_decay)], "weight_decay": cfg.weight_decay},
              {"params": [p for n, p in model.named_parameters() if any(nd in n for nd in no_decay)], "weight_decay": 0.0}]
    opt = torch.optim.AdamW(params, lr=cfg.lr)
    steps_per_epoch = math.ceil(len(dl) / cfg.grad_accum)
    total = cfg.max_steps or steps_per_epoch * cfg.epochs
    sched = get_linear_schedule_with_warmup(opt, int(cfg.warmup_ratio * total), total)
    prog = prog or _Progress(None)
    prog.update(force=True, steps_per_epoch=steps_per_epoch, fold_steps=total)

    best = {"score": -1.0, "state": None, "probs": None, "epoch": -1}
    hist = {"loss": [], "val_char_f1": []}
    step = 0
    for ep in range(cfg.epochs):
        model.train()
        t0 = time.time()
        prog.update(force=True, status="train", epoch=ep + 1, step_in_epoch=0)
        for i, batch in enumerate(dl):
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=use_bf16):
                loss = model(**batch).loss / cfg.grad_accum
            loss.backward()
            if (i + 1) % cfg.grad_accum == 0 or i + 1 == len(dl):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step(); sched.step(); opt.zero_grad(set_to_none=True)
                step += 1
                hist["loss"].append(float(loss.item() * cfg.grad_accum))
                prog.s["loss"].append(round(hist["loss"][-1], 4))
                prog.update(step_in_epoch=prog.s["step_in_epoch"] + 1, steps_done=prog.s["steps_done"] + 1)
                if cfg.max_steps and step >= cfg.max_steps:
                    break
        prog.update(force=True, status="eval")
        probs = predict_char_probs(model, tok, va_texts, cfg, device, use_bf16)
        score = char_f1(va_texts, va_gold, probs_to_spans(va_texts, probs, 0.5))["char_f1_micro"]
        hist["val_char_f1"].append(score)
        log(f"  епоха {ep + 1}: val char-F1 (поріг 0,5) = {score:.4f}; час {time.time() - t0:.0f} с")
        prog.s["val"].setdefault(str(prog.s.get("fold", 0)), []).append(round(score, 4))
        prog.update(force=True)
        if score > best["score"]:
            best = {"score": score, "epoch": ep + 1, "probs": probs,
                    "state": {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}}
        if cfg.max_steps and step >= cfg.max_steps:
            break
    model.load_state_dict(best["state"])
    return model, best, hist


def run_cv(cfg: SpanConfig, texts, gold, test_texts, folds: np.ndarray, out_dir: Path,
           folds_to_run=None, save_model_fold: int | None = 0, log=print, aug: list | None = None) -> dict:
    """5 фолдів: OOF-імовірності символів (для порогу), прогноз тесту — середнє фолдів. Зберігає результати після кожного фолду.

    aug — для кожного навчального поста None або (переклад, фрагменти перекладу): додається лише до навчальної частини
    фолду (валідація й тест — тільки оригінали), як для детектора технік (H4)."""
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    log(f"Пристрій: {device}" + (f" ({torch.cuda.get_device_name(0)})" if device.type == "cuda" else ""))
    tok = AutoTokenizer.from_pretrained(cfg.model_name)
    texts, test_texts = list(texts), list(test_texts)
    k_all = sorted(set(folds.tolist()))
    folds_to_run = folds_to_run or k_all
    use_bf16 = cfg.bf16 and device.type == "cuda" and torch.cuda.is_bf16_supported()

    store = out_dir / "char_probs.npz"
    oof = [None] * len(texts)
    test_by_fold: dict[int, list[np.ndarray]] = {}
    if store.exists():  # дозапуск: зберігаємо раніше навчені фолди
        with np.load(store, allow_pickle=True) as z:
            for k, i in zip(z["oof_fold"], range(len(z["oof_fold"]))):
                if int(k) >= 0 and int(k) not in folds_to_run:
                    oof[i] = z["oof"][i]
            for k, arr in zip(z["test_folds"], z["test_by_fold"]):
                if int(k) not in folds_to_run:
                    test_by_fold[int(k)] = list(arr)

    prog = _Progress(out_dir / "progress.json", run=out_dir.name, model=cfg.model_name, device=str(device), metric="char-F1",
                     folds_to_run=[int(k) + 1 for k in folds_to_run], n_folds=len(k_all), epochs=cfg.epochs)
    histories = {}
    for j, k in enumerate(folds_to_run):
        log(f"Фолд {k + 1}/{len(k_all)}")
        prog.update(force=True, status="load", fold=int(k) + 1, fold_idx=j, epoch=0, step_in_epoch=0, loss=[])
        tr, va = np.where(folds != k)[0], np.where(folds == k)[0]
        tr_texts, tr_gold = [texts[i] for i in tr], [gold[i] for i in tr]
        if aug is not None:
            extra = [i for i in tr if aug[i] is not None]
            tr_texts += [aug[i][0] for i in extra]; tr_gold += [aug[i][1] for i in extra]
            log(f"  + перекладів у навчанні: {len(extra)}")
        model, best, hist = train_fold(cfg, tok, tr_texts, tr_gold,
                                       [texts[i] for i in va], [gold[i] for i in va], device, log, prog)
        for i, p in zip(va, best["probs"]):
            oof[i] = p
        prog.update(force=True, status="test")
        test_by_fold[int(k)] = predict_char_probs(model, tok, test_texts, cfg, device, use_bf16)
        histories[f"fold{k}"] = {**hist, "best_epoch": best["epoch"], "best_val_char_f1": best["score"]}
        if save_model_fold is not None and k == save_model_fold:
            model.save_pretrained(out_dir / f"model_fold{k}"); tok.save_pretrained(out_dir / f"model_fold{k}")
        oof_fold = np.array([int(folds[i]) if oof[i] is not None else -1 for i in range(len(texts))])
        ks = sorted(test_by_fold)
        np.savez_compressed(store, oof=np.array([o if o is not None else np.zeros(0, np.float32) for o in oof], dtype=object),
                            oof_fold=oof_fold, test_folds=np.array(ks),
                            test_by_fold=np.array([np.array(test_by_fold[k], dtype=object) for k in ks], dtype=object))
        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()

    ks = sorted(test_by_fold)
    test_probs = [np.mean([test_by_fold[k][i] for k in ks], axis=0) for i in range(len(test_texts))]
    meta = {"config": asdict(cfg), "folds_run": list(map(int, folds_to_run)), "histories": histories, "device": str(device)}
    (out_dir / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    prog.update(force=True, status="done")
    return {"oof": oof, "test": test_probs, "meta": meta}

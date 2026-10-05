"""Основна модель: донавчання XLM-RoBERTa для багатоміткової класифікації 10 технік маніпуляції.

XLM-RoBERTa — багатомовний трансформер, попередньо навчений на текстах 100 мов (зокрема української
й російської). Ми додаємо до нього «голову» з 10 виходами (по одному на техніку) і донавчаємо всю модель
на наборі UNLP 2025.

Ключові рішення (обґрунтування — розділ 1, підрозділ 1.4, і розділ 2):
  * зважена бінарна крос-ентропія: рідкісні техніки отримують більшу вагу (з обмеженням зверху);
  * k-кратна крос-валідація з тими самими фолдами, що й у базової моделі, — для чесного порівняння
    й отримання OOF-прогнозів для підбору порогів і калібрування;
  * bf16 і gradient checkpointing — щоб XLM-R-large поміщалася в 12 ГБ відеопам'яті RTX 5070;
  * прогноз для тесту — середнє логітів моделей усіх фолдів (ансамбль).
"""
from __future__ import annotations

import json
import math
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from prizma.text import postprocess as pp
from prizma.text.metrics import macro_f1


@dataclass
class XLMRConfig:
    model_name: str = "xlm-roberta-large"
    max_len: int = 512
    batch_size: int = 8           # фізичний розмір батчу
    grad_accum: int = 2           # ефективний батч = batch_size × grad_accum = 16
    lr: float = 1e-5
    weight_decay: float = 0.01
    epochs: int = 4
    warmup_ratio: float = 0.1
    pos_weight_cap: float = 10.0  # максимальна вага позитивного прикладу для рідкісних класів
    grad_checkpointing: bool = True
    bf16: bool = True
    num_workers: int = 0
    seed: int = 2026
    max_steps: int | None = None  # лише для швидкої перевірки працездатності (smoke test)


class _TextDS(Dataset):
    def __init__(self, enc, y=None):
        self.enc, self.y = enc, y

    def __len__(self):
        return len(self.enc["input_ids"])

    def __getitem__(self, i):
        item = {k: torch.tensor(v[i]) for k, v in self.enc.items()}
        if self.y is not None:
            item["labels"] = torch.tensor(self.y[i], dtype=torch.float32)
        return item


def _collate(batch, pad_id):
    L = max(len(b["input_ids"]) for b in batch)
    out = {}
    for k in batch[0]:
        if k == "labels":
            out[k] = torch.stack([b[k] for b in batch])
        else:
            pad = pad_id if k == "input_ids" else 0
            out[k] = torch.stack([torch.cat([b[k], torch.full((L - len(b[k]),), pad, dtype=b[k].dtype)]) for b in batch])
    return out


@torch.no_grad()
def _predict(model, loader, device, use_bf16):
    model.eval()
    outs = []
    for batch in loader:
        batch = {k: v.to(device) for k, v in batch.items() if k != "labels"}
        with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=use_bf16):
            outs.append(model(**batch).logits.float().cpu())
    return torch.cat(outs).numpy()


def train_fold(cfg: XLMRConfig, tok, tr_texts, tr_y, va_texts, va_y, device, log=print):
    """Навчає модель на одному фолді. Повертає (найкращий стан моделі, логіти на валідації, історію)."""
    enc_tr = tok(tr_texts, truncation=True, max_length=cfg.max_len)
    enc_va = tok(va_texts, truncation=True, max_length=cfg.max_len)
    collate = lambda b: _collate(b, tok.pad_token_id)
    dl_tr = DataLoader(_TextDS(enc_tr, tr_y), batch_size=cfg.batch_size, shuffle=True, collate_fn=collate,
                       num_workers=cfg.num_workers)
    dl_va = DataLoader(_TextDS(enc_va), batch_size=cfg.batch_size * 2, shuffle=False, collate_fn=collate)

    model = AutoModelForSequenceClassification.from_pretrained(
        cfg.model_name, num_labels=tr_y.shape[1], problem_type="multi_label_classification",
        ignore_mismatched_sizes=True).to(device)  # «голова» класифікатора створюється заново
    if cfg.grad_checkpointing and device.type == "cuda":
        model.gradient_checkpointing_enable()
    use_bf16 = cfg.bf16 and device.type == "cuda" and torch.cuda.is_bf16_supported()

    # Вага позитивних прикладів: n_neg / n_pos, обмежена зверху (рідкісні техніки важать більше)
    pos = tr_y.sum(0).clip(min=1)
    pos_weight = torch.tensor(np.minimum((len(tr_y) - pos) / pos, cfg.pos_weight_cap), dtype=torch.float32, device=device)
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    no_decay = ["bias", "LayerNorm.weight"]
    params = [{"params": [p for n, p in model.named_parameters() if not any(nd in n for nd in no_decay)],
               "weight_decay": cfg.weight_decay},
              {"params": [p for n, p in model.named_parameters() if any(nd in n for nd in no_decay)], "weight_decay": 0.0}]
    opt = torch.optim.AdamW(params, lr=cfg.lr)
    steps_per_epoch = math.ceil(len(dl_tr) / cfg.grad_accum)
    total = cfg.max_steps or steps_per_epoch * cfg.epochs
    sched = get_linear_schedule_with_warmup(opt, int(cfg.warmup_ratio * total), total)

    best = {"score": -1.0, "state": None, "logits": None, "epoch": -1}
    hist = {"step": [], "loss": [], "epoch": [], "val_macro_f1": []}
    step = 0
    for ep in range(cfg.epochs):
        model.train()
        t0 = time.time()
        for i, batch in enumerate(dl_tr):
            batch = {k: v.to(device) for k, v in batch.items()}
            labels = batch.pop("labels")
            with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=use_bf16):
                logits = model(**batch).logits
            loss = loss_fn(logits.float(), labels) / cfg.grad_accum
            loss.backward()
            if (i + 1) % cfg.grad_accum == 0 or i + 1 == len(dl_tr):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step(); sched.step(); opt.zero_grad(set_to_none=True)
                step += 1
                hist["step"].append(step); hist["loss"].append(float(loss.item() * cfg.grad_accum))
                if cfg.max_steps and step >= cfg.max_steps:
                    break
        va_logits = _predict(model, dl_va, device, use_bf16)
        probs = pp.sigmoid(va_logits)
        th = pp.tune_thresholds(va_y, probs)
        score = macro_f1(va_y, pp.predict(probs, th))
        hist["epoch"].append(ep + 1); hist["val_macro_f1"].append(score)
        log(f"  епоха {ep + 1}: val macro-F1 (з порогами) = {score:.4f}; час {time.time() - t0:.0f} с")
        if score > best["score"]:
            best = {"score": score, "epoch": ep + 1, "logits": va_logits,
                    "state": {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}}
        if cfg.max_steps and step >= cfg.max_steps:
            break
    model.load_state_dict(best["state"])
    return model, best, hist


def run_cv(cfg: XLMRConfig, train_texts, y, test_texts, folds: np.ndarray, out_dir: Path,
           folds_to_run=None, save_model_fold: int | None = 0, log=print) -> dict:
    """Крос-валідація: для кожного фолду навчання, OOF-логіти й логіти тесту; збереження результатів."""
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    log(f"Пристрій: {device}" + (f" ({torch.cuda.get_device_name(0)})" if device.type == "cuda" else ""))
    tok = AutoTokenizer.from_pretrained(cfg.model_name)
    train_texts, test_texts = list(train_texts), list(test_texts)
    k_all = sorted(set(folds.tolist()))
    folds_to_run = folds_to_run or k_all
    oof = np.full(y.shape, np.nan, dtype=np.float32)
    test_sum, n_done, histories = np.zeros((len(test_texts), y.shape[1]), dtype=np.float64), 0, {}
    enc_te = tok(test_texts, truncation=True, max_length=cfg.max_len)
    dl_te = DataLoader(_TextDS(enc_te), batch_size=cfg.batch_size * 2, shuffle=False,
                       collate_fn=lambda b: _collate(b, tok.pad_token_id))
    for k in folds_to_run:
        log(f"Фолд {k + 1}/{len(k_all)}")
        tr, va = np.where(folds != k)[0], np.where(folds == k)[0]
        model, best, hist = train_fold(cfg, tok, [train_texts[i] for i in tr], y[tr],
                                       [train_texts[i] for i in va], y[va], device, log)
        oof[va] = best["logits"]
        use_bf16 = cfg.bf16 and device.type == "cuda" and torch.cuda.is_bf16_supported()
        test_sum += _predict(model, dl_te, device, use_bf16); n_done += 1
        histories[f"fold{k}"] = {**hist, "best_epoch": best["epoch"], "best_val_macro_f1": best["score"]}
        if save_model_fold is not None and k == save_model_fold:
            model.save_pretrained(out_dir / f"model_fold{k}"); tok.save_pretrained(out_dir / f"model_fold{k}")
        np.savez_compressed(out_dir / "logits.npz", oof=oof, test=(test_sum / n_done).astype(np.float32),
                            folds=folds, folds_done=np.array(folds_to_run[: n_done]))
        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()
    meta = {"config": asdict(cfg), "folds_run": list(map(int, folds_to_run)), "histories": histories,
            "device": str(device)}
    (out_dir / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"oof": oof, "test": test_sum / max(n_done, 1), "meta": meta}

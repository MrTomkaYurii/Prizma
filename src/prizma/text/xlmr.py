"""Донавчання трансформерів для багатоміткової класифікації 10 технік: XLM-RoBERTa (повністю) і Gemma 2-2B (LoRA).

Основна модель постів з 15.10.2026 — Gemma 2-2B + LoRA, донавчена на оригінал + переклад (aug_texts, гіпотеза H4).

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
import os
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
    # LoRA: lora_r > 0 — велика модель заморожена, навчаються лише малі «насадки» (і голова класифікатора).
    # Так донавчаються мовні моделі на кшталт Gemma 2-2B, які повністю не помістилися б у 12 ГБ.
    lora_r: int = 0
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    weights_dtype: str | None = None    # "bfloat16" — завантажити ваги в bf16 (удвічі менше пам'яті)
    attn_implementation: str | None = None  # для Gemma 2 рекомендовано "eager"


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


class _Progress:
    """Стан навчання у progress.json — його читає монітор research/_automation/monitor_training.py.

    Запис не частіше ніж раз на 2 с і атомарно (через тимчасовий файл), щоб монітор не прочитав пів файлу.
    """

    def __init__(self, path: Path | None, **info):  # path=None — нічого не записувати
        self.path, self._t = (Path(path) if path else None), 0.0
        self.s = {"started": time.time(), "status": "start", "steps_done": 0, "loss": [], "val": {}, **info}

    def update(self, force=False, **kw):
        self.s.update(kw); self.s["updated"] = time.time()
        if self.path is None or (not force and self.s["updated"] - self._t < 2):
            return
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.s, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path); self._t = self.s["updated"]
        except OSError:  # файл саме читає монітор (Windows) — запишемо наступного разу
            pass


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


def train_fold(cfg: XLMRConfig, tok, tr_texts, tr_y, va_texts, va_y, device, log=print, prog: _Progress | None = None):
    """Навчає модель на одному фолді. Повертає (найкращий стан моделі, логіти на валідації, історію)."""
    enc_tr = tok(tr_texts, truncation=True, max_length=cfg.max_len)
    enc_va = tok(va_texts, truncation=True, max_length=cfg.max_len)
    collate = lambda b: _collate(b, tok.pad_token_id)
    dl_tr = DataLoader(_TextDS(enc_tr, tr_y), batch_size=cfg.batch_size, shuffle=True, collate_fn=collate,
                       num_workers=cfg.num_workers)
    dl_va = DataLoader(_TextDS(enc_va), batch_size=cfg.batch_size * 2, shuffle=False, collate_fn=collate)

    extra = {}
    if cfg.weights_dtype:
        extra["dtype"] = getattr(torch, cfg.weights_dtype)
    if cfg.attn_implementation:
        extra["attn_implementation"] = cfg.attn_implementation
    model = AutoModelForSequenceClassification.from_pretrained(
        cfg.model_name, num_labels=tr_y.shape[1], problem_type="multi_label_classification",
        ignore_mismatched_sizes=True, **extra)  # «голова» класифікатора створюється заново
    if model.config.pad_token_id is None:  # декодерні моделі (Gemma) шукають останній непаддинговий токен
        model.config.pad_token_id = tok.pad_token_id
    if cfg.grad_checkpointing and device.type == "cuda":
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    if cfg.lora_r:
        from peft import LoraConfig, TaskType, get_peft_model
        model = get_peft_model(model, LoraConfig(task_type=TaskType.SEQ_CLS, r=cfg.lora_r, lora_alpha=cfg.lora_alpha,
                                                 lora_dropout=cfg.lora_dropout, target_modules="all-linear"))
        n_tr = sum(p.numel() for p in model.parameters() if p.requires_grad)
        n_all = sum(p.numel() for p in model.parameters())
        log(f"  LoRA r={cfg.lora_r}: навчається {n_tr / 1e6:.1f} млн з {n_all / 1e6:.0f} млн параметрів ({n_tr / n_all:.2%})")
    model = model.to(device)
    trainable = {n for n, p in model.named_parameters() if p.requires_grad}
    use_bf16 = cfg.bf16 and device.type == "cuda" and torch.cuda.is_bf16_supported()

    # Вага позитивних прикладів: n_neg / n_pos, обмежена зверху (рідкісні техніки важать більше)
    pos = tr_y.sum(0).clip(min=1)
    pos_weight = torch.tensor(np.minimum((len(tr_y) - pos) / pos, cfg.pos_weight_cap), dtype=torch.float32, device=device)
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    no_decay = ["bias", "LayerNorm.weight"]
    named = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
    params = [{"params": [p for n, p in named if not any(nd in n for nd in no_decay)], "weight_decay": cfg.weight_decay},
              {"params": [p for n, p in named if any(nd in n for nd in no_decay)], "weight_decay": 0.0}]
    opt = torch.optim.AdamW(params, lr=cfg.lr)
    steps_per_epoch = math.ceil(len(dl_tr) / cfg.grad_accum)
    total = cfg.max_steps or steps_per_epoch * cfg.epochs
    sched = get_linear_schedule_with_warmup(opt, int(cfg.warmup_ratio * total), total)
    prog = prog or _Progress(None)
    prog.update(force=True, steps_per_epoch=steps_per_epoch, fold_steps=total)

    best = {"score": -1.0, "state": None, "logits": None, "epoch": -1}
    hist = {"step": [], "loss": [], "epoch": [], "val_macro_f1": []}
    step = 0
    for ep in range(cfg.epochs):
        model.train()
        t0 = time.time()
        prog.update(force=True, status="train", epoch=ep + 1, step_in_epoch=0)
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
                prog.s["loss"].append(round(hist["loss"][-1], 4))
                prog.update(step_in_epoch=prog.s["step_in_epoch"] + 1, steps_done=prog.s["steps_done"] + 1)
                if cfg.max_steps and step >= cfg.max_steps:
                    break
        prog.update(force=True, status="eval")
        va_logits = _predict(model, dl_va, device, use_bf16)
        probs = pp.sigmoid(va_logits)
        th = pp.tune_thresholds(va_y, probs)
        score = macro_f1(va_y, pp.predict(probs, th))
        hist["epoch"].append(ep + 1); hist["val_macro_f1"].append(score)
        log(f"  епоха {ep + 1}: val macro-F1 (з порогами) = {score:.4f}; час {time.time() - t0:.0f} с")
        prog.s["val"].setdefault(str(prog.s.get("fold", 0)), []).append(round(score, 4))
        prog.update(force=True)
        if score > best["score"]:
            # для LoRA копіюємо лише навчувані ваги (заморожена модель не змінюється), інакше — усі
            best = {"score": score, "epoch": ep + 1, "logits": va_logits,
                    "state": {k: v.detach().cpu().clone() for k, v in model.state_dict().items()
                              if not cfg.lora_r or k in trainable}}
        if cfg.max_steps and step >= cfg.max_steps:
            break
    model.load_state_dict(best["state"], strict=not cfg.lora_r)
    return model, best, hist


def run_cv(cfg: XLMRConfig, train_texts, y, test_texts, folds: np.ndarray, out_dir: Path,
           folds_to_run=None, save_model_fold: int | None = 0, log=print, aug_texts=None,
           extra_texts=None, extra_y=None) -> dict:
    """Крос-валідація: для кожного фолду навчання, OOF-логіти й логіти тесту; збереження результатів.

    Якщо в out_dir уже є результати інших фолдів (запуск частинами через --folds або після обриву),
    вони зберігаються й об'єднуються з новими; повторно навчений фолд замінює свій попередній результат.
    """
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    log(f"Пристрій: {device}" + (f" ({torch.cuda.get_device_name(0)})" if device.type == "cuda" else ""))
    tok = AutoTokenizer.from_pretrained(cfg.model_name)
    train_texts, test_texts = list(train_texts), list(test_texts)
    k_all = sorted(set(folds.tolist()))
    folds_to_run = folds_to_run or k_all
    oof = np.full(y.shape, np.nan, dtype=np.float32)
    test_by_fold, histories = {}, {}  # логіти тесту від моделі кожного фолду; прогноз тесту — їхнє середнє
    old_sum, old_n = 0.0, 0           # тест зі старого формату файлу (лише середнє, без розбивки за фолдами)
    prev_npz, prev_json = out_dir / "logits.npz", out_dir / "run.json"
    if prev_npz.exists():
        with np.load(prev_npz) as f_:  # читаємо все одразу й закриваємо: файл далі перезаписується
            z = {k: f_[k] for k in f_.files}
        kept = [int(k) for k in z["folds_done"] if int(k) not in folds_to_run]
        if kept and (len(z["oof"]) != len(y) or not np.array_equal(z["folds"], folds)):
            raise ValueError(f"{prev_npz}: інші дані або фолди — задайте нову назву запуску (--run)")
        for k in kept:
            oof[folds == k] = z["oof"][folds == k]
        if "test_by_fold" in z:
            test_by_fold = {k: z["test_by_fold"][i] for i, k in enumerate(map(int, z["folds_done"])) if k in kept}
        elif kept and len(kept) == len(z["folds_done"]):
            old_sum, old_n = z["test"].astype(np.float64) * len(kept), len(kept)
        elif kept:
            log("  Увага: старий файл без розбивки тесту за фолдами — попередні фолди перенавчіть разом із цими.")
            kept = []
        if kept:
            log(f"  Збережено результати попередніх фолдів: {[k + 1 for k in kept]}")
            if prev_json.exists():
                prev = json.loads(prev_json.read_text(encoding="utf-8")).get("histories", {})
                histories = {f"fold{k}": prev[f"fold{k}"] for k in kept if f"fold{k}" in prev}

    def save():
        n = len(test_by_fold) + old_n
        test = (old_sum + sum(test_by_fold.values())) / max(n, 1)
        folds_done = sorted(set(test_by_fold) | {k for k in k_all if not np.isnan(oof[folds == k]).any()})
        np.savez_compressed(prev_npz, oof=oof, test=np.asarray(test, dtype=np.float32), folds=folds,
                            folds_done=np.array(folds_done),
                            **({"test_by_fold": np.stack([test_by_fold[k] for k in sorted(test_by_fold)])}
                               if test_by_fold and not old_n else {}))
        meta = {"config": asdict(cfg), "folds_run": list(map(int, folds_to_run)), "folds_done": folds_done,
                "histories": histories, "device": str(device)}
        prev_json.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return test, meta
    enc_te = tok(test_texts, truncation=True, max_length=cfg.max_len)
    dl_te = DataLoader(_TextDS(enc_te), batch_size=cfg.batch_size * 2, shuffle=False,
                       collate_fn=lambda b: _collate(b, tok.pad_token_id))
    prog = _Progress(out_dir / "progress.json", run=out_dir.name, model=cfg.model_name, device=str(device),
                     folds_to_run=[int(k) + 1 for k in folds_to_run], n_folds=len(k_all), epochs=cfg.epochs)
    for j, k in enumerate(folds_to_run):
        log(f"Фолд {k + 1}/{len(k_all)}")
        prog.update(force=True, status="load", fold=int(k) + 1, fold_idx=j, epoch=0, step_in_epoch=0, loss=[])
        tr, va = np.where(folds != k)[0], np.where(folds == k)[0]
        tr_texts, tr_y = [train_texts[i] for i in tr], y[tr]
        if aug_texts is not None:
            # H4 (ядро роботи): до навчальної частини додаємо переклади тих самих постів іншою мовою з тими самими
            # мітками — модель бачить зміст обома мовами й не може спиратися на мову. Валідація — лише оригінали.
            extra = [i for i in tr if aug_texts[i]]
            tr_texts = tr_texts + [aug_texts[i] for i in extra]
            tr_y = np.concatenate([tr_y, y[extra]])
            log(f"  + {len(extra)} перекладів у навчанні (усього {len(tr_texts)})")
        if extra_texts:
            # Перенесення «пост → стаття»: розмічені абзаци статей додаються до навчання кожного фолду
            # (оцінювання — лише на відкладених абзацах transfer_v1 і на UNLP), у валідацію не потрапляють.
            tr_texts = tr_texts + list(extra_texts)
            tr_y = np.concatenate([tr_y, np.asarray(extra_y, dtype=tr_y.dtype)])
            log(f"  + {len(extra_texts)} абзаців статей у навчанні (усього {len(tr_texts)})")
        model, best, hist = train_fold(cfg, tok, tr_texts, tr_y,
                                       [train_texts[i] for i in va], y[va], device, log, prog)
        oof[va] = best["logits"]
        use_bf16 = cfg.bf16 and device.type == "cuda" and torch.cuda.is_bf16_supported()
        prog.update(force=True, status="test")
        test_by_fold[int(k)] = _predict(model, dl_te, device, use_bf16).astype(np.float32)
        histories[f"fold{k}"] = {**hist, "best_epoch": best["epoch"], "best_val_macro_f1": best["score"]}
        if save_model_fold is not None and k == save_model_fold:
            model.save_pretrained(out_dir / f"model_fold{k}"); tok.save_pretrained(out_dir / f"model_fold{k}")
        save()  # після кожного фолду: обрив не знищить уже навчені фолди
        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()
    test, meta = save()
    prog.update(force=True, status="done")
    return {"oof": oof, "test": test, "meta": meta}

"""Навчання XLM-RoBERTa для виявлення технік маніпуляції (модуль 1) з командного рядка.

Для довгого навчання на десктопі з RTX 5070 зручніше запускати цей скрипт, а не ноутбук:
    python research/01_techniques/train_text_techniques.py --model xlm-roberta-large --run xlmr_large_v1

Швидка перевірка працездатності на процесорі (крихітна модель, кілька кроків):
    python research/01_techniques/train_text_techniques.py --smoke

Результати (логіти OOF і тесту, історія навчання) зберігаються в PRIZMA_HOME/models/m1_text/<run>/,
а копія невеликих файлів — у reports/m1_text/<run>/ (для ноутбука й git).
"""
from __future__ import annotations

import argparse
import shutil

import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import MODELS_DIR, REPORTS_DIR, ensure_dirs, set_seed  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import baseline, xlmr  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Модуль 1: навчання XLM-R на UNLP 2025")
    ap.add_argument("--model", default="xlm-roberta-large")
    ap.add_argument("--run", default=None, help="назва запуску (папка з результатами; нова для кожного експерименту)")
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--grad-accum", type=int, default=2)
    ap.add_argument("--max-len", type=int, default=512)
    ap.add_argument("--folds", type=str, default="all", help="«all» або номери через кому, напр. 0,1")
    ap.add_argument("--lora-r", type=int, default=0, help="ранг LoRA; 0 — повне донавчання (як для XLM-R)")
    ap.add_argument("--dtype", default=None, help="«bfloat16» — ваги в bf16 (для LLM на кшталт Gemma)")
    ap.add_argument("--attn", default=None, help="реалізація уваги; для Gemma 2 — «eager»")
    ap.add_argument("--augment-translations", action="store_true",
                    help="H4: додати до навчання переклади постів іншою мовою (research/core/C4_translation_aug/translate_unlp_train.py)")
    ap.add_argument("--extra-train", default=None,
                    help="назва набору абзаців статей у C:/prizma/data/annotation (напр. art_train_v1): "
                         "<назва>_texts.jsonl + <назва>_labels_claude_v2.jsonl додаються до навчання кожного фолду")
    ap.add_argument("--seed", type=int, default=2026, help="зерно навчання; поділ на фолди лишається тим самим (2026)")
    ap.add_argument("--smoke", action="store_true", help="швидка перевірка на CPU з крихітною моделлю")
    a = ap.parse_args()
    if not a.run and not a.smoke:
        ap.error("вкажіть --run (нова назва запуску, напр. xlmr_large_v2) — щоб не перезаписати існуючі результати")

    ensure_dirs(); set_seed(a.seed)
    d = unlp.load()
    folds = baseline.make_folds(d.y_train)          # ті самі фолди, що й у базової моделі
    train_texts, test_texts, y = d.train["content"], d.test["content"], d.y_train

    cfg = xlmr.XLMRConfig(model_name=a.model, epochs=a.epochs, lr=a.lr, batch_size=a.batch_size,
                          grad_accum=a.grad_accum, max_len=a.max_len, lora_r=a.lora_r,
                          weights_dtype=a.dtype, attn_implementation=a.attn, seed=a.seed)
    folds_to_run = None if a.folds == "all" else [int(x) for x in a.folds.split(",")]
    if a.smoke:  # крихітна модель і мала підвибірка — лише перевірка, що код працює без помилок (з --lora-r — і LoRA)
        cfg = xlmr.XLMRConfig(model_name="hf-tiny-model-private/tiny-random-XLMRobertaXLForSequenceClassification",
                              epochs=1, max_len=64, batch_size=4, grad_accum=1, max_steps=3, bf16=False, lora_r=a.lora_r)
        a.run, folds_to_run = "smoke_lora" if a.lora_r else "smoke", [0]
        n = 200
        train_texts, y, folds, test_texts = train_texts[:n], y[:n], folds[:n], test_texts[:50]

    aug = None
    if a.augment_translations:
        import pandas as pd
        from prizma.config import DATA_DIR
        tr_map = pd.read_parquet(DATA_DIR / "processed" / "unlp_train_translated.parquet").set_index("id")["translated"]
        aug = [tr_map.get(i) for i in d.train["id"][:len(train_texts)]]
        print(f"Переклади для навчання: {sum(x is not None for x in aug)} з {len(aug)}")

    ex_t = ex_y = None
    if a.extra_train:
        import json
        from prizma.config import DATA_DIR
        from prizma.data.unlp import TECHNIQUES
        ann = DATA_DIR / "annotation"
        texts = {r["idx"]: r["text"] for r in map(json.loads, open(ann / f"{a.extra_train}_texts.jsonl", encoding="utf-8"))}
        labs = [r for r in map(json.loads, open(ann / f"{a.extra_train}_labels_claude_v2.jsonl", encoding="utf-8")) if "idx" in r]
        ex_t = [texts[r["idx"]] for r in labs]
        ex_y = np.array([[int(t in r["techniques"]) for t in TECHNIQUES] for r in labs], dtype=y.dtype)
        print(f"Абзаци статей для навчання: {len(ex_t)}, з технікою: {int((ex_y.sum(1) > 0).sum())}")

    out = MODELS_DIR / "m1_text" / a.run
    res = xlmr.run_cv(cfg, train_texts, y, test_texts, folds, out, folds_to_run=folds_to_run,
                      save_model_fold=None if a.smoke else 0, aug_texts=aug,
                      extra_texts=ex_t, extra_y=ex_y)
    rep = REPORTS_DIR / "m1_text" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    for f in ("logits.npz", "run.json"):
        shutil.copy(out / f, rep / f)
    print(f"Готово. Результати: {out}\nКопія для ноутбука: {rep}")


if __name__ == "__main__":
    main()

"""Застосування навчених моделей технік до нових текстів і машинний переклад uk↔ru.

Спільний код для кроків дослідження (оцінка постів, тест перекладу, H4, H5), щоб скрипти не імпортували один одного.
"""
from __future__ import annotations

import numpy as np
import torch

from prizma.config import MODELS_DIR
from prizma.text import postprocess as pp

GEMMA_BASE = "google/gemma-2-2b"
NLLB = "facebook/nllb-200-distilled-600M"
M2M = "facebook/m2m100_1.2B"  # другий, незалежний перекладач (інша архітектура й навчальні дані)
NLLB_CODE = {"uk": "ukr_Cyrl", "ru": "rus_Cyrl"}


def load_gemma(device, run: str = "gemma2_2b_lora_v1"):
    """Gemma 2-2B + LoRA-адаптер фолду 0 з MODELS_DIR/m1_text/<run>/model_fold0."""
    from peft import PeftModel
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    adapter = MODELS_DIR / "m1_text" / run / "model_fold0"
    tok = AutoTokenizer.from_pretrained(adapter)
    base = AutoModelForSequenceClassification.from_pretrained(
        GEMMA_BASE, num_labels=10, problem_type="multi_label_classification",
        dtype=torch.bfloat16, attn_implementation="eager")
    base.config.pad_token_id = tok.pad_token_id
    model = PeftModel.from_pretrained(base, adapter).to(device).eval()
    return tok, model


def calibration_from_oof(oof: np.ndarray, y: np.ndarray):
    """Платт і пороги з OOF-логітів (рядки з NaN — фолди, яких немає, — пропускаються)."""
    ok = ~np.isnan(oof).any(1)
    calib = pp.fit_platt(oof[ok], y[ok])
    th = pp.tune_thresholds(y[ok], pp.apply_platt(oof[ok], calib))
    return calib, th


def score(texts: list[str], tok, model, calib, device, batch: int = 16, max_len: int = 512) -> np.ndarray:
    """Відкалібровані ймовірності 10 технік для списку текстів."""
    probs = []
    for i in range(0, len(texts), batch):
        enc = tok(texts[i:i + batch], truncation=True, max_length=max_len, padding=True, return_tensors="pt").to(device)
        with torch.no_grad(), torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=device.type == "cuda"):
            probs.append(pp.apply_platt(model(**enc).logits.float().cpu().numpy(), calib))
    return np.concatenate(probs)


def translate(texts: list[str], src: str, tgt: str, device, batch: int = 8, mt: str = "nllb") -> list[str]:
    """Переклад uk↔ru моделлю NLLB-200 (основна) або M2M-100 (перевірка незалежним перекладачем)."""
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    if mt == "m2m100":
        tok = AutoTokenizer.from_pretrained(M2M, src_lang=src)
        model = AutoModelForSeq2SeqLM.from_pretrained(M2M, dtype=torch.bfloat16).to(device).eval()
        bos = tok.get_lang_id(tgt)
    else:
        tok = AutoTokenizer.from_pretrained(NLLB, src_lang=NLLB_CODE[src])
        model = AutoModelForSeq2SeqLM.from_pretrained(NLLB, dtype=torch.bfloat16).to(device).eval()
        bos = tok.convert_tokens_to_ids(NLLB_CODE[tgt])
    out = []
    for i in range(0, len(texts), batch):
        enc = tok(texts[i:i + batch], return_tensors="pt", padding=True, truncation=True, max_length=512).to(device)
        with torch.no_grad():
            gen = model.generate(**enc, forced_bos_token_id=bos, max_new_tokens=600, num_beams=4)
        out += tok.batch_decode(gen, skip_special_tokens=True)
        if (i // batch) % 10 == 0:
            print(f"    переклад {src}→{tgt} ({mt}): {min(i + batch, len(texts))}/{len(texts)}", flush=True)
    del model
    torch.cuda.empty_cache()
    return out

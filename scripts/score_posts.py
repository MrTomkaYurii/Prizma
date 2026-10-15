"""Пакетна оцінка постів Telegram власною моделлю технік (Gemma 2-2B + LoRA, фолд 0) — для SQI та ядра роботи (SQI-E).

    python scripts/score_posts.py                 # оцінити всі ще не оцінені пости
    python scripts/score_posts.py --limit 500     # пробний запуск

Читає C:\\prizma\\data\\telegram\\posts.sqlite лише на читання (збір може йти паралельно) і пише в окрему базу
C:\\prizma\\data\\analysis.sqlite, таблиця technique_scores: відкалібровані (Платт) імовірності 10 технік, k1 (максимум),
кількість технік вище порогу, мова поста. Повторний запуск дооцінює лише нові пости.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from prizma.config import DATA_DIR, MODELS_DIR, REPORTS_DIR  # noqa: E402
from prizma.data.unlp import guess_lang  # noqa: E402
from prizma.text import postprocess as pp  # noqa: E402

MODEL_TAG = "gemma2_2b_lora_v1_fold0"
POSTS_DB = DATA_DIR / "telegram" / "posts.sqlite"
OUT_DB = DATA_DIR / "analysis.sqlite"
MIN_CHARS = 20  # коротші пости (підписи до фото, «👇») не оцінюємо


def load_model(device, run: str = "gemma2_2b_lora_v1"):
    from peft import PeftModel
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    adapter = MODELS_DIR / "m1_text" / run / "model_fold0"
    tok = AutoTokenizer.from_pretrained(adapter)
    base = AutoModelForSequenceClassification.from_pretrained(
        "google/gemma-2-2b", num_labels=10, problem_type="multi_label_classification",
        dtype=torch.bfloat16, attn_implementation="eager")
    base.config.pad_token_id = tok.pad_token_id
    model = PeftModel.from_pretrained(base, adapter).to(device).eval()
    return tok, model


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # консоль Windows (cp1251) не виводить «≈» та інші символи
    ap = argparse.ArgumentParser(description="Оцінка постів Telegram моделлю технік")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--max-len", type=int, default=512)
    ap.add_argument("--model-run", default="gemma2_2b_lora_v1", help="папка моделі в models/m1_text (фолд 0)")
    ap.add_argument("--calib-from-oof", action="store_true",
                    help="Платт і пороги з OOF цієї моделі (для нових моделей без postprocess_*.json)")
    a = ap.parse_args()
    global MODEL_TAG
    MODEL_TAG = f"{a.model_run}_fold0"

    post = json.loads((REPORTS_DIR / "m1_text" / "postprocess_Gemma_2-2B_plus_LoRA.json").read_text(encoding="utf-8"))
    techs, th = post["techniques"], np.array(post["thresholds"])
    calib = np.stack([post["platt_a"], post["platt_b"]], axis=1)
    if a.calib_from_oof:  # калібрування з повних OOF самої моделі (5 фолдів)
        from prizma.data import unlp as _u
        y = _u.load().y_train
        z = np.load(REPORTS_DIR / "m1_text" / a.model_run / "logits.npz")
        ok = ~np.isnan(z["oof"]).any(1)
        calib = pp.fit_platt(z["oof"][ok], y[ok])
        th = pp.tune_thresholds(y[ok], pp.apply_platt(z["oof"][ok], calib))

    out = sqlite3.connect(OUT_DB)
    cols = ", ".join(f"p_{t} REAL" for t in techs)
    out.execute(f"""create table if not exists technique_scores (
        channel TEXT, msg_id INTEGER, model TEXT, lang TEXT, {cols}, k1 REAL, n_detected INTEGER, scored_at TEXT,
        primary key (channel, msg_id, model))""")
    done = {(c, m) for c, m in out.execute("select channel, msg_id from technique_scores where model = ?", (MODEL_TAG,))}

    src = sqlite3.connect(f"file:{POSTS_DB}?mode=ro", uri=True, timeout=30)  # лише читання: збір може писати паралельно
    rows = [(c, m, t) for c, m, t in src.execute("select channel, msg_id, text from posts where length(text) >= ?", (MIN_CHARS,))
            if (c, m) not in done]
    src.close()
    if a.limit:
        rows = rows[: a.limit]
    print(f"До оцінки: {len(rows)} постів (уже оцінено: {len(done)})")
    if not rows:
        return

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tok, model = load_model(device, a.model_run)
    print(f"Модель {MODEL_TAG} на {device}")

    rows.sort(key=lambda r: len(r[2]))  # схожа довжина в пакеті — менше доповнення, швидше
    t0, n = time.time(), 0
    insert = f"insert or replace into technique_scores values ({', '.join('?' * (len(techs) + 7))})"  # 4 ключові + 10 технік + k1, n_detected, scored_at
    for i in range(0, len(rows), a.batch_size):
        batch = rows[i:i + a.batch_size]
        enc = tok([r[2] for r in batch], truncation=True, max_length=a.max_len, padding=True, return_tensors="pt").to(device)
        with torch.no_grad(), torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=device.type == "cuda"):
            logits = model(**enc).logits.float().cpu().numpy()
        probs = pp.apply_platt(logits, calib)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        out.executemany(insert, [
            (c, m, MODEL_TAG, guess_lang(t), *map(float, p), float(p.max()), int((p >= th).sum()), now)
            for (c, m, t), p in zip(batch, probs)])
        n += len(batch)
        if (i // a.batch_size) % 50 == 0:
            out.commit()
            rate = n / (time.time() - t0)
            print(f"  {n}/{len(rows)} · {rate:.1f} пост/с · лишилось ≈ {(len(rows) - n) / rate / 60:.0f} хв", flush=True)
    out.commit()
    out.close()
    print(f"Готово: {n} постів за {(time.time() - t0) / 60:.1f} хв → {OUT_DB}")


if __name__ == "__main__":
    main()

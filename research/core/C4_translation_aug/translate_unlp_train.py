"""Переклад навчальних постів UNLP 2025 на іншу мову (uk→ru, ru→uk) для H4 — донавчання детектора на парах перекладів.

    python research/core/C4_translation_aug/translate_unlp_train.py              # усі 3 822 пости (≈ 1 год на RTX 5070)
    python research/core/C4_translation_aug/translate_unlp_train.py --limit 50   # проба

Довгі пости ріжуться на шматки (абзаци → речення, ≤ CHUNK символів), кожен перекладається NLLB-200 окремо й
склеюється назад — щоб не обрізати текст на 512 токенах. Результат: PRIZMA_HOME/data/processed/unlp_train_translated.parquet
(id, lang, translated). Повторний запуск дoперекладає лише відсутні.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import pandas as pd
import torch

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import DATA_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402

NLLB = "facebook/nllb-200-distilled-600M"
CODE = {"uk": "ukr_Cyrl", "ru": "rus_Cyrl"}
CHUNK = 600
OUT = DATA_DIR / "processed" / "unlp_train_translated.parquet"


def chunks(text: str) -> list[str]:
    """Абзаци; задовгі абзаци — на речення; речення склеюються до ≤ CHUNK символів."""
    out = []
    for para in [p for p in text.split("\n") if p.strip()]:
        if len(para) <= CHUNK:
            out.append(para); continue
        cur = ""
        for sent in re.split(r"(?<=[.!?…])\s+", para):
            if cur and len(cur) + len(sent) + 1 > CHUNK:
                out.append(cur); cur = sent
            else:
                cur = f"{cur} {sent}".strip()
        if cur:
            out.append(cur)
    return out or [text]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Переклад навчальних постів UNLP")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--batch", type=int, default=16)
    a = ap.parse_args()

    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, logging as hf_logging
    hf_logging.set_verbosity_error()  # без попереджень max_length / max_new_tokens на кожен пакет

    d = unlp.load()
    tr = d.train[["id", "content", "lang"]].copy()
    tr = tr[tr["lang"].isin(CODE)]
    done = pd.read_parquet(OUT) if OUT.exists() else pd.DataFrame(columns=["id", "lang", "translated"])
    todo = tr[~tr["id"].isin(done["id"])]
    if a.limit:
        todo = todo.head(a.limit)
    print(f"До перекладу: {len(todo)} постів (уже: {len(done)})")

    device = torch.device("cuda")
    model = AutoModelForSeq2SeqLM.from_pretrained(NLLB, dtype=torch.bfloat16).to(device).eval()
    rows, t0 = [], time.time()
    for src in ("uk", "ru"):
        part = todo[todo["lang"] == src]
        if part.empty:
            continue
        tgt = "ru" if src == "uk" else "uk"
        tok = AutoTokenizer.from_pretrained(NLLB, src_lang=CODE[src])
        pieces = [(pid, k, c) for pid, text in zip(part["id"], part["content"]) for k, c in enumerate(chunks(text))]
        pieces.sort(key=lambda x: len(x[2]))  # схожа довжина в пакеті — швидше
        res = {}
        for i in range(0, len(pieces), a.batch):
            b = pieces[i:i + a.batch]
            enc = tok([c for _, _, c in b], return_tensors="pt", padding=True, truncation=True, max_length=512).to(device)
            with torch.no_grad():
                gen = model.generate(**enc, forced_bos_token_id=tok.convert_tokens_to_ids(CODE[tgt]),
                                     max_new_tokens=400, num_beams=4)
            for (pid, k, _), t in zip(b, tok.batch_decode(gen, skip_special_tokens=True)):
                res[(pid, k)] = t
            if (i // a.batch) % 25 == 0:
                print(f"  {src}→{tgt}: {min(i + a.batch, len(pieces))}/{len(pieces)} шматків · {(time.time() - t0) / 60:.1f} хв", flush=True)
        for pid, text in zip(part["id"], part["content"]):
            n = len(chunks(text))
            rows.append({"id": pid, "lang": src, "translated": "\n".join(res[(pid, k)] for k in range(n))})

    out = pd.concat([done, pd.DataFrame(rows)], ignore_index=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT, index=False)
    print(f"Готово: {len(rows)} нових перекладів за {(time.time() - t0) / 60:.1f} хв → {OUT} (усього {len(out)})")


if __name__ == "__main__":
    main()

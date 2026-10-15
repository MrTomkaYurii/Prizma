"""Мовний ярлик моделі підсвітки (span-модель): чи підсвічує вона більше в російській версії того самого змісту.

    python research/02_spans/spans_language_test.py --run spans_lang_v1

Той самий метод, що й для детектора технік (ядро, core/C3):
  * пари перекладу NLLB з тесту перекладу (`reports/m1_translation/translation_v1/pairs.csv`: UNLP і Telegram);
  * природні пари — та сама новина двома мовами в різних каналах (`reports/m1_translation/<run>/pairs_0.93.csv`).
Міра: частка символів поста, позначених як маніпулятивні (ймовірність ≥ поріг моделі, 0,35), і Δ = частка(ru) − частка(uk).
Якщо модель реагує на зміст, Δ ≈ 0. Модель — фолд 0 (`MODELS_DIR/m1_spans/spans_xlmr_v1/model_fold0`).
Звіт: reports/m1_spans/<run>/metrics.json.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import DATA_DIR, MODELS_DIR, REPORTS_DIR  # noqa: E402
from prizma.text import spans as S  # noqa: E402


def boot_ci(x: np.ndarray, rng, n: int = 2000) -> list[float]:
    b = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(n)]
    return [round(float(np.quantile(b, .05)), 4), round(float(np.quantile(b, .95)), 4)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Мовний ярлик моделі підсвітки")
    ap.add_argument("--run", required=True, help="назва запуску (нова для кожного експерименту)")
    ap.add_argument("--model-run", default="spans_xlmr_v1")
    ap.add_argument("--pairs-run", default="natural_pairs_v4_full", help="запуск natural_pairs.py з файлами pairs_<поріг>.csv")
    a = ap.parse_args()
    rng = np.random.default_rng(2026)
    device = torch.device("cuda")

    th = json.loads((REPORTS_DIR / "m1_spans" / a.model_run / "metrics.json").read_text(encoding="utf-8"))["threshold"]
    from transformers import AutoModelForTokenClassification, AutoTokenizer
    path = MODELS_DIR / "m1_spans" / a.model_run / "model_fold0"
    tok = AutoTokenizer.from_pretrained(path)
    model = AutoModelForTokenClassification.from_pretrained(path).to(device)
    cfg = S.SpanConfig()
    share = lambda texts: np.array([float((p >= th).mean()) if len(p) else 0.0
                                    for p in S.predict_char_probs(model, tok, list(texts), cfg, device, True)])
    res = {"run": a.run, "model": f"{a.model_run}_fold0", "threshold": th}

    # 1) пари перекладу NLLB (UNLP і Telegram)
    tp = pd.read_csv(REPORTS_DIR / "m1_translation" / "translation_v1" / "pairs.csv", encoding="utf-8-sig")
    tp["s_orig"], tp["s_tr"] = share(tp.text), share(tp.translated)
    tp["delta"] = tp.s_tr - tp.s_orig
    for (st, lg), g in tp.groupby(["set", "lang"]):
        key = f"translation_{st}_{lg}_to_{'ru' if lg == 'uk' else 'uk'}"
        res[key] = {"n": int(len(g)), "mean_delta_share": round(float(g.delta.mean()), 4), "ci90": boot_ci(g.delta.to_numpy(), rng),
                    "share_orig_mean": round(float(g.s_orig.mean()), 4)}
        print(key, res[key], flush=True)

    # 2) природні пари
    pairs = pd.read_csv(REPORTS_DIR / "m1_translation" / a.pairs_run / "pairs_0.93.csv", encoding="utf-8-sig")
    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    po = pd.read_sql("select channel, msg_id, text from posts", src)
    src.close()
    txt = dict(zip(po.channel + ":" + po.msg_id.astype(str), po.text))
    ru, uk = share(pairs.ru_key.map(txt)), share(pairs.uk_key.map(txt))
    d = ru - uk
    res["natural_pairs_0.93"] = {"n": int(len(d)), "mean_share_ru_minus_uk": round(float(d.mean()), 4), "ci90": boot_ci(d, rng),
                                 "share_ru_mean": round(float(ru.mean()), 4), "share_uk_mean": round(float(uk.mean()), 4),
                                 "share_pairs_ru_higher": round(float((d > 0).mean()), 3)}
    print("natural_pairs_0.93", res["natural_pairs_0.93"])

    rep = REPORTS_DIR / "m1_spans" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Звіт: {rep}")


if __name__ == "__main__":
    main()

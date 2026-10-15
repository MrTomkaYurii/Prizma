"""Навчання моделі фрагментів (підсвітки) на UNLP 2025: XLM-RoBERTa позначає маніпулятивні фрагменти тексту.

    python research/02_spans/train_spans.py --run spans_xlmr_v1            # повне навчання на GPU (5 фолдів)
    python research/02_spans/train_spans.py --smoke                        # швидка перевірка на крихітній моделі

Результати: PRIZMA_HOME/models/m1_spans/<run>/ (імовірності символів, ваги фолду 0) і
reports/m1_spans/<run>/metrics.json (поріг, F1 на OOF і тесті Public/Private, за мовами).
Монітор: python research/_automation/monitor_training.py --run <run>
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import DATA_DIR, MODELS_DIR, REPORTS_DIR, ensure_dirs, set_seed  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import baseline, spans  # noqa: E402


def gold_train(d) -> list[list[tuple[int, int]]]:
    return [[(int(s), int(e)) for s, e in (tw if tw is not None else [])] for tw in d.train["trigger_words"]]


def gold_test(d) -> list[list[tuple[int, int]]]:
    sol = pd.read_csv(DATA_DIR / "raw" / "unlp2025" / "span_detection" / "solution.csv").set_index("id")
    def parse(v):  # NaN — пост без маніпулятивних фрагментів
        return [] if not isinstance(v, str) else [(int(s), int(e)) for s, e in ast.literal_eval(v)]
    return [parse(sol.loc[i, "trigger_words"]) for i in d.test["id"]]


def main():
    ap = argparse.ArgumentParser(description="Модель фрагментів (підсвітки) на UNLP 2025")
    ap.add_argument("--model", default="xlm-roberta-large")
    ap.add_argument("--run", default=None, help="назва запуску (нова для кожного експерименту) — існуючі результати не перезаписуються")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--grad-accum", type=int, default=2)
    ap.add_argument("--folds", default="all", help="«all» або номери через кому, напр. 0,1")
    ap.add_argument("--augment-translations", action="store_true",
                    help="H4 для фрагментів: + переклади з перенесеною розміткою (research/02_spans/project_translations.py)")
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()

    ensure_dirs(); set_seed(2026)
    d = unlp.load()
    texts, gold = list(d.train["content"]), gold_train(d)
    test_texts, test_gold = list(d.test["content"]), gold_test(d)
    folds = baseline.make_folds(d.y_train)  # ті самі фолди, що й у класифікатора технік
    usage, lang = d.test["usage"].to_numpy(), d.test["lang"].to_numpy()

    cfg = spans.SpanConfig(model_name=a.model, epochs=a.epochs, lr=a.lr, batch_size=a.batch_size, grad_accum=a.grad_accum)
    folds_to_run = None if a.folds == "all" else [int(x) for x in a.folds.split(",")]
    if not a.run and not a.smoke:
        ap.error("вкажіть --run (нова назва запуску, напр. spans_xlmr_v2)")
    if a.smoke:
        cfg = spans.SpanConfig(model_name="hf-tiny-model-private/tiny-random-XLMRobertaXLForSequenceClassification",
                               epochs=1, max_len=64, stride=16, batch_size=4, grad_accum=1, max_steps=3, bf16=False)
        a.run, folds_to_run = "spans_smoke", [0]
        n = 200
        texts, gold, folds = texts[:n], gold[:n], folds[:n]
        test_texts, test_gold, usage, lang = test_texts[:60], test_gold[:60], usage[:60], lang[:60]

    out = MODELS_DIR / "m1_spans" / a.run
    aug = None
    if a.augment_translations:
        import json as _json
        import pandas as pd
        from prizma.config import DATA_DIR
        t = pd.read_parquet(DATA_DIR / "processed" / "unlp_train_translated_spans.parquet").set_index("id")
        aug = [(t.translated[i], [tuple(x) for x in _json.loads(t.spans[i])]) if i in t.index else None
               for i in d.train["id"][:len(texts)]]
        print(f"Переклади з перенесеною розміткою: {sum(x is not None for x in aug)} з {len(aug)}")
    res = spans.run_cv(cfg, texts, gold, test_texts, folds, out, folds_to_run=folds_to_run,
                       save_model_fold=None if a.smoke else 0, aug=aug)

    # Поріг — за OOF (тестові мітки не використовуються); потім оцінка на тесті
    have = [i for i, p in enumerate(res["oof"]) if p is not None and len(p) == len(texts[i])]
    th, oof_f1 = spans.tune_threshold([texts[i] for i in have], [gold[i] for i in have], [res["oof"][i] for i in have])
    pred = spans.probs_to_spans(test_texts, res["test"], th)
    metrics = {"threshold": round(th, 2), "oof_char_f1_micro_tuned": round(oof_f1, 4), "oof_posts": len(have)}
    for name, m in {"all": np.ones(len(test_texts), bool), "public": usage == "Public", "private": usage == "Private",
                    "uk": lang == "uk", "ru": lang == "ru"}.items():
        idx = np.where(m)[0]
        if len(idx) == 0:
            continue
        r = spans.char_f1([test_texts[i] for i in idx], [test_gold[i] for i in idx], [pred[i] for i in idx])
        metrics.update({f"test_{name}_{k}": round(v, 4) for k, v in r.items()})

    rep = REPORTS_DIR / "m1_spans" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (rep / "run.json").write_text((out / "run.json").read_text(encoding="utf-8"), encoding="utf-8")
    with open(rep / "test_spans.jsonl", "w", encoding="utf-8") as f:
        for i, sp in zip(d.test["id"][:len(pred)], pred):
            f.write(json.dumps({"id": i, "spans": sp}) + "\n")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Готово. Результати: {out}\nЗвіт: {rep}")


if __name__ == "__main__":
    main()

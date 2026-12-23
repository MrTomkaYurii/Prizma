"""Розмітка пілотної вибірки локальною мовною моделлю (запускати на ПК з GPU).

    ollama pull qwen3:14b
    python research/06_narratives/annotate_llm.py --annotator qwen3 --model qwen3:14b
    python research/06_narratives/annotate_llm.py --annotator mamaylm --model <назва моделі MamayLM в Ollama>

Покрокова інструкція: docs/labeling/06_ollama_annotation.md
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

import pandas as pd  # noqa: E402

from prizma.annotate import llm  # noqa: E402
from prizma.collect import store  # noqa: E402
from prizma.config import REPORTS_DIR  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--annotator", required=True, help="коротке ім'я: qwen3 / mamaylm")
ap.add_argument("--model", required=True, help="назва моделі на сервері (як у `ollama list`)")
ap.add_argument("--base-url", default="http://localhost:11434")
ap.add_argument("--api", choices=["ollama", "openai"], default="ollama")
ap.add_argument("--limit", type=int, help="розмітити лише перші N постів (для перевірки)")
a = ap.parse_args()

try:
    models = llm.check_server(a.base_url, a.api)
except RuntimeError as e:
    sys.exit(f"ПОМИЛКА: {e} Запустіть Ollama (значок у треї біля годинника) і повторіть команду.")
if a.model not in models and f"{a.model}:latest" not in models:
    sys.exit(f"Моделі «{a.model}» немає на сервері. Доступні: {models}. Завантажте її: ollama pull {a.model}")

ids = pd.read_csv(REPORTS_DIR / "m5_narratives" / "sample_ids.csv").sort_values("idx")
sample = ids.merge(store.load_posts(), on=["channel", "msg_id"], how="left")
missing = sample["text"].isna().sum()
if missing:
    sys.exit(f"У базі немає {missing} постів вибірки. Скопіюйте C:\\prizma\\data з ноутбука (див. інструкцію 02).")
if a.limit:
    sample = sample.head(a.limit)
print(f"Вибірка: {len(sample)} постів; модель {a.model}")
print(llm.annotate_sample(sample, a.annotator, a.model, a.base_url, a.api))

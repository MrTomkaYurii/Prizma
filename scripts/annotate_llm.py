"""Розмітка пілотної вибірки локальною мовною моделлю (запускати на ПК з GPU).

    ollama pull qwen3:14b
    python scripts/annotate_llm.py --annotator qwen3 --model qwen3:14b
    python scripts/annotate_llm.py --annotator mamaylm --model <назва моделі MamayLM в Ollama>
"""
import argparse

import pandas as pd

from prizma.annotate import core, llm
from prizma.collect import store
from prizma.config import REPORTS_DIR

ap = argparse.ArgumentParser()
ap.add_argument("--annotator", required=True, help="коротке ім'я: qwen3 / mamaylm")
ap.add_argument("--model", required=True, help="назва моделі на сервері")
ap.add_argument("--base-url", default="http://localhost:11434/v1")
a = ap.parse_args()

ids = pd.read_csv(REPORTS_DIR / "m5_narratives" / "sample_ids.csv")
sample = store.load_posts().merge(ids, on=["channel", "msg_id"])
print(f"Вибірка: {len(sample)} постів; модель {a.model}")
print(llm.annotate_sample(sample, a.annotator, a.model, a.base_url))

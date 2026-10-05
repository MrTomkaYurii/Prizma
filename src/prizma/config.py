"""Шляхи та загальні налаштування проєкту.

Код і тексти лежать у репозиторії (папка «Диплом»), а важкі файли — датасети, ваги моделей, кеш —
у папці PRIZMA_HOME поза OneDrive (за замовчуванням C:\\prizma). Шлях можна змінити у файлі .env.
"""
from __future__ import annotations

import os
import random
from pathlib import Path

import numpy as np

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv необов'язковий
    load_dotenv = None

# Корінь репозиторію: src/prizma/config.py → два рівні вгору
REPO_ROOT = Path(__file__).resolve().parents[2]
if load_dotenv is not None:
    load_dotenv(REPO_ROOT / ".env")

PRIZMA_HOME = Path(os.environ.get("PRIZMA_HOME", r"C:\prizma"))
DATA_DIR = PRIZMA_HOME / "data"          # сирі та оброблені дані
MODELS_DIR = PRIZMA_HOME / "models"      # ваги навчених моделей
CACHE_DIR = PRIZMA_HOME / "cache"        # кеш Hugging Face тощо
REPORTS_DIR = REPO_ROOT / "reports"      # невеликі звіти та графіки (зберігаються в git)

# Кеш моделей Hugging Face теж поза OneDrive
os.environ.setdefault("HF_HOME", str(CACHE_DIR / "huggingface"))


def ensure_dirs() -> None:
    """Створює робочі папки, якщо їх ще немає."""
    for d in (DATA_DIR, MODELS_DIR, CACHE_DIR, REPORTS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def set_seed(seed: int = 2026) -> None:
    """Фіксує генератори випадкових чисел для відтворюваності експериментів."""
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch

        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass

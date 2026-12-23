"""Реєстр джерел: список каналів з групами та еталонними мітками якості.

Файл configs/sources/channels_seed.csv зберігається в git. Групи (розділ 2, підрозділ 2.2.2):
  * imi_white      — Telegram-канали медіа з «Білого списку» ІМІ → еталонна мітка high;
  * official_list  — канали з публічних переліків СБУ (2022) і РНБО / ЦПД (2021) → еталонна мітка low;
  * unlabeled      — популярні канали без зовнішньої оцінки (об'єкт аналізу, не еталон).
"""
from __future__ import annotations

import pandas as pd

from prizma.config import REPO_ROOT

REGISTRY_CSV = REPO_ROOT / "configs" / "sources" / "channels_seed.csv"
GROUP_UK = {"imi_white": "Білий список ІМІ", "official_list": "Переліки СБУ / РНБО", "unlabeled": "Без мітки"}


def load_registry() -> pd.DataFrame:
    df = pd.read_csv(REGISTRY_CSV, dtype=str).fillna("")
    return df

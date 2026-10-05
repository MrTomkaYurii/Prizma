"""Набір даних UNLP 2025 Shared Task «Detecting Social Media Manipulation».

Джерело: https://github.com/unlp-workshop/unlp-2025-shared-task (ліцензія CC BY-NC-SA 4.0).
Пости з українських Telegram-каналів (українською та російською), розмічені медіаекспертами Texty.org.ua
за 10 техніками маніпуляції. Після змагання організатори опублікували правильні відповіді для тестової
вибірки (solution.csv), тому модель можна оцінити на тих самих даних, що й учасників.
"""
from __future__ import annotations

import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from prizma.config import DATA_DIR

RAW_URL = "https://raw.githubusercontent.com/unlp-workshop/unlp-2025-shared-task/main/data"
UNLP_DIR = DATA_DIR / "raw" / "unlp2025"
FILES = [
    "techniques_classification/train.parquet",
    "techniques_classification/test.csv",
    "techniques_classification/solution.csv",
    "span_detection/solution.csv",
    "techniques-en.md",
    "techniques-uk.md",
]

# Порядок технік — як у файлі відповідей (solution.csv)
TECHNIQUES = [
    "straw_man", "appeal_to_fear", "fud", "bandwagon", "whataboutism",
    "loaded_language", "glittering_generalities", "euphoria", "cherry_picking", "cliche",
]
# Українські назви для графіків і таблиць
TECH_UK = {
    "straw_man": "Солом'яне опудало",
    "appeal_to_fear": "Апеляція до страху",
    "fud": "Страх, невизначеність, сумнів",
    "bandwagon": "Ефект натовпу",
    "whataboutism": "«А у вас...»",
    "loaded_language": "Емоційна лексика",
    "glittering_generalities": "Блискучі узагальнення",
    "euphoria": "Ейфорія",
    "cherry_picking": "Вибіркові факти",
    "cliche": "Кліше",
}


def download(force: bool = False) -> Path:
    """Завантажує файли набору з GitHub у PRIZMA_HOME/data/raw/unlp2025 (якщо їх ще немає)."""
    for f in FILES:
        dst = UNLP_DIR / f
        if dst.exists() and not force:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(f"{RAW_URL}/{f}", dst)
    return UNLP_DIR


# Літери, що є лише в українській (і, ї, є, ґ) або лише в російській (ы, э, ъ, ё) абетці
_UK = re.compile(r"[іїєґІЇЄҐ]")
_RU = re.compile(r"[ыэъёЫЭЪЁ]")


def guess_lang(text: str) -> str:
    """Проста евристика визначення мови поста: «uk» або «ru» за унікальними літерами.

    У тестовій вибірці мову не вказано, тому її визначаємо самі. Якість евристики перевіряється
    на навчальній вибірці, де мову відомо (див. ноутбук).
    """
    uk, ru = len(_UK.findall(text)), len(_RU.findall(text))
    return "uk" if uk >= ru else "ru"


@dataclass
class UNLPData:
    train: pd.DataFrame      # id, content, lang, manipulative, techniques (список)
    test: pd.DataFrame       # id, content, lang (визначена евристикою), usage (Public / Private)
    y_train: np.ndarray      # матриця міток 0/1 розміром [n_train, 10]
    y_test: np.ndarray       # матриця міток 0/1 розміром [n_test, 10]


def _to_multihot(techs, names=TECHNIQUES) -> np.ndarray:
    techs = [] if techs is None else list(techs)
    return np.array([1 if t in techs else 0 for t in names], dtype=np.int8)


def load() -> UNLPData:
    """Завантажує навчальну й тестову вибірки разом із правильними відповідями для тесту."""
    download()
    base = UNLP_DIR / "techniques_classification"
    train = pd.read_parquet(base / "train.parquet")
    train["techniques"] = train["techniques"].apply(lambda x: [] if x is None else list(x))
    y_train = np.stack(train["techniques"].apply(_to_multihot).to_list())

    test = pd.read_csv(base / "test.csv")
    sol = pd.read_csv(base / "solution.csv")
    test = test.merge(sol, on="id", how="left")
    y_test = test[TECHNIQUES].to_numpy(dtype=np.int8)
    test = test[["id", "content", "Usage"]].rename(columns={"Usage": "usage"})
    test["lang"] = test["content"].apply(guess_lang)
    return UNLPData(train=train, test=test, y_train=y_train, y_test=y_test)

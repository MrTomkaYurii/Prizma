"""Пакує код, потрібний для навчання XLM-R у хмарі (Kaggle), в один zip-архів.

    python scripts/make_kaggle_bundle.py   →   C:\\prizma\\kaggle\\prizma_code.zip

В архів потрапляє лише код (src/, скрипт навчання, pyproject.toml): без даних, ключів, звітів і тексту диплома.
Дані UNLP 2025 ноутбук Kaggle завантажить сам. Покрокова інструкція: docs/guides/10_kaggle_training.md
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from prizma.config import PRIZMA_HOME  # noqa: E402

OUT = PRIZMA_HOME / "kaggle" / "prizma_code.zip"
files = [p for p in (ROOT / "src").rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]
files += [ROOT / "scripts" / "train_text_techniques.py", ROOT / "pyproject.toml"]

OUT.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for p in files:
        z.write(p, Path("prizma_code") / p.relative_to(ROOT))
print(f"Архів: {OUT} ({len(files)} файлів, {OUT.stat().st_size / 1024:.0f} КБ)")

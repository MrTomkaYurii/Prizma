r"""Запуск сервісу моделей ПРИЗМИ (FastAPI на http://127.0.0.1:8077): аналіз тексту + живий конвеєр Telegram
+ цикл сайтів і фактчекерів (RSS кожні --web-every с; 0 — вимкнено).

    C:\prizma\.venv\Scripts\python.exe research/08_app/run_service.py [--no-collect] [--interval 300] [--web-every 1800]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from prizma.service.app import main  # noqa: E402

if __name__ == "__main__":
    main()

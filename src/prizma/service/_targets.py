"""Архітектура класифікатора політичного шару — та сама, що в research/07_political_layer/train_targets.py
(імпортуємо звідти, щоб не дублювати код моделі й не розійтися з навчанням)."""
import sys
from pathlib import Path

_R = Path(__file__).resolve().parents[3] / "research" / "07_political_layer"
if str(_R) not in sys.path:
    sys.path.insert(0, str(_R))

from train_targets import TargetModel, predict  # noqa: E402,F401

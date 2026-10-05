"""Калібрування ймовірностей і підбір порогів рішення для кожної техніки.

Чому це важливо (розділ 1, підрозділ 1.4): усі три найкращі команди UNLP 2025 підбирали окремий поріг
для кожного класу. Калібрування ж потрібне, щоб імовірності можна було коректно агрегувати в індекс
джерела (розділ 2, формула калібрування).
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.metrics import f1_score


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-z))


# ---------------- Температурне масштабування ----------------
def fit_temperature(logits: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Підбирає окрему температуру T_j для кожної техніки, мінімізуючи логарифмічну функцію втрат.

    Повертає масив T розміром [n_classes]. T > 1 «пом'якшує» надто впевнені прогнози, T < 1 — навпаки.
    Порядок прогнозів не змінюється, тому ROC-AUC залишається тим самим.
    """
    temps = np.ones(logits.shape[1])
    for j in range(logits.shape[1]):
        z, t = logits[:, j], y[:, j]

        def nll(log_t: float) -> float:
            p = np.clip(sigmoid(z / np.exp(log_t)), 1e-7, 1 - 1e-7)
            return -np.mean(t * np.log(p) + (1 - t) * np.log(1 - p))

        res = minimize_scalar(nll, bounds=(-3, 3), method="bounded")
        temps[j] = float(np.exp(res.x))
    return temps


def apply_temperature(logits: np.ndarray, temps: np.ndarray) -> np.ndarray:
    """Калібровані ймовірності: σ(z / T)."""
    return sigmoid(logits / temps[None, :])


# ---------------- Масштабування Платта (масштаб + зсув) ----------------
def fit_platt(logits: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Підбирає для кожної техніки параметри (a_j, b_j) калібрування σ(a·z + b) за мінімумом лог-втрат.

    Узагальнення температурного масштабування (a = 1/T) зі зсувом b. Зсув потрібен, коли модель
    систематично завищує або занижує ймовірності — наприклад, через зважування класів під час навчання.
    Повертає масив розміром [n_classes, 2]. При a > 0 порядок прогнозів не змінюється (ROC-AUC той самий).
    """
    from scipy.optimize import minimize

    params = np.zeros((logits.shape[1], 2))
    for j in range(logits.shape[1]):
        z, t = logits[:, j], y[:, j]

        def nll(w):
            p = np.clip(sigmoid(np.exp(w[0]) * z + w[1]), 1e-7, 1 - 1e-7)
            return -np.mean(t * np.log(p) + (1 - t) * np.log(1 - p))

        w = minimize(nll, x0=np.array([0.0, 0.0]), method="L-BFGS-B").x
        params[j] = [np.exp(w[0]), w[1]]
    return params


def apply_platt(logits: np.ndarray, params: np.ndarray) -> np.ndarray:
    """Калібровані ймовірності: σ(a_j · z + b_j)."""
    return sigmoid(logits * params[None, :, 0] + params[None, :, 1])


# ---------------- Пороги рішення ----------------
GRID = np.round(np.arange(0.05, 0.951, 0.01), 2)


def tune_thresholds(y: np.ndarray, probs: np.ndarray, grid: np.ndarray = GRID) -> np.ndarray:
    """Для кожної техніки окремо обирає поріг, що максимізує F1 на OOF-прогнозах.

    OOF (out-of-fold) — прогнози, отримані моделями, які цей приклад «не бачили» під час навчання,
    тому підбір порогів на них не призводить до перенавчання на тесті.
    """
    th = np.full(y.shape[1], 0.5)
    for j in range(y.shape[1]):
        scores = [f1_score(y[:, j], probs[:, j] >= g, zero_division=0) for g in grid]
        th[j] = grid[int(np.argmax(scores))]
    return th


def threshold_curves(y: np.ndarray, probs: np.ndarray, grid: np.ndarray = GRID) -> np.ndarray:
    """F1 кожної техніки залежно від порогу: масив [n_classes, len(grid)] (для графіка)."""
    return np.array([[f1_score(y[:, j], probs[:, j] >= g, zero_division=0) for g in grid]
                     for j in range(y.shape[1])])


def predict(probs: np.ndarray, thresholds: np.ndarray | float) -> np.ndarray:
    th = np.asarray(thresholds)
    return (probs >= (th[None, :] if th.ndim else th)).astype(np.int8)

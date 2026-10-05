"""Метрики якості багатоміткової класифікації та калібрування.

Основна метрика змагання UNLP 2025 — macro-F1: F1 рахується окремо для кожної з 10 технік, а потім
усереднюється. Тому рідкісні техніки важать стільки ж, скільки й часті.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score

from prizma.data.unlp import TECHNIQUES, TECH_UK


def macro_f1(y: np.ndarray, y_hat: np.ndarray) -> float:
    return float(f1_score(y, y_hat, average="macro", zero_division=0))


def micro_f1(y: np.ndarray, y_hat: np.ndarray) -> float:
    return float(f1_score(y, y_hat, average="micro", zero_division=0))


def per_class_report(y: np.ndarray, y_hat: np.ndarray) -> pd.DataFrame:
    """Точність (precision), повнота (recall), F1 і кількість прикладів для кожної техніки."""
    rows = []
    for j, t in enumerate(TECHNIQUES):
        rows.append({
            "техніка": TECH_UK[t],
            "code": t,
            "precision": precision_score(y[:, j], y_hat[:, j], zero_division=0),
            "recall": recall_score(y[:, j], y_hat[:, j], zero_division=0),
            "F1": f1_score(y[:, j], y_hat[:, j], zero_division=0),
            "прикладів": int(y[:, j].sum()),
        })
    return pd.DataFrame(rows)


def bootstrap_ci(y: np.ndarray, y_hat: np.ndarray, metric=macro_f1, n_boot: int = 1000,
                 alpha: float = 0.10, seed: int = 2026) -> tuple[float, float, float]:
    """Бутстреп-оцінка метрики: (значення, нижня межа, верхня межа) для інтервалу 1 − alpha."""
    rng = np.random.default_rng(seed)
    n = len(y)
    vals = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, n, n)
        vals[b] = metric(y[idx], y_hat[idx])
    return metric(y, y_hat), float(np.quantile(vals, alpha / 2)), float(np.quantile(vals, 1 - alpha / 2))


def paired_bootstrap(y: np.ndarray, a: np.ndarray, b: np.ndarray, metric=macro_f1, n_boot: int = 1000,
                     seed: int = 2026) -> dict:
    """Парний бутстреп для порівняння двох моделей на тих самих прикладах.

    Повертає різницю метрик (b − a), її 90 % інтервал і частку повторів, де b не краща за a
    (наближене одностороннє p-значення).
    """
    rng = np.random.default_rng(seed)
    n = len(y)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, n, n)
        diffs[i] = metric(y[idx], b[idx]) - metric(y[idx], a[idx])
    return {"diff": metric(y, b) - metric(y, a), "lo": float(np.quantile(diffs, 0.05)),
            "hi": float(np.quantile(diffs, 0.95)), "p": float((diffs <= 0).mean())}


def ece(probs: np.ndarray, y: np.ndarray, n_bins: int = 10) -> float:
    """Expected Calibration Error: наскільки передбачені ймовірності відповідають реальним частотам.

    Усі пари (пост, техніка) розглядаються разом. 0 — ідеальне калібрування.
    """
    p, t = probs.ravel(), y.ravel()
    bins = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, bins) - 1, 0, n_bins - 1)
    total = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.any():
            total += m.mean() * abs(p[m].mean() - t[m].mean())
    return float(total)


def reliability_curve(probs: np.ndarray, y: np.ndarray, n_bins: int = 10) -> pd.DataFrame:
    """Дані для діаграми надійності: середня передбачена ймовірність vs реальна частка в кожному інтервалі."""
    p, t = probs.ravel(), y.ravel()
    bins = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, bins) - 1, 0, n_bins - 1)
    rows = []
    for b in range(n_bins):
        m = idx == b
        if m.any():
            rows.append({"bin": b, "mean_pred": p[m].mean(), "frac_pos": t[m].mean(), "count": int(m.sum())})
    return pd.DataFrame(rows)

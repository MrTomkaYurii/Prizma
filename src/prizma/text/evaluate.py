"""Єдиний протокол оцінювання моделі модуля 1 (однаковий для базової моделі й XLM-R).

Кроки:
  1) калібрування — параметри масштабування Платта σ(a·z + b) для кожної техніки підбираються на OOF-логітах
     навчальної вибірки (для порівняння рахується й температурне масштабування σ(z / T));
  2) пороги — для кожної техніки підбираються на тих самих OOF-прогнозах;
  3) тест — калібрування й пороги застосовуються до офіційної тестової вибірки UNLP 2025
     (окремо Public і Private, як на Kaggle), рахуються macro-F1, бутстреп-інтервали, метрики за мовами.
Тестові мітки в жодному кроці налаштування не використовуються.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from prizma.text import metrics as M
from prizma.text import postprocess as pp


@dataclass
class EvalResult:
    name: str
    temps: np.ndarray        # температури (для порівняння)
    calib: np.ndarray        # параметри Платта [n_classes, 2]: (a, b)
    thresholds: np.ndarray
    oof_probs: np.ndarray
    test_probs: np.ndarray
    test_pred: np.ndarray
    summary: dict = field(default_factory=dict)
    per_class: pd.DataFrame | None = None


def evaluate(name: str, oof_logits: np.ndarray, test_logits: np.ndarray, y_train: np.ndarray,
             y_test: np.ndarray, test_usage: pd.Series, test_lang: pd.Series) -> EvalResult:
    mask = ~np.isnan(oof_logits).any(1)  # якщо навчено не всі фолди — використовуємо наявні
    temps = pp.fit_temperature(oof_logits[mask], y_train[mask])      # для порівняння
    calib = pp.fit_platt(oof_logits[mask], y_train[mask])            # основний метод
    oof_p = pp.apply_platt(oof_logits, calib)
    th = pp.tune_thresholds(y_train[mask], oof_p[mask])
    te_p = pp.apply_platt(test_logits, calib)
    te_pred = pp.predict(te_p, th)

    priv = (test_usage == "Private").to_numpy()
    pub = ~priv
    s = {
        "oof_macro_f1@0.5": M.macro_f1(y_train[mask], pp.sigmoid(oof_logits[mask]) >= 0.5),
        "oof_macro_f1_tuned": M.macro_f1(y_train[mask], pp.predict(oof_p[mask], th)),
        "ece_raw": M.ece(pp.sigmoid(oof_logits[mask]), y_train[mask]),
        "ece_temperature": M.ece(pp.apply_temperature(oof_logits[mask], temps), y_train[mask]),
        "ece_calibrated": M.ece(oof_p[mask], y_train[mask]),
        "test_ece_raw": M.ece(pp.sigmoid(test_logits), y_test),
        "test_ece_calibrated": M.ece(te_p, y_test),
        "test_private_macro_f1": M.macro_f1(y_test[priv], te_pred[priv]),
        "test_public_macro_f1": M.macro_f1(y_test[pub], te_pred[pub]),
        "test_all_macro_f1": M.macro_f1(y_test, te_pred),
        "test_all_micro_f1": M.micro_f1(y_test, te_pred),
    }
    v, lo, hi = M.bootstrap_ci(y_test[priv], te_pred[priv])
    s.update({"test_private_ci_lo": lo, "test_private_ci_hi": hi})
    for lang in ("uk", "ru"):
        m = (test_lang == lang).to_numpy()
        s[f"test_{lang}_macro_f1"] = M.macro_f1(y_test[m], te_pred[m])
        s[f"test_{lang}_n"] = int(m.sum())
    return EvalResult(name, temps, calib, th, oof_p, te_p, te_pred, s, M.per_class_report(y_test, te_pred))


def _weight_grid(n: int, step: float):
    """Усі набори з n невід'ємних ваг із кроком step, що в сумі дають 1 (симплекс)."""
    k = round(1 / step)

    def rec(left, parts):
        if parts == 1:
            yield (left,)
            return
        for i in range(left + 1):
            for rest in rec(left - i, parts - 1):
                yield (i,) + rest
    for c in rec(k, n):
        yield tuple(round(x * step, 2) for x in c)


def blend(parts: list[tuple[np.ndarray, np.ndarray]], y_train: np.ndarray, step: float = 0.1):
    """Ансамбль моделей: зважене середнє їхніх відкаліброваних (Платт) імовірностей.

    parts — [(oof_logits, test_logits), ...] для 2 і більше моделей. Ваги (сума 1, крок step) підбираються
    за OOF macro-F1 (з порогами); тестові мітки не використовуються. Повертає логіти суміші
    (OOF і тест — далі їх оцінює той самий `evaluate`), обрані ваги (кортеж у порядку parts)
    і таблицю «ваги → OOF macro-F1».
    """
    probs = []
    for oof, test in parts:
        c = pp.fit_platt(oof, y_train)
        probs.append((pp.apply_platt(oof, c), pp.apply_platt(test, c)))
    rows = []
    for w in _weight_grid(len(parts), step):
        o = sum(wi * p[0] for wi, p in zip(w, probs))
        rows.append((*w, M.macro_f1(y_train, pp.predict(o, pp.tune_thresholds(y_train, o)))))
    cols = [f"w{i + 1}" for i in range(len(parts))]
    table = pd.DataFrame(rows, columns=cols + ["oof_macro_f1_tuned"])
    w = tuple(float(x) for x in table.loc[table["oof_macro_f1_tuned"].idxmax(), cols])

    def logit(p):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return np.log(p / (1 - p))
    mix = lambda i: sum(wi * p[i] for wi, p in zip(w, probs))
    return logit(mix(0)), logit(mix(1)), w, table

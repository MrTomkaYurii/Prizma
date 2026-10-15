"""Готовий до використання класифікатор технік маніпуляції (для обробки нових постів системою).

Об'єднує все, що отримано в модулі 1: векторизатори TF-IDF і логістичну регресію, навчені на всій
навчальній вибірці UNLP 2025, параметри калібрування Платта та пороги для кожної техніки
(підібрані на OOF-прогнозах). Зберігається у PRIZMA_HOME/models/m1_text/baseline_tfidf/predictor.joblib.

Використовується в ноутбуках 02–05 (пілот, CPU). Основна модель для постів — Gemma 2-2B + LoRA з перекладами
(prizma.text.infer, research/04_index_sqi/score_posts.py); для застосунку — сервіс з нею (план).
"""
from __future__ import annotations

from dataclasses import dataclass

import joblib
import numpy as np
from scipy.sparse import hstack

from prizma.config import MODELS_DIR, REPORTS_DIR
from prizma.data.unlp import TECHNIQUES
from prizma.text import postprocess as pp

PATH = MODELS_DIR / "m1_text" / "baseline_tfidf" / "predictor.joblib"


@dataclass
class TechniquePredictor:
    char: object
    word: object
    clf: object
    calib: np.ndarray       # [10, 2] — параметри Платта (a, b)
    thresholds: np.ndarray  # [10]
    name: str = "TF-IDF + LR"
    techniques: tuple = tuple(TECHNIQUES)

    def logits(self, texts) -> np.ndarray:
        X = hstack([self.char.transform(texts), self.word.transform(texts)]).tocsr()
        return self.clf.decision_function(X)

    def predict_proba(self, texts) -> np.ndarray:
        """Калібровані ймовірності кожної з 10 технік: масив [n_texts, 10]."""
        return pp.apply_platt(self.logits(list(texts)), self.calib)

    def predict(self, texts) -> np.ndarray:
        return pp.predict(self.predict_proba(texts), self.thresholds)

    def save(self, path=PATH):
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path=PATH) -> "TechniquePredictor":
        return joblib.load(path)


def build_baseline_predictor(C: float = 4.0) -> TechniquePredictor:
    """Навчає фінальну базову модель на всіх навчальних даних і бере калібрування/пороги з OOF-прогнозів."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.multiclass import OneVsRestClassifier

    from prizma.data import unlp
    from prizma.text import baseline, evaluate as E

    d = unlp.load()
    cache = REPORTS_DIR / "m1_text" / "baseline_tfidf" / "logits.npz"
    if cache.exists():
        z = np.load(cache); oof, test = z["oof"], z["test"]
    else:
        r = baseline.run(d.train["content"], d.y_train, d.test["content"], C=C); oof, test = r.oof_logits, r.test_logits
    res = E.evaluate("TF-IDF + LR", oof, test, d.y_train, d.y_test, d.test["usage"], d.test["lang"])
    char, word = baseline._vectorizers()
    texts = list(d.train["content"])
    X = hstack([char.fit_transform(texts), word.fit_transform(texts)]).tocsr()
    clf = OneVsRestClassifier(LogisticRegression(C=C, class_weight="balanced", max_iter=2000, solver="liblinear")).fit(X, d.y_train)
    return TechniquePredictor(char, word, clf, res.calib, res.thresholds)


def load_or_build() -> TechniquePredictor:
    if PATH.exists():
        return TechniquePredictor.load()
    p = build_baseline_predictor(); p.save()
    return p

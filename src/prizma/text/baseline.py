"""Базова (класична) модель: TF-IDF + логістична регресія.

Навіщо базова модель, якщо основною буде нейромережа XLM-R:
  1) вона навчається за секунди без відеокарти, тож дає реальні цифри одразу;
  2) у науковій роботі будь-який складний метод має порівнюватися з простим — інакше незрозуміло,
     чи виправдана його складність (експеримент E1).

Текст перетворюється на вектор частот символьних n-грам (2–5 символів) і слів (1–2 слова) з вагами TF-IDF.
Символьні n-грами добре працюють для української й російської з їхньою багатою морфологією.
Для кожної з 10 технік навчається окремий логістичний класифікатор («один проти всіх»).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from iterstrat.ml_stratifiers import MultilabelStratifiedKFold
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier


@dataclass
class BaselineResult:
    oof_logits: np.ndarray   # прогнози для навчальної вибірки, отримані крос-валідацією
    test_logits: np.ndarray  # прогнози для тесту моделлю, навченою на всіх навчальних даних
    folds: np.ndarray        # номер фолду для кожного навчального прикладу


def _vectorizers():
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, max_features=300_000,
                           sublinear_tf=True, lowercase=True)
    word = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, max_features=100_000,
                           sublinear_tf=True, lowercase=True, token_pattern=r"(?u)\b\w\w+\b")
    return char, word


def _fit_predict(train_texts, y, pred_texts_list, C: float):
    char, word = _vectorizers()
    X = hstack([char.fit_transform(train_texts), word.fit_transform(train_texts)]).tocsr()
    clf = OneVsRestClassifier(LogisticRegression(C=C, class_weight="balanced", max_iter=2000, solver="liblinear"))
    clf.fit(X, y)
    outs = []
    for texts in pred_texts_list:
        Xp = hstack([char.transform(texts), word.transform(texts)]).tocsr()
        outs.append(clf.decision_function(Xp))  # логіти (лог-шанси)
    return outs


def make_folds(y: np.ndarray, n_splits: int = 5, seed: int = 2026) -> np.ndarray:
    """Багатоміткова стратифікація: у кожному фолді частки всіх 10 технік приблизно однакові."""
    folds = np.zeros(len(y), dtype=int)
    mskf = MultilabelStratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    for k, (_, va) in enumerate(mskf.split(np.zeros(len(y)), y)):
        folds[va] = k
    return folds


def run(train_texts, y, test_texts, n_splits: int = 5, C: float = 4.0, seed: int = 2026) -> BaselineResult:
    train_texts, test_texts = list(train_texts), list(test_texts)
    folds = make_folds(y, n_splits, seed)
    oof = np.zeros(y.shape, dtype=float)
    for k in range(n_splits):
        tr, va = folds != k, folds == k
        (oof[va],) = _fit_predict([train_texts[i] for i in np.where(tr)[0]], y[tr],
                                  [[train_texts[i] for i in np.where(va)[0]]], C)
    (test_logits,) = _fit_predict(train_texts, y, [test_texts], C)
    return BaselineResult(oof_logits=oof, test_logits=test_logits, folds=folds)

"""SQI-E: індекс якості джерела з поправкою на подію (ядро роботи, thesis/00_notes/05_core_contribution.md, розд. 3.2).

Ідея. Сирий SQI агрегує сигнал поста x (k1 — відкалібрована максимальна ймовірність техніки), але x залежить не лише
від поведінки джерела, а й від події: новини про обстріли закономірно «страшніші», ніж про субсидії. Тому для кожного
поста порівнюємо його з ІНШИМИ джерелами на тій самій події:

    μ_e,-s  — середній x постів події e від усіх джерел, крім s (джерело не порівнюється із собою);
    μ*      — згладжене: (n·μ_e,-s + k·m) / (n + k), де n — кількість постів інших джерел у події, m — середнє корпусу
              (подія, яку висвітлило лише одне джерело, отримує μ* = m — тобто без поправки);
    r       = x − μ*                — надлишкова маніпулятивність поста відносно інших джерел на події;
    x_adj   = clip(m + r, 0, 1)     — «яким був би пост на середній події»; йде в ту саму модель SQI (τ, n0, інтервали).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def excess_signal(df: pd.DataFrame, x: str = "k1", event: str = "event", source: str = "channel", k: float = 3.0) -> pd.DataFrame:
    """Додає до таблиці постів колонки mu_other (очікуваний рівень події без власного джерела), n_other, r, x_adj."""
    d = df.copy()
    m = float(d[x].mean())
    e_sum = d.groupby(event)[x].transform("sum")
    e_cnt = d.groupby(event)[x].transform("count")
    es_sum = d.groupby([event, source])[x].transform("sum")
    es_cnt = d.groupby([event, source])[x].transform("count")
    n_other = (e_cnt - es_cnt).astype(float)
    mu_other = np.where(n_other > 0, (e_sum - es_sum) / n_other.replace(0, np.nan), m)
    d["n_other"] = n_other
    d["mu_other"] = (n_other * np.nan_to_num(mu_other, nan=m) + k * m) / (n_other + k)
    d["r"] = d[x] - d["mu_other"]
    d["x_adj"] = np.clip(m + d["r"], 0.0, 1.0)
    return d


def excess_signal_lang_balanced(df: pd.DataFrame, x: str = "k1", event: str = "event", source: str = "channel",
                                lang: str = "lang", k: float = 3.0) -> pd.DataFrame:
    """Мовно-збалансований варіант: очікуваний рівень події = середнє рівнів, порахованих окремо серед ІНШИХ джерел
    кожної мови (uk, ru), з рівними вагами мов.

    Навіщо (виявлено 14.10.2026 на events_v2): лише 25 % багатоджерельних подій містять пости обома мовами; канали
    з переліків (97 % рос.) ділять події здебільшого з іншими рос.-мовними каналами, тож наївне μ_e,-s формують такі
    самі джерела — поправка частково «відбілює» пропаганду. Еталонні мітки (ІМІ, переліки) НЕ використовуються як
    опорна група — інакше валідація за ними стала б замкненим колом.
    """
    d = df.copy()
    m = float(d[x].mean())
    parts, weights = [], []
    langs = sorted(d[lang].dropna().unique())
    for lg in langs:
        is_l = (d[lang] == lg).astype(float)
        xs = d[x] * is_l
        e_sum = xs.groupby(d[event]).transform("sum")
        e_cnt = is_l.groupby(d[event]).transform("sum")
        es_sum = xs.groupby([d[event], d[source]]).transform("sum")
        es_cnt = is_l.groupby([d[event], d[source]]).transform("sum")
        n = e_cnt - es_cnt  # пости ІНШИХ джерел цією мовою
        mu = np.where(n > 0, (e_sum - es_sum) / n.replace(0, np.nan), np.nan)
        parts.append(pd.Series(mu, index=d.index)); weights.append(n)
    # однакові ключі-мови для обох таблиць: інакше pandas не зіставить стовпці (баг 14.10: n_eff = 0 → поправка вимикалась)
    P = pd.concat(parts, axis=1, keys=langs)
    N = pd.concat([w.rename(None) for w in weights], axis=1, keys=langs)
    has = P.notna()
    mu_bal = P.mean(axis=1, skipna=True)                   # рівні ваги мов, наявних у події
    n_eff = N.where(has).min(axis=1).fillna(0) * has.sum(axis=1)  # обмежене найменш представленою мовою
    d["n_other"] = N.sum(axis=1)
    d["n_langs_other"] = has.sum(axis=1)
    d["mu_other"] = (n_eff * mu_bal.fillna(m) + k * m) / (n_eff + k)
    d["r"] = d[x] - d["mu_other"]
    d["x_adj"] = np.clip(m + d["r"], 0.0, 1.0)
    return d


def event_exposure(d: pd.DataFrame, source: str = "channel") -> pd.Series:
    """«Вага тематики» джерела: середній очікуваний рівень маніпулятивності подій, які воно висвітлює (μ*)."""
    return d.groupby(source)["mu_other"].mean()

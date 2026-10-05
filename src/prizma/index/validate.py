"""Валідація індексу SQI щодо зовнішнього еталону з контролем мови (експерименти E5–E7)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import kendalltau
from sklearn.metrics import roc_auc_score


def auc_reference(sq: pd.DataFrame, score: str = "SQI") -> float:
    """ROC-AUC розрізнення «низька якість» (переліки) vs «висока» (білий список) за індексом.

    Нижчий SQI = гірша якість, тому для AUC використовуємо −SQI як «оцінку ризику».
    """
    d = sq[sq["ref_label"].isin(["high", "low"])]
    if d["ref_label"].nunique() < 2:
        return float("nan")
    return float(roc_auc_score((d["ref_label"] == "low").astype(int), -d[score]))


def group_effect_language_controlled(posts: pd.DataFrame, y: str = "k1", n_boot: int = 2000, seed: int = 2026) -> dict:
    """Лінійна модель на рівні постів: y ~ 1 + [група: переліки] + [група: без мітки] + [мова: рос.].

    Коефіцієнт «переліки» — різниця середнього сигналу між каналами з переліків і білого списку
    ЗА ОДНАКОВОЇ МОВИ. Інтервал — кластерний бутстреп за каналами (пости одного каналу залежні).
    """
    d = posts[posts["grp"].notna()].copy()
    X_cols = ["const", "official_list", "unlabeled", "ru"]

    def design(z):
        return np.column_stack([np.ones(len(z)), (z["grp"] == "official_list").astype(float),
                                (z["grp"] == "unlabeled").astype(float), (z["lang"] == "ru").astype(float)])

    def fit(z):
        coef, *_ = np.linalg.lstsq(design(z), z[y].to_numpy(float), rcond=None)
        return coef

    base = fit(d)
    chans = d["channel"].unique()
    by_ch = {c: d[d["channel"] == c] for c in chans}
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        sample = rng.choice(chans, len(chans), replace=True)
        z = pd.concat([by_ch[c] for c in sample], ignore_index=True)
        if z["grp"].nunique() < 3 or z["lang"].nunique() < 2:
            continue
        boots.append(fit(z))
    B = np.array(boots)
    res = {}
    for i, n in enumerate(X_cols):
        res[n] = {"coef": float(base[i]), "lo": float(np.quantile(B[:, i], 0.05)), "hi": float(np.quantile(B[:, i], 0.95))}
    res["n_boot_ok"] = len(B)
    return res


def ranking_stability(ref: pd.Series, other: pd.Series) -> float:
    """Рангова кореляція Кендалла між двома рейтингами тих самих джерел."""
    common = ref.index.intersection(other.index)
    return float(kendalltau(ref.loc[common], other.loc[common]).statistic)

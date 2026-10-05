"""Обчислення інтегрального індексу якості джерела SQI — реалізація формальної моделі розділу 2.1.

Відповідність формулам розділу 2 (номери — як у документі «Розділ_2_Проєктування»):
  * калібровані сигнали x̃_k(p)            — вже обчислені модулем 1 (масштабування Платта);
  * сигнал k1 = max_j v_j · p̃_j(p)         — функція signal_k1;
  * вага поста ω_i = π(p_i) · exp(−λ(t − t_i)), λ = ln 2 / τ   — функція post_weights;
  * суми S_k, W_k і згладжена оцінка r̂_k = (α + S) / (α + β + W)  — функція source_scores;
  * апріорні α, β методом моментів           — функція fit_prior (загальний випадок n0 = σ²_w / τ²);
  * SQI = 100 · (1 − Σ_k w_k r̂_k)           — функція source_scores (для одного компонента w = 1);
  * ефективний обсяг вибірки Кіша n_eff і довірчі інтервали (аналітичний — бета-розподіл; бутстреп).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist


@dataclass
class SQIParams:
    tau_days: float = 30.0       # період напіврозпаду ваги поста
    n_min: float = 20.0          # мінімальний ефективний обсяг вибірки для рейтингових порівнянь
    w_min_prior: float = 20.0    # джерела з W ≥ цього значення використовуються для оцінки апріорі
    n0_bounds: tuple = (0.1, 200.0)  # межі для кількості «псевдоспостережень» α + β
    ci_level: float = 0.90
    n_boot: int = 1000
    seed: int = 2026


def signal_k1(probs: np.ndarray, harm_weights: np.ndarray | None = None) -> np.ndarray:
    """k1(p) = max_j v_j · p̃_j(p). Без ваг шкідливості (v_j = 1) — просто найбільша ймовірність техніки."""
    v = np.ones(probs.shape[1]) if harm_weights is None else np.asarray(harm_weights, float)
    return (probs * v[None, :]).max(1)


def post_weights(dates: pd.Series, t_ref: pd.Timestamp, tau_days: float, relevance=None) -> np.ndarray:
    """ω_i = π(p_i) · exp(−λ (t_ref − t_i)), де λ = ln 2 / τ (вік у добах)."""
    age = (t_ref - dates).dt.total_seconds().to_numpy() / 86400.0
    w = np.exp(-np.log(2) / tau_days * np.clip(age, 0, None))
    return w if relevance is None else w * np.asarray(relevance, float)


def fit_prior(naive_means: np.ndarray, bounds=(0.1, 200.0), within_var: float | None = None,
              counts: np.ndarray | None = None) -> tuple[float, float, float, float]:
    """Апріорні параметри (α, β) методом моментів. Повертає (α, β, m, n0), де n0 = α + β.

    Загальний випадок (неперервний сигнал x ∈ [0, 1]):   n0 = σ²_w / τ²,
        σ²_w — об'єднана дисперсія сигналу всередині джерел, τ² = Var(середніх джерел) − mean(σ²_w / n_s)
        — дисперсія «справжніх» рівнів ризику між джерелами (за вирахуванням шуму вибірки).
    Частковий випадок (бінарний сигнал, σ²_w = m(1 − m), розділ 2):  n0 = m(1 − m) / d − 1.
    Для неперервного сигналу бінарна формула завищує n0 (надмірне згладжування) — це перевірено
    експериментально в ітерації 3 на реальних каналах.
    """
    m = float(np.mean(naive_means))
    d = float(np.var(naive_means, ddof=1)) if len(naive_means) > 1 else 0.0
    if within_var is None:  # бінарний варіант
        n0 = m * (1 - m) / d - 1 if d > 0 else bounds[1]
    else:
        tau2 = d - float(np.mean(within_var / counts)) if counts is not None else d
        n0 = within_var / tau2 if tau2 > 0 else bounds[1]
    n0 = float(np.clip(n0, *bounds))
    return m * n0, (1 - m) * n0, m, n0


def _scores_one(x: np.ndarray, w: np.ndarray, a: float, b: float):
    S, W = float(np.sum(w * x)), float(np.sum(w))
    r = (a + S) / (a + b + W)
    n_eff = W ** 2 / float(np.sum(w ** 2)) if W > 0 else 0.0
    return S, W, r, n_eff


def matched_beta_ci(r: float, W: float, n0: float, within_var: float, q: float) -> tuple[float, float]:
    """Аналітичний інтервал для r̂: бета-розподіл із середнім r̂ і дисперсією σ²_w / (n0 + W).

    Якщо свіжих даних багато (W ≫ n0), інтервал визначається розкидом сигналу в каналі; якщо мало (W → 0),
    дисперсія наближається до σ²_w / n0 = τ², тобто до розкиду рівнів ризику між каналами — інтервал
    автоматично враховує невизначеність апріорі.
    """
    var = within_var / (n0 + W)
    conc = max(r * (1 - r) / var - 1, 2.0)
    return tuple(beta_dist.ppf([q, 1 - q], r * conc, (1 - r) * conc))


def source_scores(df: pd.DataFrame, signal: str = "k1", params: SQIParams = SQIParams(),
                  prior: tuple | None = None, t_ref: pd.Timestamp | None = None,
                  relevance: str | None = None, bootstrap: bool = True, prior_method: str = "variance"
                  ) -> tuple[pd.DataFrame, dict]:
    """Обчислює SQI для кожного каналу.

    df: пости з полями channel, date (UTC), <signal> ∈ [0, 1], необов'язково <relevance>.
    prior_method: «variance» — загальний метод моментів для неперервних сигналів (основний);
                  «bernoulli» — формула для бінарних сигналів (для порівняння).
    Повертає таблицю каналів і словник з параметрами апріорі.
    """
    t_ref = t_ref or df["date"].max()
    df = df.assign(_w=post_weights(df["date"], t_ref, params.tau_days, df[relevance] if relevance else None))
    g = df.groupby("channel")
    naive = g.apply(lambda d: np.average(d[signal], weights=d["_w"]) if d["_w"].sum() > 0 else np.nan)
    Wsum = g["_w"].sum()
    n_s, v_s = g[signal].size(), g[signal].var(ddof=1)
    ok = n_s >= 2
    within_var = float((v_s[ok] * (n_s[ok] - 1)).sum() / (n_s[ok] - 1).sum())
    if prior is None:
        sel = (Wsum >= params.w_min_prior) & naive.notna()
        if prior_method == "variance":
            a, b, m, n0 = fit_prior(naive[sel].to_numpy(), params.n0_bounds, within_var, n_s[sel].to_numpy())
        else:
            a, b, m, n0 = fit_prior(naive[sel].to_numpy(), params.n0_bounds)
    else:
        a, b = prior; m, n0 = a / (a + b), a + b
    rng = np.random.default_rng(params.seed)
    q = (1 - params.ci_level) / 2
    rows = []
    for ch, d in g:
        x, w = d[signal].to_numpy(float), d["_w"].to_numpy(float)
        S, W, r, n_eff = _scores_one(x, w, a, b)
        lo_m, hi_m = matched_beta_ci(r, W, n0, within_var, q)       # основний аналітичний інтервал
        lo_b, hi_b = beta_dist.ppf([q, 1 - q], a + S, b + W - S)     # «бінарний» бета-інтервал (для порівняння)
        row = {"channel": ch, "posts": len(d), "W": W, "n_eff": n_eff, "naive_r": S / W if W > 0 else np.nan,
               "r_hat": r, "SQI": 100 * (1 - r),
               "SQI_ci_lo": 100 * (1 - hi_m), "SQI_ci_hi": 100 * (1 - lo_m),
               "SQI_lo_beta": 100 * (1 - hi_b), "SQI_hi_beta": 100 * (1 - lo_b),
               # Достатність даних: W — «ефективна кількість свіжих постів» (враховує і кількість, і давність);
               # обсяг Кіша n_eff враховує лише нерівномірність ваг і не помічає, що всі пости застарілі.
               "enough_data": W >= params.n_min}
        if bootstrap:
            idx = rng.integers(0, len(d), (params.n_boot, len(d)))
            Sb, Wb = (w[idx] * x[idx]).sum(1), w[idx].sum(1)
            rb = (a + Sb) / (a + b + Wb)
            row["SQI_lo"], row["SQI_hi"] = 100 * (1 - np.quantile(rb, 1 - q)), 100 * (1 - np.quantile(rb, q))
        rows.append(row)
    out = pd.DataFrame(rows).sort_values("SQI").reset_index(drop=True)
    return out, {"alpha": a, "beta": b, "m": m, "n0": n0, "within_var": within_var, "prior_method": prior_method,
                 "t_ref": str(t_ref), "tau_days": params.tau_days}


def technique_decomposition(df: pd.DataFrame, prob_cols: list[str], prior_n0: float = 10.0) -> pd.DataFrame:
    """Діагностичний розклад: згладжена частка кожної техніки в каналі (r̂_j) і її внесок Δ_j = 100 · r̂_j / J.

    Це варіант індексу з окремими компонентами за техніками (рівні ваги w_j = 1/J) — показує, ЧОМУ канал
    отримав свою оцінку. Основний індекс (формула з k1) не є адитивним за техніками через операцію максимуму.
    """
    J = len(prob_cols)
    pop = df[prob_cols].mean()
    rows = {}
    for ch, d in df.groupby("channel"):
        r = (pop * prior_n0 + d[prob_cols].sum()) / (prior_n0 + len(d))
        rows[ch] = 100 * r / J
    return pd.DataFrame(rows).T

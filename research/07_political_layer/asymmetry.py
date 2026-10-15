"""Індекс асиметрії каналу (сигнал k3) за виходами власного класифікатора мішеней і тону (target_scores).

Для каналу c і актора a (лише політичні пости, relevant_p ≥ 0,5) — «м'які» лічильники:
  n_ca   = Σ P(a — мішень) = Σ (1 − p_none),        neg_ca = Σ p_neg,
  частка негативу, згладжена до середнього корпусу μ_a з силою m:  s_ca = (neg_ca + m·μ_a) / (n_ca + m).
Варіанти k3 (основний — k3_sd, визначено до перевірки):
  k3_sd  — стандартне відхилення s_ca по акторах з n_ca ≥ 20 («наскільки по-різному канал ставиться до акторів»);
  k3_dev — середньоквадратичне відхилення профілю s_c· від профілю корпусу μ (лише актори з n_ca ≥ 20);
  k3_gap — |середнє(s_A1, s_A4) − s_A9| (влада й Сили оборони проти Росії; абсолютна величина — не напрям).
Перевірка: AUC «переліки СБУ/РНБО (low) vs білий список ІМІ (high)»; ефект групи з контролем мови
(канальна регресія k3 ~ 1 + переліки + частка рос., кластерний бутстреп каналів); додавання k3 до SQI-E.

Запуск:  python research/07_political_layer/asymmetry.py --run asymmetry_v2 --model targets_xlmr_claude_v1_fold0
(asymmetry_v1 — те саме без порівняння в межах рос. мови й без бутстрепу сирої різниці)
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from prizma.annotate.political import ACTORS  # noqa: E402
from prizma.config import PRIZMA_HOME  # noqa: E402

M_SMOOTH, N_MIN = 20.0, 20.0


def auc(d: pd.DataFrame, col: str) -> float:
    d = d[d.ref_label.isin(["low", "high"])]
    return float(roc_auc_score((d.ref_label == "low").astype(int), d[col]))


def boot_effect(d: pd.DataFrame, col: str, n_boot: int = 2000, seed: int = 2026) -> dict:
    """k3 ~ 1 + [переліки] + [частка рос.] на рівні каналів (лише low/high); бутстреп каналів у межах груп."""
    d = d[d.ref_label.isin(["low", "high"])].reset_index(drop=True)

    def fit(z):
        X = np.column_stack([np.ones(len(z)), (z.ref_label == "low").astype(float), z.share_ru.astype(float)])
        return np.linalg.lstsq(X, z[col].to_numpy(float), rcond=None)[0]

    base = fit(d)
    rng = np.random.default_rng(seed)
    lo_i, hi_i = np.where(d.ref_label == "low")[0], np.where(d.ref_label == "high")[0]
    B = []
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(lo_i, len(lo_i)), rng.choice(hi_i, len(hi_i))])
        z = d.iloc[idx]
        if z.share_ru.nunique() > 1:
            B.append(fit(z))
    B = np.array(B)
    raw = d[d.ref_label == "low"][col].mean() - d[d.ref_label == "high"][col].mean()
    R = []  # кластерний бутстреп сирої різниці (канали — кластери, перевибірка в межах груп)
    for _ in range(n_boot):
        R.append(d.iloc[rng.choice(lo_i, len(lo_i))][col].mean() - d.iloc[rng.choice(hi_i, len(hi_i))][col].mean())
    # Увага: у переліках усі канали рос.-мовні, у білому списку рос.-мовний лише один → регресійний контроль мови
    # майже не ідентифікований (інтервал нестійкий); головний мовний контроль — порівняння в межах рос. мови.
    ru = d[d.share_ru >= 0.5]
    ru_auc = (float(roc_auc_score((ru.ref_label == "low").astype(int), ru[col]))
              if ru.ref_label.nunique() == 2 else float("nan"))
    return {"raw_diff_low_minus_high": round(float(raw), 4),
            "raw_diff_ci90": [round(float(np.quantile(R, 0.05)), 4), round(float(np.quantile(R, 0.95)), 4)],
            "coef_official_lang_controlled": round(float(base[1]), 4),
            "coef_ci90_unstable": [round(float(np.quantile(B[:, 1], 0.05)), 4), round(float(np.quantile(B[:, 1], 0.95)), 4)],
            "coef_share_ru": round(float(base[2]), 4), "n_boot": len(B),
            "ru_only": {"n_low": int((ru.ref_label == "low").sum()), "n_high": int((ru.ref_label == "high").sum()),
                        "auc": round(ru_auc, 4), "high_channels": {r.channel: round(float(r[col]), 4)
                                                                   for _, r in ru[ru.ref_label == "high"].iterrows()},
                        "low_min": round(float(ru[ru.ref_label == "low"][col].min()), 4)}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--model", default="targets_xlmr_claude_v1_fold0")
    ap.add_argument("--sqi", default="reports/m3_sqi_e/sqi_e_v3_aug/sources.csv")
    a = ap.parse_args()
    out = REPO / "reports" / "m7_political" / a.run
    if out.exists():
        sys.exit(f"Запуск {a.run} уже існує — дайте нову назву.")

    con = sqlite3.connect(PRIZMA_HOME / "data" / "analysis.sqlite")
    S = pd.read_sql("SELECT * FROM target_scores WHERE model=?", con, params=(a.model,))
    con.close()
    pc = sqlite3.connect(PRIZMA_HOME / "data" / "telegram" / "posts.sqlite")
    ch = pd.read_sql("SELECT handle AS channel, grp, ref_label FROM channels", pc)
    pc.close()
    S["ru"] = (S.lang == "ru").astype(float)
    pol = S[S.relevant_p >= 0.5]

    # Мʼякі лічильники по каналу × актору
    agg = {"posts": ("msg_id", "size"), "share_ru": ("ru", "mean")}
    for ac in ACTORS:
        pol = pol.assign(**{f"{ac}_t": 1 - pol[f"{ac}_none"]})
        agg[f"{ac}_n"] = (f"{ac}_t", "sum"); agg[f"{ac}_negs"] = (f"{ac}_neg", "sum")
    C = pol.groupby("channel").agg(**agg).reset_index()
    tot = S.groupby("channel").agg(posts_all=("msg_id", "size"), share_ru_all=("ru", "mean")).reset_index()
    C = C.merge(tot, on="channel").merge(ch, on="channel", how="left")
    C["share_political"] = C.posts / C.posts_all
    mu = {ac: C[f"{ac}_negs"].sum() / C[f"{ac}_n"].sum() for ac in ACTORS}
    for ac in ACTORS:
        C[f"{ac}_s"] = (C[f"{ac}_negs"] + M_SMOOTH * mu[ac]) / (C[f"{ac}_n"] + M_SMOOTH)
    S_mat = C[[f"{ac}_s" for ac in ACTORS]].to_numpy()
    N_mat = C[[f"{ac}_n" for ac in ACTORS]].to_numpy()
    ok = N_mat >= N_MIN
    mu_v = np.array([mu[ac] for ac in ACTORS])
    C["actors_ok"] = ok.sum(1)
    C["k3_sd"] = [np.std(S_mat[i, ok[i]], ddof=1) if ok[i].sum() >= 3 else np.nan for i in range(len(C))]
    C["k3_dev"] = [np.sqrt(np.mean((S_mat[i, ok[i]] - mu_v[ok[i]]) ** 2)) if ok[i].sum() >= 3 else np.nan
                   for i in range(len(C))]
    C["k3_gap"] = (C[["A1_s", "A4_s"]].mean(1) - C["A9_s"]).abs()
    C["share_ru"] = C["share_ru_all"]  # мовний контроль — частка рос. постів каналу

    sq = pd.read_csv(REPO / a.sqi)[["channel", "SQI", "SQI_E"]]
    C = C.merge(sq, on="channel", how="left")
    out.mkdir(parents=True)
    keep = ["channel", "grp", "ref_label", "posts_all", "posts", "share_political", "share_ru", "actors_ok",
            "k3_sd", "k3_dev", "k3_gap", "SQI", "SQI_E"] + [f"{ac}_s" for ac in ACTORS] + [f"{ac}_n" for ac in ACTORS]
    C[keep].round(4).sort_values("k3_sd", ascending=False).to_csv(out / "channels.csv", index=False)

    res = {"run": a.run, "model": a.model, "m_smooth": M_SMOOTH, "n_min": N_MIN,
           "political_posts": int(len(pol)), "posts": int(len(S)), "corpus_neg_share": {k: round(v, 4) for k, v in mu.items()},
           "variants": {}}
    L = C[C.ref_label.isin(["low", "high"])].dropna(subset=["k3_sd", "SQI_E"])
    res["n_channels_low_high"] = {"low": int((L.ref_label == "low").sum()), "high": int((L.ref_label == "high").sum())}
    for col in ["k3_sd", "k3_dev", "k3_gap", "share_political"]:
        res["variants"][col] = {"auc": round(auc(L, col), 4), **boot_effect(L, col),
                                "mean_low": round(float(L[L.ref_label == "low"][col].mean()), 4),
                                "mean_high": round(float(L[L.ref_label == "high"][col].mean()), 4)}
    # Чи сама мова пояснює k3: AUC частки рос. постів
    res["auc_share_ru_only"] = round(auc(L, "share_ru"), 4)

    # Додавання k3 до SQI-E: (1) рівноважна сума z-оцінок без підгонки; (2) логістична регресія, leave-one-out
    y = (L.ref_label == "low").astype(int).to_numpy()
    z = lambda v: (v - v.mean()) / v.std(ddof=0)
    res["sqi_e"] = {"auc_sqi_e": round(float(roc_auc_score(y, -L.SQI_E)), 4)}
    for col in ["k3_sd", "k3_dev", "k3_gap"]:
        comb = z(-L.SQI_E.to_numpy()) + z(L[col].to_numpy())
        loo = np.zeros(len(L))
        X = np.column_stack([z(-L.SQI_E.to_numpy()), z(L[col].to_numpy())])
        for i in range(len(L)):
            m = np.arange(len(L)) != i
            loo[i] = LogisticRegression(C=1.0).fit(X[m], y[m]).predict_proba(X[i:i + 1])[0, 1]
        loo0 = np.zeros(len(L))
        for i in range(len(L)):
            m = np.arange(len(L)) != i
            loo0[i] = LogisticRegression(C=1.0).fit(X[m, :1], y[m]).predict_proba(X[i:i + 1, :1])[0, 1]
        res["sqi_e"][col] = {"auc_equal_weight_sum": round(float(roc_auc_score(y, comb)), 4),
                             "auc_loo_logreg_sqi_e_only": round(float(roc_auc_score(y, loo0)), 4),
                             "auc_loo_logreg_sqi_e_plus_k3": round(float(roc_auc_score(y, loo)), 4),
                             "spearman_k3_vs_sqi_e": round(float(L[col].corr(L.SQI_E, method="spearman")), 4)}
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

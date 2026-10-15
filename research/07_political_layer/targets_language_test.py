"""Тест мовного ярлика класифікатора мішеней і тону (метод ядра, природні пари).

Природна пара — та сама новина, опублікована рос. і укр. мовою в різних каналах (cos ≥ 0,93,
`reports/m1_translation/natural_pairs_v4_full`). Якщо модель «судить за мовою», рос. версія матиме
вищу ймовірність політичності, мішеней і негативного тону, ніж укр. версія того самого змісту.
Різниці ru − uk з 90 % бутстреп-інтервалом (бутстреп за подіями — пари однієї події залежні).

Запуск:  python research/07_political_layer/targets_language_test.py --run targets_lang_v1 --model targets_xlmr_v1_fold0
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from prizma.annotate.political import ACTORS  # noqa: E402
from prizma.config import PRIZMA_HOME  # noqa: E402


def boot(diff: np.ndarray, groups: np.ndarray, n_boot: int = 2000, seed: int = 2026) -> dict:
    rng = np.random.default_rng(seed)
    g = pd.Series(diff).groupby(groups)
    sums, cnts = g.sum().to_numpy(), g.size().to_numpy()
    B = []
    for _ in range(n_boot):
        i = rng.integers(0, len(sums), len(sums))
        B.append(sums[i].sum() / cnts[i].sum())
    return {"mean": round(float(diff.mean()), 4), "ci90": [round(float(np.quantile(B, 0.05)), 4),
                                                           round(float(np.quantile(B, 0.95)), 4)]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--model", default="targets_xlmr_v1_fold0")
    ap.add_argument("--pairs", default="reports/m1_translation/natural_pairs_v4_full/pairs_0.93.csv")
    a = ap.parse_args()
    out = REPO / "reports" / "m7_political" / a.run
    if out.exists():
        sys.exit(f"Запуск {a.run} уже існує — дайте нову назву.")

    P = pd.read_csv(REPO / a.pairs)
    con = sqlite3.connect(PRIZMA_HOME / "data" / "analysis.sqlite")
    S = pd.read_sql("SELECT * FROM target_scores WHERE model=?", con, params=(a.model,))
    con.close()
    S["key"] = S.channel + ":" + S.msg_id.astype(str)
    S["target_any"] = 1 - np.prod([S[f"{ac}_none"] for ac in ACTORS], axis=0)  # P(є хоч одна мішень)
    S["neg_sum"] = sum(S[f"{ac}_neg"] for ac in ACTORS)                         # очікувана кількість T−-мішеней
    S["pos_sum"] = sum(S[f"{ac}_pos"] for ac in ACTORS)
    S = S.set_index("key")
    P = P[P.ru_key.isin(S.index) & P.uk_key.isin(S.index)].reset_index(drop=True)
    ru, uk = S.loc[P.ru_key].reset_index(drop=True), S.loc[P.uk_key].reset_index(drop=True)

    res = {"run": a.run, "model": a.model, "pairs": int(len(P)), "events": int(P.event.nunique()), "metrics": {}}
    for col in ["relevant_p", "narr_p", "target_any", "neg_sum", "pos_sum"]:
        d = (ru[col] - uk[col]).to_numpy()
        res["metrics"][col] = {"ru": round(float(ru[col].mean()), 4), "uk": round(float(uk[col].mean()), 4),
                               **boot(d, P.event.to_numpy()), "share_pairs_ru_higher": round(float((d > 0.05).mean()), 3)}
    # Дискретні рішення (як у застосунку): політичний пост і T− хоча б до одного актора
    for name, f in [("relevant_bin", lambda X: (X.relevant_p >= 0.5).astype(float)),
                    ("neg_target_bin", lambda X: ((X.relevant_p >= 0.5) & (X[[f"{ac}_neg" for ac in ACTORS]].to_numpy()
                                                                            .max(1) >= 0.5)).astype(float))]:
        d = (f(ru) - f(uk)).to_numpy()
        res["metrics"][name] = {"ru": round(float(f(ru).mean()), 4), "uk": round(float(f(uk).mean()), 4),
                                **boot(d, P.event.to_numpy())}
    res["by_actor_neg"] = {}
    for ac in ACTORS:
        d = (ru[f"{ac}_neg"] - uk[f"{ac}_neg"]).to_numpy()
        res["by_actor_neg"][ac] = {"ru": round(float(ru[f"{ac}_neg"].mean()), 4), "uk": round(float(uk[f"{ac}_neg"].mean()), 4),
                                   **boot(d, P.event.to_numpy())}
    out.mkdir(parents=True)
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

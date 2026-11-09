"""Кейс тез ПІКТ-2026: що конвеєр знаходить у 27 каналах (лише читання баз; reports/ не змінюються).

Запуск з кореня репозиторію:  C:\\prizma\\.venv\\Scripts\\python.exe publications/pikt2026/src/corpus_case.py
Рішення про техніку: ймовірності analysis.sqlite (модель sqi_e_v3_aug) + пороги основної моделі за OOF, як у h4_full_eval.py.
Частки рахуються за каналами й усереднюються в групі, щоб великі канали не домінували.
Також: якість основної моделі окремо на україномовних і російськомовних постах закритого тесту UNLP.
Результат: publications/pikt2026/src/corpus_case.json
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import evaluate as ev  # noqa: E402
from prizma.text import metrics as M  # noqa: E402

RUN, TAG = "gemma2_2b_lora_aug_v1", "gemma2_2b_lora_aug_v1_fold0"
TECH = ["straw_man", "appeal_to_fear", "fud", "bandwagon", "whataboutism", "loaded_language", "glittering_generalities",
        "euphoria", "cherry_picking", "cliche"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d = unlp.load()
    z = np.load(REPORTS_DIR / "m1_text" / RUN / "logits.npz")
    r = ev.evaluate(RUN, z["oof"], z["test"], d.y_train, d.y_test, d.test["usage"], d.test["lang"])
    th = dict(zip(TECH, map(float, r.thresholds)))

    # ---- закритий тест за мовою
    priv = (d.test["usage"] == "Private").to_numpy()
    by_lang = {}
    for lg in ("uk", "ru"):
        m = priv & (d.test["lang"] == lg).to_numpy()
        y, p = d.y_test[m], r.test_pred[m]
        im, fl = y.sum(1) > 0, p.any(1)
        by_lang[lg] = {"n": int(m.sum()), "macro_f1": round(float(M.macro_f1(y, p)), 4),
                       "binary_precision": round(float(precision_score(im, fl)), 4),
                       "binary_recall": round(float(recall_score(im, fl)), 4),
                       "binary_f1": round(float(f1_score(im, fl)), 6)}

    # ---- корпус
    src = pd.read_csv(REPORTS_DIR / "m3_sqi_e" / "sqi_e_v3_aug" / "sources.csv")
    an = sqlite3.connect(f"file:{(DATA_DIR / 'analysis.sqlite').as_posix()}?mode=ro", uri=True)
    cols = ", ".join(f"p_{t}" for t in TECH)
    sc = pd.read_sql(f"select channel, msg_id, lang, k1, {cols} from technique_scores where model = ?", an, params=(TAG,))
    pe = pd.read_sql("select channel, msg_id from post_events where run = ?", an, params=("events_v2",))
    po = sqlite3.connect(f"file:{(DATA_DIR / 'telegram' / 'posts.sqlite').as_posix()}?mode=ro", uri=True)
    po = pd.read_sql("select channel, msg_id from posts", po)
    sc = sc.merge(pe, on=["channel", "msg_id"]).merge(po, on=["channel", "msg_id"])   # той самий відбір, що в compute_sqi_e.py
    sc = sc[sc.channel.isin(src.channel)].merge(src[["channel", "grp"]], on="channel")
    for t in TECH:
        sc[t] = sc[f"p_{t}"] >= th[t]
    sc["any"] = sc[TECH].any(axis=1)
    ch = sc.groupby(["grp", "channel"])[TECH + ["any", "k1"]].mean().reset_index()
    ch["n_tech"] = sc.assign(n=sc[TECH].sum(axis=1)).groupby(["grp", "channel"]).n.mean().values
    g = ch.groupby("grp")
    out = {"thresholds": {k: round(v, 2) for k, v in th.items()}, "by_lang_private": by_lang, "n_scored": len(sc),
           "calib_check_k1_equals_max_p": round(float((sc[[f"p_{t}" for t in TECH]].max(axis=1) - sc.k1).abs().max()), 6),
           "groups": {}}
    for grp, x in g:
        s = src[src.grp == grp]
        out["groups"][grp] = {
            "channels": int(len(x)), "posts": int(s.posts.sum()), "worst_channel_any": x.sort_values("any").iloc[-1].channel,
            "share_any_mean": round(float(x["any"].mean()), 3), "share_any_range": [round(float(x["any"].min()), 3), round(float(x["any"].max()), 3)],
            "k1_mean": round(float(x.k1.mean()), 3), "n_tech_mean": round(float(x.n_tech.mean()), 3),
            "sqi_e_median": round(float(s.SQI_E.median()), 1), "sqi_e_min": round(float(s.SQI_E.min()), 1), "sqi_e_max": round(float(s.SQI_E.max()), 1),
            "tech_share": {t: round(float(x[t].mean()), 3) for t in TECH}}
    p = Path(__file__).resolve().parent / "corpus_case.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

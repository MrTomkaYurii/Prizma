"""Порівняння сирого SQI і SQI-E (з поправкою на подію) на постах Telegram — гіпотези H1, H2, H5 ядра роботи.

    python research/core/C2_sqi_e/compute_sqi_e.py --events-run events_v2 --model-tag gemma2_2b_lora_aug_v1_fold0 --run sqi_e_v4

Потрібні: analysis.sqlite (technique_scores — score_posts.py; post_events — build_events.py) і posts.sqlite.
Результат: reports/m3_sqi_e/<run>/ — metrics.json (AUC, ефекти групи й мови, залежність від тематики) і sources.csv.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.index import sqi, validate  # noqa: E402
from prizma.index.sqi_e import event_exposure, excess_signal, excess_signal_lang_balanced  # noqa: E402

MODEL_TAG = "gemma2_2b_lora_v1_fold0"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="SQI vs SQI-E")
    ap.add_argument("--events-run", default="events_v2")
    ap.add_argument("--k", type=float, default=3.0, help="сила згладжування очікуваного рівня події")
    ap.add_argument("--run", required=True, help="назва запуску (нова для кожного експерименту) — існуючі результати не перезаписуються")
    ap.add_argument("--model-tag", default=MODEL_TAG, help="модель у technique_scores (напр. gemma2_2b_lora_aug_v1_fold0)")
    ap.add_argument("--mode", choices=["naive", "lang_balanced"], default="lang_balanced",
                    help="naive — усі інші джерела події; lang_balanced — рівні ваги мов (див. sqi_e.py)")
    a = ap.parse_args()

    an = sqlite3.connect(DATA_DIR / "analysis.sqlite")
    sc = pd.read_sql("select channel, msg_id, lang, k1 from technique_scores where model = ?", an, params=(a.model_tag,))
    pe = pd.read_sql("select channel, msg_id, event from post_events where run = ?", an, params=(a.events_run,))
    an.close()
    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    po = pd.read_sql("select channel, msg_id, date from posts", src)
    ch = pd.read_sql("select handle as channel, grp, ref_label from channels", src)
    src.close()

    d = sc.merge(pe, on=["channel", "msg_id"]).merge(po, on=["channel", "msg_id"]).merge(ch, on="channel", how="left")
    d["date"] = pd.to_datetime(d["date"], utc=True)
    d = d[d["channel"] != "frontliner_ua"]  # через API не віддає постів (12 зі старої вибірки) — виключено
    d = excess_signal(d, k=a.k) if a.mode == "naive" else excess_signal_lang_balanced(d, k=a.k)
    print(f"Постів: {len(d)} · каналів: {d.channel.nunique()} · подій: {d.event.nunique()} · "
          f"постів з поправкою (n_other > 0): {(d.n_other > 0).mean():.0%}")

    raw, prior_raw = sqi.source_scores(d, signal="k1", bootstrap=False)
    adj, prior_adj = sqi.source_scores(d, signal="x_adj", bootstrap=False)
    tab = raw[["channel", "posts", "SQI", "SQI_ci_lo", "SQI_ci_hi"]].merge(
        adj[["channel", "SQI", "SQI_ci_lo", "SQI_ci_hi"]].rename(columns=lambda c: c if c == "channel" else c + "_E"), on="channel")
    tab = tab.merge(ch, on="channel", how="left")
    tab["exposure"] = tab["channel"].map(event_exposure(d))
    tab["share_ru"] = tab["channel"].map(d.groupby("channel")["lang"].apply(lambda s: (s == "ru").mean()))

    # H1: залежність індексу від «ваги тематики» (кореляція Спірмена між SQI і exposure)
    corr = lambda col: float(tab[[col, "exposure"]].corr(method="spearman").iloc[0, 1])
    # H5: ефекти групи й мови на рівні постів (OLS з кластерним бутстрепом за каналами)
    eff_raw = validate.group_effect_language_controlled(d, y="k1", n_boot=1000)
    eff_adj = validate.group_effect_language_controlled(d, y="x_adj", n_boot=1000)
    metrics = {
        "events_run": a.events_run, "mode": a.mode, "k": a.k, "model_tag": a.model_tag, "posts": int(len(d)), "channels": int(d.channel.nunique()),
        "share_posts_adjusted": round(float((d.n_other > 0).mean()), 3),
        "H2_auc_raw": round(validate.auc_reference(tab, "SQI"), 3),
        "H2_auc_event_adjusted": round(validate.auc_reference(tab, "SQI_E"), 3),
        "H1_spearman_SQI_vs_exposure_raw": round(corr("SQI"), 3),
        "H1_spearman_SQI_vs_exposure_adjusted": round(corr("SQI_E"), 3),
        "H5_group_effect_raw": {k_: round(v, 4) for k_, v in eff_raw["official_list"].items()},
        "H5_group_effect_adjusted": {k_: round(v, 4) for k_, v in eff_adj["official_list"].items()},
        "H5_language_effect_raw": {k_: round(v, 4) for k_, v in eff_raw["ru"].items()},
        "H5_language_effect_adjusted": {k_: round(v, 4) for k_, v in eff_adj["ru"].items()},
        "kendall_rank_raw_vs_adjusted": round(validate.ranking_stability(tab.set_index("channel")["SQI"], tab.set_index("channel")["SQI_E"]), 3),
    }
    rep = REPORTS_DIR / "m3_sqi_e" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    tab.sort_values("SQI_E").round(3).to_csv(rep / "sources.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(tab.sort_values("SQI_E")[["channel", "grp", "posts", "SQI", "SQI_E", "exposure", "share_ru"]].round(3).to_string(index=False))
    print(f"Звіт: {rep}")


if __name__ == "__main__":
    main()

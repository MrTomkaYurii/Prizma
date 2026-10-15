"""H6: вибірковість — чи замовчують канали великі події, які висвітлюють інші, і чи це окремий сигнал до SQI-E.

    python research/core/C2_sqi_e/h6_selectivity.py --run h6_selectivity_v1

«Велика подія» — подія `events_v2`, яку висвітлили ≥ --min-sources каналів. Канал «активний» під час події, якщо
опублікував хоч щось у вікні [початок − 12 год; кінець + 12 год]. Для активних каналів: висвітлив чи ні.
Очікувана ймовірність висвітлення залежить від того, скільки канал узагалі пише → логістична модель
висвітлив ~ log(1 + постів каналу у вікні) на всіх парах «подія × канал»; **індекс замовчування** каналу —
середнє (очікуване − фактичне) за його великими подіями (> 0 — пропускає більше, ніж очікується за активністю).

Перевірки: (а) чи відрізняються групи (AUC «переліки vs ІМІ» за індексом замовчування; 21 канал з мітками);
(б) чи додає він інформацію до SQI-E: AUC SQI-E vs SQI-E з поправкою на замовчування (z-оцінки, рівні ваги);
(в) які великі події найбільше пропускають канали з переліків порівняно з ІМІ (ключові слова — для читання).
Звіт: reports/m3_sqi_e/<run>/ — metrics.json, channels.csv, events_gap.csv.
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

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

PAD = pd.Timedelta(hours=12)


def auc_low(t: pd.DataFrame, col: str) -> float:
    """AUC «переліки (low) vs білий список (high)»: більше значення col — гірше джерело."""
    d = t[t.ref_label.isin(["high", "low"])]
    return float(roc_auc_score((d.ref_label == "low").astype(int), d[col]))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="H6: вибірковість (замовчування подій)")
    ap.add_argument("--run", required=True, help="назва запуску (нова для кожного експерименту)")
    ap.add_argument("--events-run", default="events_v2")
    ap.add_argument("--min-sources", type=int, default=8)
    ap.add_argument("--sqi-run", default="sqi_e_v3_aug", help="звіт SQI-E, до якого додаємо сигнал")
    a = ap.parse_args()

    an = sqlite3.connect(DATA_DIR / "analysis.sqlite")
    ev = pd.read_sql("select event, start, end, n_sources, keywords from events where run = ? and n_sources >= ?",
                     an, params=(a.events_run, a.min_sources))
    pe = pd.read_sql("select p.channel, p.event, t.lang from post_events p join technique_scores t on t.channel = p.channel "
                     "and t.msg_id = p.msg_id and t.model = 'gemma2_2b_lora_aug_v1_fold0' where p.run = ?", an, params=(a.events_run,))
    an.close()
    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    po = pd.read_sql("select channel, date from posts", src)
    ch = pd.read_sql("select handle as channel, grp, ref_label from channels", src)
    src.close()
    po["date"] = pd.to_datetime(po["date"], utc=True)
    ev["start"], ev["end"] = pd.to_datetime(ev["start"], utc=True), pd.to_datetime(ev["end"], utc=True)
    channels = sorted(set(po.channel) - {"frontliner_ua"})
    covered = set(zip(pe.channel, pe.event))
    # мовний контроль: кластери подій можуть бути зміщені за мовою (рос. пости рідше потрапляють в укр. кластер) →
    # очікування враховує частку постів події мовою, основною для каналу
    main_lang = pe.groupby("channel").lang.agg(lambda x: "ru" if (x == "ru").mean() > 0.5 else "uk").to_dict()
    ev_ru = pe[pe.event.isin(ev.event)].groupby("event").lang.apply(lambda x: (x == "ru").mean()).to_dict()
    ns = lambda x: x.dt.tz_convert("UTC").dt.tz_localize(None).to_numpy("datetime64[ns]").astype("int64")  # час у наносекундах UTC
    times = {c: np.sort(ns(po.loc[po.channel == c, "date"])) for c in channels}
    lo_all, hi_all = ns(ev["start"] - PAD), ns(ev["end"] + PAD)

    rows = []
    for e, lo, hi in zip(ev.itertuples(), lo_all, hi_all):
        for c in channels:
            t = times[c]
            n = int(np.searchsorted(t, hi) - np.searchsorted(t, lo))
            if n == 0:
                continue  # канал мовчав узагалі — не замовчування конкретної події
            share_same = ev_ru.get(e.event, 0.0) if main_lang.get(c, "uk") == "ru" else 1 - ev_ru.get(e.event, 0.0)
            rows.append((e.event, c, n, share_same, int((c, e.event) in covered)))
    d = pd.DataFrame(rows, columns=["event", "channel", "n_window", "same_lang_share", "covered"])
    X0 = np.log1p(d[["n_window"]].to_numpy())
    X1 = np.column_stack([X0, d.same_lang_share])
    d["gap"] = LogisticRegression().fit(X0, d.covered).predict_proba(X0)[:, 1] - d.covered      # лише активність
    d["gap_lang"] = LogisticRegression().fit(X1, d.covered).predict_proba(X1)[:, 1] - d.covered  # + мовний контроль
    print(f"Великих подій (≥ {a.min_sources} джерел): {len(ev)} · пар «подія × активний канал»: {len(d)} · "
          f"частка висвітлених {d.covered.mean():.1%}")

    t = d.groupby("channel").agg(events_active=("event", "size"), coverage=("covered", "mean"),
                                 omission=("gap", "mean"), omission_lang=("gap_lang", "mean")).reset_index().merge(ch, on="channel")
    t["main_lang"] = t.channel.map(main_lang)
    s = pd.read_csv(REPORTS_DIR / "m3_sqi_e" / a.sqi_run / "sources.csv", encoding="utf-8-sig")[["channel", "SQI", "SQI_E"]]
    t = t.merge(s, on="channel")
    z = lambda x: (x - x.mean()) / x.std()
    t["risk_sqi_e"] = -z(t.SQI_E)
    t["risk_combined"] = (-z(t.SQI_E) + z(t.omission)) / 2
    t["risk_combined_lang"] = (-z(t.SQI_E) + z(t.omission_lang)) / 2
    res = {"run": a.run, "events_run": a.events_run, "min_sources": a.min_sources, "big_events": int(len(ev)),
           "pairs": int(len(d)), "coverage_rate": round(float(d.covered.mean()), 3),
           "omission_by_group": t.groupby("grp").omission.mean().round(4).to_dict(),
           "auc_omission": round(auc_low(t, "omission"), 3),
           "auc_sqi_e": round(auc_low(t, "risk_sqi_e"), 3), "auc_sqi_e_plus_omission": round(auc_low(t, "risk_combined"), 3),
           "spearman_omission_vs_sqi_e": round(float(t[["omission", "SQI_E"]].corr("spearman").iloc[0, 1]), 3),
           "omission_by_main_lang": t.groupby("main_lang").omission.mean().round(4).to_dict(),
           "omission_lang_by_group": t.groupby("grp").omission_lang.mean().round(4).to_dict(),
           "auc_omission_lang": round(auc_low(t, "omission_lang"), 3),
           "auc_sqi_e_plus_omission_lang": round(auc_low(t, "risk_combined_lang"), 3),
           "ru_channels_omission_lists_vs_other": t[t.main_lang == "ru"].groupby(t.grp == "official_list").omission_lang.mean().round(4)
               .rename({True: "official_list", False: "other_ru"}).to_dict()}

    # які події переліки пропускають частіше, ніж ІМІ
    g = d.merge(ch[["channel", "grp"]], on="channel")
    cov = g[g.grp.isin(["imi_white", "official_list"])].pivot_table(index="event", columns="grp", values="covered", aggfunc="mean")
    cov = cov.dropna().assign(diff=lambda x: x.imi_white - x.official_list).merge(ev[["event", "start", "n_sources", "keywords"]], on="event")
    res["events_mean_cov_imi_minus_lists"] = round(float(cov["diff"].mean()), 3)

    rep = REPORTS_DIR / "m3_sqi_e" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    t.sort_values("omission").round(4).to_csv(rep / "channels.csv", index=False, encoding="utf-8-sig")
    cov.sort_values("diff", ascending=False).round(3).to_csv(rep / "events_gap.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(t.sort_values("omission")[["channel", "grp", "main_lang", "coverage", "omission", "omission_lang", "SQI_E"]].round(3).to_string(index=False))
    print("\nПодії, які переліки пропускають найчастіше порівняно з ІМІ:")
    print(cov.sort_values("diff", ascending=False).head(10)[["start", "n_sources", "imi_white", "official_list", "keywords"]].to_string(index=False))
    print(f"Звіт: {rep}")


if __name__ == "__main__":
    main()

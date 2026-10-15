"""Абляції й стійкість SQI-E (ядро роботи, H5): що дає кожен компонент і чи тримаються висновки з різними детекторами.

    python research/core/C5_residual_ablations/sqi_e_ablations.py --run ablations_v2               # Gemma база і Gemma + переклади
    python research/core/C5_residual_ablations/sqi_e_ablations.py --models gemma2_2b_lora_aug_v1_fold0 xlmr_large_v1_fold0 --run ablations_x

Для кожної моделі (тег у analysis.sqlite → technique_scores) і кожної конфігурації індексу рахує:
  * AUC розрізнення білого списку ІМІ і переліків СБУ/РНБО за індексом каналу;
  * ефект групи «переліки» і ефект рос. мови (OLS на рівні постів, кластерний бутстреп за каналами, 90 % ДІ);
  * **ефект мови в межах каналу** (H5): лише двомовні канали, фіксовані ефекти каналу — той самий автор,
    різна мова; якщо детектор оцінює зміст, а не мову, ефект ≈ 0;
  * Кендалл τ між рейтингом конфігурації і сирим SQI.
Звіт: reports/m3_sqi_e/ablations/<run>/ — table.csv, metrics.json.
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
from prizma.index.sqi_e import excess_signal, excess_signal_lang_balanced  # noqa: E402

MIXED = (0.03, 0.97)  # канал вважається двомовним, якщо частка рос. постів у цих межах


def within_channel_lang_effect(d: pd.DataFrame, y: str, n_boot: int, seed: int = 2026) -> dict:
    """Ефект рос. мови в межах каналу: OLS з фіксованими ефектами каналу на двомовних каналах."""
    share = d.groupby("channel")["lang"].apply(lambda s: (s == "ru").mean())
    chans = share[(share > MIXED[0]) & (share < MIXED[1])].index.to_numpy()
    z = d[d["channel"].isin(chans) & d["lang"].isin(["uk", "ru"])]

    def fit(z):
        ru = (z["lang"] == "ru").astype(float)
        yd = z[y] - z.groupby("channel")[y].transform("mean")
        rd = ru - ru.groupby(z["channel"]).transform("mean")
        return float((yd * rd).sum() / (rd ** 2).sum())

    by = {c: z[z["channel"] == c] for c in chans}
    rng = np.random.default_rng(seed)
    B = [fit(pd.concat([by[c] for c in rng.choice(chans, len(chans))])) for _ in range(n_boot)]
    n_ru = z.groupby("channel")["lang"].apply(lambda s: int((s == "ru").sum())).to_dict()
    n_uk = z.groupby("channel")["lang"].apply(lambda s: int((s == "uk").sum())).to_dict()
    return {"coef": fit(z), "lo": float(np.quantile(B, .05)), "hi": float(np.quantile(B, .95)),
            "channels": {c: {"uk": n_uk[c], "ru": n_ru[c]} for c in chans}}


def evaluate(d: pd.DataFrame, signal: str, ch: pd.DataFrame, raw_rank: pd.Series | None, n_boot: int,
             prior=None) -> tuple[dict, pd.Series]:
    tab, _ = sqi.source_scores(d, signal=signal, bootstrap=False, prior=prior)
    tab = tab.merge(ch, on="channel", how="left")
    eff = validate.group_effect_language_controlled(d, y=signal, n_boot=n_boot)
    wc = within_channel_lang_effect(d, signal, n_boot)
    rank = tab.set_index("channel")["SQI"]
    r = {"auc": validate.auc_reference(tab, "SQI"),
         "group": eff["official_list"]["coef"], "group_lo": eff["official_list"]["lo"], "group_hi": eff["official_list"]["hi"],
         "lang": eff["ru"]["coef"], "lang_lo": eff["ru"]["lo"], "lang_hi": eff["ru"]["hi"],
         "lang_within": wc["coef"], "lang_within_lo": wc["lo"], "lang_within_hi": wc["hi"],
         "kendall_vs_raw": validate.ranking_stability(raw_rank, rank) if raw_rank is not None else 1.0}
    return r, rank, wc["channels"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Абляції SQI-E")
    ap.add_argument("--models", nargs="+", default=["gemma2_2b_lora_v1_fold0", "gemma2_2b_lora_aug_v1_fold0"])
    ap.add_argument("--events-run", default="events_v2")
    ap.add_argument("--n-boot", type=int, default=300)
    ap.add_argument("--run", required=True, help="назва запуску (нова для кожного експерименту) — існуючі результати не перезаписуються")
    a = ap.parse_args()

    an = sqlite3.connect(DATA_DIR / "analysis.sqlite")
    pe = pd.read_sql("select channel, msg_id, event from post_events where run = ?", an, params=(a.events_run,))
    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    po = pd.read_sql("select channel, msg_id, date from posts", src)
    ch = pd.read_sql("select handle as channel, grp, ref_label from channels", src)
    src.close()

    rows, mixed = [], None
    for model in a.models:
        sc = pd.read_sql("select channel, msg_id, lang, k1 from technique_scores where model = ?", an, params=(model,))
        if sc.empty:
            print(f"!! немає оцінок для {model} — пропускаю"); continue
        d = sc.merge(pe, on=["channel", "msg_id"]).merge(po, on=["channel", "msg_id"]).merge(ch, on="channel", how="left")
        d["date"] = pd.to_datetime(d["date"], utc=True)
        d = d[d["channel"] != "frontliner_ua"]
        configs = [("SQI (сирий)", d, "k1", None)]
        configs.append(("SQI (сирий, без згладжування)", d, "k1", (1e-3, 1e-3)))
        configs.append(("SQI-E наївний μ, k=3", excess_signal(d, k=3), "x_adj", None))
        for k in (1, 3, 10):
            configs.append((f"SQI-E мовно-збаланс., k={k}", excess_signal_lang_balanced(d, k=k), "x_adj", None))
        raw_rank = None
        for name, dd, sig, prior in configs:
            r, rank, mixed = evaluate(dd, sig, ch, raw_rank, a.n_boot, prior)
            if raw_rank is None:
                raw_rank = rank
            rows.append({"model": model, "config": name, **{k: round(v, 4) for k, v in r.items()}})
            print(f"{model:32s} {name:34s} AUC {r['auc']:.3f} · група {r['group']:+.3f} · мова {r['lang']:+.3f} · "
                  f"мова в межах каналу {r['lang_within']:+.3f} [{r['lang_within_lo']:+.3f}; {r['lang_within_hi']:+.3f}]", flush=True)
    an.close()
    rep = REPORTS_DIR / "m3_sqi_e" / "ablations" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(rep / "table.csv", index=False, encoding="utf-8-sig")
    (rep / "metrics.json").write_text(json.dumps({"events_run": a.events_run, "n_boot": a.n_boot, "ci": 0.90,
                                                  "mixed_channels": mixed, "rows": rows}, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    print(f"Звіт: {rep}")


if __name__ == "__main__":
    main()

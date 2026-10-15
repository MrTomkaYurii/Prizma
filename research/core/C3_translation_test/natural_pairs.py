"""Природні пари перекладів: та сама новина українською і російською в різних каналах (H3/H4 без машинного перекладу).

    python research/core/C3_translation_test/natural_pairs.py --run natural_pairs_v1

Канали часто передруковують одне одного іншою мовою (напр., insiderUKR (ru) і Tsaplienko (uk) — та сама новина
The Economist майже дослівно). Такі пари — природний тест перекладу: зміст той самий, мову змінив не перекладач-модель,
а людина-редактор. Якщо детектор оцінює зміст, k1(ru) − k1(uk) ≈ 0; якщо мову — > 0.

Пари: пости однієї події (`events_v2`) з різних каналів і різними мовами; косинусна близькість очищених текстів
(ті самі ембедінги e5, що й для подій) ≥ поріг; співвідношення довжин 0,6–1,6; взаємно найкращий збіг
(кожен пост — щонайбільше в одній парі). Інтервали — бутстреп за подіями (90 %).
Звіт: reports/m1_translation/<run>/ — metrics.json, pairs_<поріг>.csv (усі пари, ключі), pairs_sample.csv (для перевірки автором).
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

from prizma.config import CACHE_DIR, DATA_DIR, REPORTS_DIR  # noqa: E402

MODELS = ["gemma2_2b_lora_v1_fold0", "gemma2_2b_lora_aug_v1_fold0", "xlmr_large_v1_fold0", "baseline_tfidf_fold0"]


def find_pairs(d: pd.DataFrame, E: dict, thr: float) -> pd.DataFrame:
    rows = []
    for ev, g in d.groupby("event"):
        ru, uk = g[g.lang == "ru"], g[g.lang == "uk"]
        if ru.empty or uk.empty:
            continue
        A = np.stack([E[k] for k in ru.key]); B = np.stack([E[k] for k in uk.key])
        S = A @ B.T
        S[ru.channel.to_numpy()[:, None] == uk.channel.to_numpy()[None, :]] = -1  # лише різні канали
        bi, bj = S.argmax(1), S.argmax(0)
        for i, j in enumerate(bi):
            if bj[j] != i or S[i, j] < thr:  # взаємно найкращий збіг вище порогу
                continue
            lr, lu = ru.n_chars.iat[i], uk.n_chars.iat[j]
            if not 0.6 <= lr / max(lu, 1) <= 1.6:
                continue
            rows.append({"event": ev, "sim": float(S[i, j]), "ru_key": ru.key.iat[i], "uk_key": uk.key.iat[j],
                         "ru_channel": ru.channel.iat[i], "uk_channel": uk.channel.iat[j]})
    return pd.DataFrame(rows)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Природні пари перекладів uk/ru")
    ap.add_argument("--run", required=True, help="назва запуску (нова для кожного експерименту)")
    ap.add_argument("--events-run", default="events_v2")
    ap.add_argument("--thresholds", default="0.90,0.93,0.95")
    a = ap.parse_args()

    z = np.load(CACHE_DIR / "events_e5_clean.npz")
    emb = z["emb"] / np.linalg.norm(z["emb"], axis=1, keepdims=True)
    E = dict(zip(z["keys"], emb))
    an = sqlite3.connect(DATA_DIR / "analysis.sqlite")
    pe = pd.read_sql("select channel, msg_id, event from post_events where run = ?", an, params=(a.events_run,))
    sc = pd.read_sql(f"select channel, msg_id, model, lang, k1 from technique_scores where model in ({','.join('?' * len(MODELS))})",
                     an, params=MODELS)
    an.close()
    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    po = pd.read_sql("select channel, msg_id, text, length(text) as n_chars from posts", src)
    ch = pd.read_sql("select handle as channel, grp from channels", src)
    src.close()

    lang = sc.drop_duplicates(["channel", "msg_id"])[["channel", "msg_id", "lang"]]
    d = pe.merge(lang, on=["channel", "msg_id"]).merge(po, on=["channel", "msg_id"])
    d["key"] = d.channel + ":" + d.msg_id.astype(str)
    d = d[d.key.isin(E) & d.lang.isin(["uk", "ru"])]
    k1 = sc.assign(key=sc.channel + ":" + sc.msg_id.astype(str)).pivot_table(index="key", columns="model", values="k1")
    grp = ch.set_index("channel")["grp"].to_dict()
    rng = np.random.default_rng(2026)

    res = {"run": a.run, "events_run": a.events_run, "by_threshold": {}}
    sample = None
    rep_dir = REPORTS_DIR / "m1_translation" / a.run
    rep_dir.mkdir(parents=True, exist_ok=True)
    for thr in [float(x) for x in a.thresholds.split(",")]:
        P = find_pairs(d, E, thr)
        out = {"pairs": int(len(P)), "events": int(P.event.nunique()) if len(P) else 0}
        if len(P):
            out["pair_groups"] = P.assign(g=[f"{grp.get(r)}→{grp.get(u)}" for r, u in zip(P.ru_channel, P.uk_channel)]).g.value_counts().to_dict()
            for m in MODELS:
                if m not in k1:
                    continue
                dl = (k1.loc[P.ru_key, m].to_numpy() - k1.loc[P.uk_key, m].to_numpy())
                ok = ~np.isnan(dl); dd, evs = dl[ok], P.event.to_numpy()[ok]
                ue = np.unique(evs); idx = {e: np.where(evs == e)[0] for e in ue}
                B = [dd[np.concatenate([idx[e] for e in rng.choice(ue, len(ue))])].mean() for _ in range(1000)]
                out[m] = {"n": int(ok.sum()), "mean_k1_ru_minus_uk": round(float(dd.mean()), 4),
                          "ci90": [round(float(np.quantile(B, .05)), 4), round(float(np.quantile(B, .95)), 4)],
                          "share_ru_higher": round(float((dd > 0).mean()), 3)}
            P.assign(threshold=thr).to_csv(rep_dir / f"pairs_{thr}.csv",
                                           index=False, encoding="utf-8-sig")  # повний список пар (ключі) — для інших тестів (напр. підсвітки)
            if sample is None or thr == 0.93:
                txt = d.set_index("key")["text"]
                sample = P.assign(ru_text=txt.loc[P.ru_key].str[:300].to_numpy(), uk_text=txt.loc[P.uk_key].str[:300].to_numpy())
        res["by_threshold"][str(thr)] = out
        print(f"поріг {thr}: {out['pairs']} пар", {m: out[m]["mean_k1_ru_minus_uk"] for m in MODELS if m in out}, flush=True)

    rep = REPORTS_DIR / "m1_translation" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    if sample is not None:
        sample.sample(min(100, len(sample)), random_state=2026).round(3).to_csv(rep / "pairs_sample.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(f"Звіт: {rep}")


if __name__ == "__main__":
    main()

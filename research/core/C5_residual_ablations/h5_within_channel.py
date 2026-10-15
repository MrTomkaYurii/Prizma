"""H5: залишковий мовний ефект у межах двомовних каналів — упередження детектора чи різниця змісту?

    python research/core/C5_residual_ablations/h5_within_channel.py --model-run gemma2_2b_lora_aug_v1

У двомовних каналах (той самий автор) рос. пости мають вищий k1. Пояснень два: (а) детектор усе ще реагує на мову;
(б) рос. і укр. пости каналу різні за змістом. Розділяємо контрфактично: перекладаємо пости на одну мову і
порівнюємо вже за однакової мови:
    розрив_ориг   = k1(ru) − k1(uk)                 — те, що бачить індекс;
    розрив_зміст  = ½·[(k1(ru→uk) − k1(uk)) + (k1(ru) − k1(uk→ru))] — різниця за однакової мови (зміст);
    розрив_мова   = розрив_ориг − розрив_зміст       — частка, яку дає сама мова (упередження).
Звіт: reports/m3_sqi_e/h5_within_channel_<model>.json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import postprocess as pp  # noqa: E402
from prizma.text.infer import load_gemma, score, translate  # noqa: E402

MAX_CHARS = 1500  # як у тесті перекладу (core/C3)

MIXED = (0.03, 0.97)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-run", default="gemma2_2b_lora_aug_v1")
    ap.add_argument("--per-lang", type=int, default=200, help="постів кожної мови на канал")
    ap.add_argument("--mt", choices=["nllb", "m2m100"], default="nllb")
    a = ap.parse_args()
    device = torch.device("cuda")

    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    tg = pd.read_sql("select channel, msg_id, text from posts where length(text) between 40 and ?", src, params=(MAX_CHARS,))
    src.close()
    tg["lang"] = tg["text"].map(unlp.guess_lang)
    tg = tg[tg["lang"].isin(["uk", "ru"])]
    share = tg.groupby("channel")["lang"].apply(lambda s: (s == "ru").mean())
    chans = share[(share > MIXED[0]) & (share < MIXED[1])].index
    s = pd.concat([g.sample(min(a.per_lang, len(g)), random_state=2026)
                   for (c, l), g in tg[tg["channel"].isin(chans)].groupby(["channel", "lang"])], ignore_index=True)
    print(f"Двомовні канали: {list(chans)} · постів {len(s)}")

    s["translated"] = ""
    for sl, tl in (("uk", "ru"), ("ru", "uk")):
        m = s["lang"] == sl
        s.loc[m, "translated"] = translate(s.loc[m, "text"].tolist(), sl, tl, device, mt=a.mt)

    d = unlp.load()
    z = np.load(REPORTS_DIR / "m1_text" / a.model_run / "logits.npz")
    ok = ~np.isnan(z["oof"]).any(1)
    calib = pp.fit_platt(z["oof"][ok], d.y_train[ok])
    tok, model = load_gemma(device, a.model_run)
    s["k1"] = score(s["text"].tolist(), tok, model, calib, device).max(1)
    s["k1_tr"] = score(s["translated"].tolist(), tok, model, calib, device).max(1)

    def gaps(g):
        ru, uk = g[g.lang == "ru"], g[g.lang == "uk"]
        orig = ru.k1.mean() - uk.k1.mean()
        content = 0.5 * ((ru.k1_tr.mean() - uk.k1.mean()) + (ru.k1.mean() - uk.k1_tr.mean()))
        return orig, content, orig - content

    res = {"model": a.model_run, "mt": a.mt, "per_lang": a.per_lang, "channels": {}}
    for c, g in s.groupby("channel"):
        o, ct, lg = gaps(g)
        res["channels"][c] = {"n_uk": int((g.lang == "uk").sum()), "n_ru": int((g.lang == "ru").sum()),
                              "gap_orig": round(o, 4), "gap_content": round(ct, 4), "gap_language": round(lg, 4)}
    # середнє по каналах + бутстреп за постами всередині каналів
    rng = np.random.default_rng(2026)
    est = np.mean([gaps(g) for _, g in s.groupby("channel")], axis=0)
    B = []
    for _ in range(1000):
        bs = [g.iloc[rng.integers(0, len(g), len(g))] for _, g in s.groupby(["channel", "lang"])]
        bb = pd.concat(bs)
        B.append(np.mean([gaps(g) for _, g in bb.groupby("channel")], axis=0))
    B = np.array(B)
    for i, k in enumerate(("gap_orig", "gap_content", "gap_language")):
        res[k] = {"mean": round(float(est[i]), 4), "ci90": [round(float(np.quantile(B[:, i], .05)), 4),
                                                            round(float(np.quantile(B[:, i], .95)), 4)]}
    out = REPORTS_DIR / "m3_sqi_e" / f"h5_within_channel_{a.model_run}_{a.mt}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    s.round(4).to_csv(out.with_suffix(".csv"), index=False, encoding="utf-8-sig")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

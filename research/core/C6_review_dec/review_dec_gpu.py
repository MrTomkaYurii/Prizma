"""C6, етап 2: переклади й сирі логіти детекторів для перевірок R3–R5, R10–R13 (PREREG.md). Без навчання.

    python research/core/C6_review_dec/review_dec_gpu.py --run review_dec_gpu_v1

Що робить (NLLB-200 600M для перекладів, Gemma 2-2B + LoRA фолду 0 для оцінок):
  tv1     — пари тесту перекладу (translation_v1/pairs.csv): оригінал, переклад, НОВИЙ зворотний переклад (R3, R4, R10);
  m2m     — пари M2M-100 (translation_m2m_base/pairs.csv): оригінал, переклад (R5);
  natural — природні пари (natural_pairs_v4_full, поріг 0,93): ru- і uk-тексти (R5);
  neutral — нейтральні пости тесту UNLP (≤ 1 500 символів): оригінал і переклад іншою мовою (R11);
  sample  — 20 каналів з еталоном, до 200 постів: оригінал і українська версія з артефактами перекладу
            (ru → uk, uk → ru → uk) (R12);
  h5      — канали з ≥ 50 постами кожною мовою, до 200 постів кожної мови: оригінал і переклад (R13).
Для кожного набору зберігаються СИРІ логіти 10 технік обох детекторів (base, aug); Платт і пороги застосовує
аналітичний скрипт review_dec_analysis.py. Тексти корпусу й переклади — у PRIZMA_HOME/cache/review_dec/<run>/
(не в git), у звіті — лише ключі й логіти. Кожен етап кешується: повторний запуск продовжує з місця зупинки.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))

from prizma.config import CACHE_DIR, DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text.infer import load_gemma, translate  # noqa: E402

MAX_CHARS = 1500
RUNS = {"base": "gemma2_2b_lora_v1", "aug": "gemma2_2b_lora_aug_v1"}
OTHER = {"uk": "ru", "ru": "uk"}


def raw_logits(texts, tok, model, device, batch=16, max_len=512):
    out = []
    for i in range(0, len(texts), batch):
        enc = tok(texts[i:i + batch], truncation=True, max_length=max_len, padding=True, return_tensors="pt").to(device)
        with torch.no_grad(), torch.autocast(device_type="cuda", dtype=torch.bfloat16):
            out.append(model(**enc).logits.float().cpu().numpy())
    return np.concatenate(out)


def tr_by_lang(texts, src_langs, device, to=None):
    """Перекладає кожен текст з його мови на іншу (або на `to`), групуючи за напрямом."""
    texts, src_langs = list(texts), list(src_langs)
    res = [None] * len(texts)
    for sl in ("uk", "ru"):
        tl = to or OTHER[sl]
        idx = [i for i, l in enumerate(src_langs) if l == sl and tl != sl]
        if not idx:
            continue
        out = translate([texts[i] for i in idx], sl, tl, device)
        for i, t in zip(idx, out):
            res[i] = t
    return res


def cached(path: Path, fn):
    if path.exists():
        print("  кеш:", path.name, flush=True)
        return pd.read_parquet(path)
    t0 = time.time()
    df = fn()
    df.to_parquet(path)
    print(f"  готово {path.name}: {len(df)} рядків, {time.time() - t0:.0f} с", flush=True)
    return df


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--sample-per-channel", type=int, default=200)
    ap.add_argument("--h5-per-lang", type=int, default=200)
    a = ap.parse_args()
    device = torch.device("cuda")
    cdir = CACHE_DIR / "review_dec" / a.run
    cdir.mkdir(parents=True, exist_ok=True)
    rep = REPORTS_DIR / "m1_translation" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    rng_state = 2026

    # ---------------- набори текстів (без GPU)
    tv1 = pd.read_csv(REPORTS_DIR / "m1_translation/translation_v1/pairs.csv", encoding="utf-8-sig")[["set", "lang", "grp", "text", "translated"]]
    m2m = pd.read_csv(REPORTS_DIR / "m1_translation/translation_m2m_base/pairs.csv", encoding="utf-8-sig")[["set", "lang", "grp", "text", "translated"]]
    nat = pd.read_csv(REPORTS_DIR / "m1_translation/natural_pairs_v4_full/pairs_0.93.csv", encoding="utf-8-sig")
    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    posts = pd.read_sql("select channel, msg_id, text from posts", src)
    chans = pd.read_sql("select handle as channel, grp, ref_label from channels", src)
    src.close()
    posts["key"] = posts["channel"] + ":" + posts["msg_id"].astype(str)
    txt = posts.set_index("key")["text"]
    nat["ru_text"], nat["uk_text"] = nat["ru_key"].map(txt), nat["uk_key"].map(txt)

    d = unlp.load()
    neutral = d.test[(d.y_test.sum(1) == 0) & d.test["content"].str.len().between(1, MAX_CHARS)].copy()
    neutral = neutral[["id", "content", "lang", "usage"]].rename(columns={"content": "text"})

    an = sqlite3.connect(DATA_DIR / "analysis.sqlite")
    ts = pd.read_sql("select channel, msg_id, lang from technique_scores where model = 'gemma2_2b_lora_aug_v1_fold0'", an)
    an.close()
    corp = ts.merge(posts, on=["channel", "msg_id"]).merge(chans, on="channel")
    corp = corp[(corp.channel != "frontliner_ua") & corp.text.str.len().between(40, MAX_CHARS) & corp.lang.isin(["uk", "ru"])]
    lab = corp[corp.ref_label.isin(["high", "low"])]
    sample = pd.concat([g.sample(min(a.sample_per_channel, len(g)), random_state=rng_state) for _, g in lab.groupby("channel")])
    cnt = corp.groupby(["channel", "lang"]).size().unstack(fill_value=0)
    h5_ch = cnt.index[(cnt.get("uk", 0) >= 50) & (cnt.get("ru", 0) >= 50)].tolist()
    h5 = pd.concat([g.sample(min(a.h5_per_lang, len(g)), random_state=rng_state)
                    for (c, l), g in corp[corp.channel.isin(h5_ch)].groupby(["channel", "lang"])])
    print(f"Набори: tv1 {len(tv1)}, m2m {len(m2m)}, natural {len(nat)}, neutral {len(neutral)}, sample {len(sample)} "
          f"({sample.channel.nunique()} каналів), h5 {len(h5)} ({len(h5_ch)} каналів: {h5_ch})", flush=True)

    # ---------------- переклади (NLLB)
    tv1 = cached(cdir / "tv1.parquet", lambda: tv1.assign(
        back=tr_by_lang(tv1["translated"], [OTHER[l] for l in tv1["lang"]], device, to=None)))
    neutral = cached(cdir / "neutral.parquet", lambda: neutral.assign(translated=tr_by_lang(neutral["text"], neutral["lang"], device)))

    def make_sample():
        s = sample[["channel", "msg_id", "lang", "grp", "ref_label", "text"]].copy()
        first = tr_by_lang(s["text"], s["lang"], device)                    # ru → uk, uk → ru
        s["step1"] = first
        back = tr_by_lang([first[i] if l == "uk" else "" for i, l in enumerate(s["lang"])],
                          ["ru" if l == "uk" else "none" for l in s["lang"]], device, to="uk")  # uk → ru → uk
        s["uk_version"] = [back[i] if l == "uk" else first[i] for i, l in enumerate(s["lang"])]
        return s
    sample = cached(cdir / "sample.parquet", make_sample)
    h5 = cached(cdir / "h5.parquet", lambda: h5[["channel", "msg_id", "lang", "grp", "text"]].assign(
        translated=tr_by_lang(h5["text"], h5["lang"], device)))

    # ---------------- сирі логіти обох детекторів
    sets = {"tv1_orig": tv1["text"], "tv1_tr": tv1["translated"], "tv1_back": tv1["back"],
            "m2m_orig": m2m["text"], "m2m_tr": m2m["translated"],
            "nat_ru": nat["ru_text"], "nat_uk": nat["uk_text"],
            "neutral_orig": neutral["text"], "neutral_tr": neutral["translated"],
            "sample_orig": sample["text"], "sample_uk": sample["uk_version"],
            "h5_orig": h5["text"], "h5_tr": h5["translated"]}
    for key, run in RUNS.items():
        out = rep / f"logits_{key}.npz"
        if out.exists():
            print("  кеш:", out.name)
            continue
        t0 = time.time()
        tok, model = load_gemma(device, run)
        L = {}
        for name, s in sets.items():  # кожен набір зберігається окремо: перерваний запуск продовжує з наступного
            part = cdir / f"logits_{key}_{name}.npy"
            if part.exists():
                L[name] = np.load(part)
                continue
            L[name] = raw_logits([str(x) for x in s.fillna("").tolist()], tok, model, device)
            np.save(part, L[name])
            print(f"    {key}/{name}: {len(s)} текстів", flush=True)
        np.savez_compressed(out, **L)
        del model
        torch.cuda.empty_cache()
        print(f"  логіти {key}: {time.time() - t0:.0f} с", flush=True)

    # ключі для аналізу (без текстів корпусу)
    tv1[["set", "lang", "grp"]].to_csv(rep / "tv1_meta.csv", index=False, encoding="utf-8-sig")
    m2m[["set", "lang", "grp"]].to_csv(rep / "m2m_meta.csv", index=False, encoding="utf-8-sig")
    nat[["event", "sim", "ru_key", "uk_key", "ru_channel", "uk_channel"]].to_csv(rep / "nat_meta.csv", index=False, encoding="utf-8-sig")
    neutral[["id", "lang", "usage"]].to_csv(rep / "neutral_meta.csv", index=False, encoding="utf-8-sig")
    sample[["channel", "msg_id", "lang", "grp", "ref_label"]].to_csv(rep / "sample_meta.csv", index=False, encoding="utf-8-sig")
    h5[["channel", "msg_id", "lang", "grp"]].to_csv(rep / "h5_meta.csv", index=False, encoding="utf-8-sig")
    (rep / "run.json").write_text(json.dumps({"run": a.run, "mt": "nllb-200-distilled-600M", "models": RUNS, "fold": 0,
                                              "sizes": {k: int(len(v)) for k, v in sets.items()}, "h5_channels": h5_ch},
                                             ensure_ascii=False, indent=1), encoding="utf-8")
    print("Звіт:", rep)


if __name__ == "__main__":
    main()

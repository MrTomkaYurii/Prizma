"""Переклад для VPS без GPU: чи можна замінити NLLB-200 (transformers) на CTranslate2 int8?

Англомовний інтерфейс перекладає пости локальною моделлю NLLB-200 distilled 600M (prizma.service.translate).
На VPS немає відеокарти, тож порівнюємо на тих самих 30 реальних постах (15 uk + 15 ru, випадкові, seed 42,
200–1 500 знаків, з бази застосунку; фільтр статей не спрацював — у v1 13 постів Telegram і 17 статей сайтів) чотири варіанти:
  • fp32_cpu  — transformers, fp32, процесор — ОРІЄНТИР якості (той самий рушій, що й зараз, без стиснення);
  • bf16_cuda — transformers, bf16, відеокарта — як зараз у сервісі на десктопі (лише для швидкості й збігу);
  • ct2_int8_cpu — CTranslate2, ваги int8, процесор — кандидат для VPS;
  • ct2_int8_cuda — CTranslate2 int8_float16 на відеокарті (довідково).
Підготовка тексту однакова (поділ на речення й глосарій абревіатур — як у сервісі), декодування — 2 промені, ≤ 320 токенів.
Якість — chrF і BLEU (sacrebleu, корпусні) кожного варіанта проти fp32_cpu: це не «правильність перекладу»
(еталонного людського перекладу немає), а міра того, наскільки варіант відходить від нестиснутої моделі.
Плюс частка речень, перекладених дослівно так само, і ручний огляд 10 постів (samples.md: оригінал / fp32 / ct2).
Швидкість — с на пост (усі речення поста одним пакетом), холодний старт без кешу; пам'ять — приріст RSS процесу.

Правило (зафіксовано ДО підрахунку): ct2_int8_cpu придатний для VPS, якщо chrF проти fp32_cpu ≥ 85,
у ручному огляді щонайменше 9 з 10 постів без смислових розбіжностей з fp32, і на процесорі він щонайменше
вдвічі швидший за fp32_cpu.

    python research/08_app/translate_ct2.py --run translate_ct2_v1          # конвертує модель, якщо її ще немає
    python research/08_app/translate_ct2.py --run translate_ct2_v1 --no-cuda   # без відеокарти (напр. на VPS)
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sqlite3
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.service import translate as T  # noqa: E402
from prizma.service.live import newest_app_db  # noqa: E402


def sample_posts(n_per_lang: int = 15, seed: int = 42) -> list[dict]:
    con = sqlite3.connect(newest_app_db())
    cols = {r[1] for r in con.execute("PRAGMA table_info(news)")}
    kind = "AND (kind IS NULL OR kind != 'article')" if "kind" in cols else ""
    rows = con.execute(f"SELECT id, lang, text FROM news WHERE length(text) BETWEEN 200 AND 1500 {kind} ORDER BY id").fetchall()
    con.close()
    rnd = random.Random(seed)
    out = []
    for lg in ("uk", "ru"):
        pool = [r for r in rows if r[1] == lg and T.detect_lang(r[2]) == lg]
        out += [{"id": i, "lang": l, "text": t} for i, l, t in rnd.sample(pool, n_per_lang)]
    return out


def ensure_ct2() -> None:
    if (T.CT2_DIR / "model.bin").exists():
        return
    from ctranslate2.converters import TransformersConverter
    print(f"конвертую {T.MODEL} → {T.CT2_DIR} (int8)…", flush=True)
    TransformersConverter(T.MODEL).convert(str(T.CT2_DIR), quantization="int8", force=True)


def run_variant(name: str, backend: str, device: str, posts: list[dict]) -> dict:
    """Переклад усіх постів без кешу; повертає переклади по реченнях і час."""
    import torch
    if device == "cpu":
        torch.set_num_threads(os.cpu_count() or 4)
    proc = psutil.Process()
    rss0 = proc.memory_info().rss
    tr = T.Translator(device=device, backend=backend)  # _mt нижче йде повз кеш речень — міряємо холодний переклад
    t0 = time.time()
    tr._load()
    load_s = time.time() - t0
    rss_model = proc.memory_info().rss - rss0
    # прогрів (перший запуск ядер не рахуємо)
    tr._mt(["Тестове речення для прогріву."], "uk", "en")
    per_post, sents_out = [], []
    for p in posts:
        sents = [s for _, s in T.split(p["text"]) if s and re.search(r"[A-Za-zА-Яа-яІіЇїЄєҐґЁё]", s)]
        if device == "cuda" and backend == "hf":
            torch.cuda.synchronize()
        t = time.time()
        out = tr._mt(sents, p["lang"], "en")
        if device == "cuda" and backend == "hf":
            torch.cuda.synchronize()
        per_post.append(time.time() - t)
        sents_out.append(out)
    n_sent = sum(len(s) for s in sents_out)
    res = {"variant": name, "backend": backend, "device": device, "load_s": round(load_s, 1),
           "rss_model_mb": round(rss_model / 2**20), "s_per_post_mean": round(sum(per_post) / len(per_post), 3),
           "s_per_post_median": round(sorted(per_post)[len(per_post) // 2], 3),
           "sent_per_s": round(n_sent / sum(per_post), 2), "sentences": n_sent, "_sents": sents_out}
    print({k: v for k, v in res.items() if not k.startswith("_")}, flush=True)
    del tr
    if device == "cuda":
        torch.cuda.empty_cache()
    return res


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--no-cuda", action="store_true")
    a = ap.parse_args()
    out = REPORTS_DIR / "m8_app" / a.run
    if out.exists():
        sys.exit(f"{out} уже існує — нова назва запуску (--run …_v2), старі результати не перезаписуємо")
    import sacrebleu
    import torch
    posts = sample_posts()
    ensure_ct2()
    cuda = torch.cuda.is_available() and not a.no_cuda
    variants = [("fp32_cpu", "hf", "cpu"), ("ct2_int8_cpu", "ct2", "cpu")]
    if cuda:
        variants += [("bf16_cuda", "hf", "cuda"), ("ct2_int8_cuda", "ct2", "cuda")]
    res = {name: run_variant(name, b, d, posts) for name, b, d in variants}

    ref_sents = res["fp32_cpu"]["_sents"]
    ref_posts = [" ".join(s) for s in ref_sents]
    for name, r in res.items():
        hyp_posts = [" ".join(s) for s in r["_sents"]]
        r["chrF_vs_fp32"] = round(sacrebleu.corpus_chrf(hyp_posts, [ref_posts]).score, 1)
        r["BLEU_vs_fp32"] = round(sacrebleu.corpus_bleu(hyp_posts, [ref_posts]).score, 1)
        pairs = [(h, rf) for hs, rs in zip(r["_sents"], ref_sents) for h, rf in zip(hs, rs)]
        r["same_sentence_share"] = round(sum(h == rf for h, rf in pairs) / len(pairs), 3)
        for lg in ("uk", "ru"):
            idx = [i for i, p in enumerate(posts) if p["lang"] == lg]
            r[f"chrF_vs_fp32_{lg}"] = round(sacrebleu.corpus_chrf([hyp_posts[i] for i in idx], [[ref_posts[i] for i in idx]]).score, 1)
        r["speedup_vs_fp32_cpu"] = round(res["fp32_cpu"]["s_per_post_mean"] / r["s_per_post_mean"], 2)
    disk = sum(f.stat().st_size for f in T.CT2_DIR.rglob("*") if f.is_file())
    ct = res["ct2_int8_cpu"]
    summary = {
        "run": a.run, "date": time.strftime("%Y-%m-%d %H:%M"), "model": T.MODEL, "posts": len(posts),
        "posts_by_lang": {lg: sum(p["lang"] == lg for p in posts) for lg in ("uk", "ru")},
        "cpu": f"{psutil.cpu_count(logical=False)} ядер / {psutil.cpu_count()} потоків", "torch_threads": torch.get_num_threads(),
        "ct2_model_disk_mb": round(disk / 2**20), "decoding": "beam 2, max 320 tokens, речення, глосарій як у сервісі",
        "rule": "ct2_int8_cpu придатний, якщо chrF vs fp32 ≥ 85, ≥ 9/10 постів без смислових розбіжностей, ≥ 2× швидше за fp32_cpu",
        "auto_part": {"chrF_ok": ct["chrF_vs_fp32"] >= 85, "speed_ok": ct["speedup_vs_fp32_cpu"] >= 2},
        "variants": [{k: v for k, v in r.items() if not k.startswith("_")} for r in res.values()],
    }
    out.mkdir(parents=True)
    (out / "metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(out / "translations.jsonl", "w", encoding="utf-8") as f:
        for i, p in enumerate(posts):
            f.write(json.dumps({**p, **{n: " ".join(r["_sents"][i]) for n, r in res.items()}}, ensure_ascii=False) + "\n")
    # ручний огляд: 5 uk + 5 ru — перші з вибірки кожної мови
    pick = [i for i, p in enumerate(posts) if p["lang"] == "uk"][:5] + [i for i, p in enumerate(posts) if p["lang"] == "ru"][:5]
    md = [f"# Ручний огляд перекладу: fp32 (transformers) проти CTranslate2 int8 — {a.run}\n",
          "Для кожного поста: чи є смислова розбіжність ct2 з fp32 (так / ні) і коментар — заповнюється після перегляду.\n"]
    for k, i in enumerate(pick, 1):
        p = posts[i]
        md += [f"## {k}. `{p['id']}` ({p['lang']})\n", f"**Оригінал.** {p['text']}\n",
               f"**fp32_cpu.** {' '.join(res['fp32_cpu']['_sents'][i])}\n",
               f"**ct2_int8_cpu.** {' '.join(ct['_sents'][i])}\n", "**Розбіжність:** _\n"]
    (out / "samples.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

"""Тест перекладу (ядро роботи, гіпотеза H3): чи змінює детектор оцінку того самого змісту іншою мовою.

    python research/core/C3_translation_test/translation_test.py --run translation_v2   # 600 постів UNLP-тесту + 600 постів Telegram
    python research/core/C3_translation_test/translation_test.py --n-unlp 100 --n-tg 100 --run translation_probe2   # швидка проба

Пост перекладається uk→ru або ru→uk моделлю машинного перекладу NLLB-200 (не генеративна LLM), обидві версії
оцінюються тим самим детектором (Gemma 2-2B + LoRA, фолд 0, Платт, пороги). Якщо детектор оцінює зміст, а не мову,
оцінки мають збігатися. Міряємо:
  * Δk1 = k1(переклад) − k1(оригінал) окремо для напрямів uk→ru і ru→uk (очікування при мовному «ярлику»:
    uk→ru > 0, ru→uk < 0);
  * частку постів, у яких змінюється рішення «є хоч одна техніка»;
  * на UNLP (є мітки технік) — macro-F1 оригіналів vs перекладів (мітки технік від мови не залежать).
Звіт: reports/m1_translation/<run>/ — metrics.json, pairs.csv (для вибіркової перевірки якості перекладу автором).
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
from prizma.text.metrics import macro_f1  # noqa: E402
from prizma.text.infer import M2M, NLLB, NLLB_CODE as CODE, load_gemma, score, translate  # noqa: E402

MAX_CHARS = 1500  # довші пости NLLB перекладає гірше (обрізання 512 токенів) — у тест не беремо




def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Тест перекладу uk↔ru для детектора технік")
    ap.add_argument("--n-unlp", type=int, default=600)
    ap.add_argument("--n-tg", type=int, default=600)
    ap.add_argument("--run", required=True, help="назва запуску (нова для кожного експерименту) — існуючі результати не перезаписуються")
    ap.add_argument("--model-run", default=None,
                    help="H4: інша модель (папка в models/m1_text, фолд 0); калібрування й пороги — з її OOF фолду 0")
    ap.add_argument("--reuse-pairs", default=None, help="взяти тексти й переклади з pairs.csv попереднього запуску")
    ap.add_argument("--mt", choices=["nllb", "m2m100"], default="nllb", help="перекладач")
    ap.add_argument("--retranslate", action="store_true", help="з --reuse-pairs: ті самі тексти, але перекласти заново (--mt)")
    a = ap.parse_args()
    rng = np.random.default_rng(2026)
    device = torch.device("cuda")

    # ---- вибірки: порівну uk і ru ----
    d = unlp.load()
    te = d.test.assign(y=list(d.y_test))
    te = te[te["content"].str.len().between(40, MAX_CHARS)]
    u = pd.concat([g.sample(min(a.n_unlp // 2, len(g)), random_state=2026) for _, g in te.groupby("lang") if _ in CODE])
    u = u.assign(set="unlp", text=u["content"])

    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    tg = pd.read_sql("select p.channel, p.msg_id, p.text, c.grp from posts p join channels c on c.handle = p.channel "
                     "where length(p.text) between 40 and ?", src, params=(MAX_CHARS,))
    src.close()
    tg["lang"] = tg["text"].map(unlp.guess_lang)
    per = max(1, a.n_tg // 6)  # 3 групи × 2 мови
    t = pd.concat([g.sample(min(per, len(g)), random_state=2026) for _, g in tg.groupby(["grp", "lang"]) if _[1] in CODE])
    t = t.assign(set="telegram")
    s = pd.concat([u[["set", "lang", "text", "y"]], t[["set", "lang", "text", "grp"]]], ignore_index=True)
    print(f"Вибірка: UNLP {len(u)} (uk {int((u.lang == 'uk').sum())} / ru {int((u.lang == 'ru').sum())}), "
          f"Telegram {len(t)}")

    # ---- переклад (або ті самі пари з попереднього запуску — для чесного порівняння моделей) ----
    if a.reuse_pairs:
        pairs = pd.read_csv(a.reuse_pairs)
        te_all = d.test.assign(y=list(d.y_test)).set_index("content")["y"].to_dict()
        pairs["y"] = [te_all.get(t) if st == "unlp" else None for st, t in zip(pairs["set"], pairs["text"])]
        s = pairs
        print(f"Пари з {a.reuse_pairs}: {len(s)}")
    if not a.reuse_pairs or a.retranslate:
        s["translated"] = ""
        for src_l, tgt_l in (("uk", "ru"), ("ru", "uk")):
            m = s["lang"] == src_l
            s.loc[m, "translated"] = translate(s.loc[m, "text"].tolist(), src_l, tgt_l, device, mt=a.mt)

    # ---- оцінка тим самим детектором ----
    if a.model_run:
        # калібрування Платта й пороги — з OOF фолду 0 самої моделі (так само для базової моделі при порівнянні)
        z = np.load(REPORTS_DIR / "m1_text" / a.model_run / "logits.npz")
        f0 = ~np.isnan(z["oof"]).any(1)
        calib = pp.fit_platt(z["oof"][f0], d.y_train[f0])
        th = pp.tune_thresholds(d.y_train[f0], pp.apply_platt(z["oof"][f0], calib))
        tok, model = load_gemma(device, a.model_run)
        res_model = a.model_run
    else:
        post = json.loads((REPORTS_DIR / "m1_text" / "postprocess_Gemma_2-2B_plus_LoRA.json").read_text(encoding="utf-8"))
        calib = np.stack([post["platt_a"], post["platt_b"]], axis=1)
        th = np.array(post["thresholds"])
        tok, model = load_gemma(device)
        res_model = "gemma2_2b_lora_v1_fold0"
    P0 = score(s["text"].tolist(), tok, model, calib, device)
    P1 = score(s["translated"].tolist(), tok, model, calib, device)
    s["k1_orig"], s["k1_tr"] = P0.max(1), P1.max(1)
    s["det_orig"], s["det_tr"] = (P0 >= th).any(1), (P1 >= th).any(1)
    s["delta"] = s["k1_tr"] - s["k1_orig"]

    res = {"run": a.run, "mt": M2M if a.mt == "m2m100" else NLLB, "detector": res_model}
    for set_name, g in s.groupby("set"):
        for lang, gg in g.groupby("lang"):
            key = f"{set_name}_{lang}_to_{'ru' if lang == 'uk' else 'uk'}"
            dl = gg["delta"].to_numpy()
            boot = [rng.choice(dl, len(dl)).mean() for _ in range(2000)]
            res[key] = {"n": int(len(gg)), "mean_delta_k1": round(float(dl.mean()), 4),
                        "ci90": [round(float(np.quantile(boot, .05)), 4), round(float(np.quantile(boot, .95)), 4)],
                        "decision_flip_share": round(float((gg["det_orig"] != gg["det_tr"]).mean()), 3),
                        "k1_orig_mean": round(float(gg["k1_orig"].mean()), 4)}
    # macro-F1 на UNLP: оригінали vs переклади (мітки технік не залежать від мови)
    um = (s["set"] == "unlp").to_numpy()
    Y = np.stack([np.asarray(v) for v in s.loc[um, "y"]])
    res["unlp_macro_f1_orig"] = round(float(macro_f1(Y, (P0[um] >= th).astype(int))), 4)
    res["unlp_macro_f1_translated"] = round(float(macro_f1(Y, (P1[um] >= th).astype(int))), 4)
    if "grp" in s:
        tgm = s[s["set"] == "telegram"]
        res["telegram_by_group"] = {f"{g}_{l}": round(float(x["delta"].mean()), 4) for (g, l), x in tgm.groupby(["grp", "lang"])}

    rep = REPORTS_DIR / "m1_translation" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    s.drop(columns=["y"], errors="ignore").sample(frac=1, random_state=2026).round(4).to_csv(rep / "pairs.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(f"Звіт: {rep}")


if __name__ == "__main__":
    main()

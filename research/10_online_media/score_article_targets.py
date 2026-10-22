"""Політичний шар для статей сайтів: класифікатор мішені, тону й наративів (ансамбль 5 фолдів
targets_xlmr_claude_aug_v2, навчений на постах Telegram) → таблиця article_target_scores в analysis.sqlite.

    python research/10_online_media/score_article_targets.py                          # усі статті (≈ 85 тис.)
    python research/10_online_media/score_article_targets.py --keys <csv з channel,msg_id>   # лише вибірка (перевірка перенесення)

Одиниця — **лід статті**: заголовок + перші 1 000 символів тексту (lead()). Модель навчалася на постах (≤ 384 токени,
мітки — на перших 600 символах), тож лід за обсягом і жанром найближчий до поста; повна стаття не влазить у вікно
моделі, а абзацне оцінювання (≈ 10 абзаців на статтю × 5 фолдів) — на порядок довше. Обмеження: мішені й наративи
в глибині статті (колонки, аналітика) лід може пропустити — це перевіряє article_targets_eval.py.
Колонки: relevant_p, narr_p (= max N), N1…N10 (середнє фолдів), для A1…A10 — _none/_neg/_neu/_pos; model = <run>_ens_lead.
Продовжує з місця зупинки (пропускає вже оцінені статті).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "research" / "07_political_layer"))
from prizma.annotate.political import ACTORS, NARRATIVES  # noqa: E402
from prizma.config import MODELS_DIR, PRIZMA_HOME  # noqa: E402
from train_targets import TargetModel, predict  # noqa: E402

WEB_DB = PRIZMA_HOME / "data" / "web" / "articles.sqlite"
ANALYSIS_DB = PRIZMA_HOME / "data" / "analysis.sqlite"
SUF = ["none", "neg", "neu", "pos"]
LEAD_CHARS = 1000


def lead(title: str | None, text: str | None, n: int = LEAD_CHARS) -> str:
    """Заголовок + перші n символів тексту (пробіли нормалізовано) — та сама одиниця для розмітки й оцінювання."""
    t = re.sub(r"\s+", " ", text or "").strip()
    return ((title or "").strip() + "\n" + t[:n]).strip()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-run", default="targets_xlmr_claude_aug_v2")
    ap.add_argument("--keys", default="", help="CSV з колонками channel,msg_id — оцінити лише їх")
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--limit", type=int, default=0, help="лише для перевірки")
    a = ap.parse_args()
    mdir = MODELS_DIR / "m7_political" / a.model_run
    cfg = json.loads((mdir / "config.json").read_text(encoding="utf-8"))
    weights = sorted(mdir.glob("fold*.pt"))
    tag = f"{a.model_run}_ens_lead"

    web = sqlite3.connect(f"file:{WEB_DB}?mode=ro", uri=True)
    rows = web.execute("SELECT channel, msg_id, title, text FROM posts WHERE length(COALESCE(text,'')) >= 200").fetchall()
    web.close()
    if a.keys:
        k = pd.read_csv(a.keys)
        want = set(zip(k.channel, k.msg_id.astype("int64")))
        rows = [r for r in rows if (r[0], int(r[1])) in want]
    if a.limit:
        rows = rows[:a.limit]
    out = sqlite3.connect(ANALYSIS_DB)
    ncols = ", ".join(f"{n} REAL" for n in NARRATIVES)
    acols = ", ".join(f"{ac}_{s} REAL" for ac in ACTORS for s in SUF)
    out.execute(f"CREATE TABLE IF NOT EXISTS article_target_scores (channel TEXT, msg_id INTEGER, model TEXT, "
                f"relevant_p REAL, narr_p REAL, {ncols}, {acols}, scored_at TEXT, PRIMARY KEY (channel, msg_id, model))")
    done = set(out.execute("SELECT channel, msg_id FROM article_target_scores WHERE model=?", (tag,)).fetchall())
    rows = [(c, m, lead(t, x)) for c, m, t, x in rows if (c, m) not in done]
    print(f"До оцінювання: {len(rows)} статей (уже є {len(done)}); ваги: {[w.name for w in weights]}", flush=True)
    if not rows:
        return
    device = torch.device("cuda")
    tok = AutoTokenizer.from_pretrained(cfg["model_name"])
    model = TargetModel(cfg["model_name"], grad_ckpt=False).to(device)
    states = [torch.load(w, map_location="cpu") for w in weights]
    rows.sort(key=lambda r: len(r[2]))
    t0 = time.time()
    chunk = 4096
    for s in range(0, len(rows), chunk):
        part = rows[s:s + chunk]
        enc = tok([r[2] for r in part], truncation=True, max_length=cfg["max_len"])
        outs = []
        for st in states:   # ансамбль фолдів: середнє ймовірностей
            model.load_state_dict(st)
            outs.append(predict(model, enc, list(range(len(part))), a.batch_size, tok.pad_token_id, device, True))
        pr, pn, pa = (sum(o[j] for o in outs) / len(outs) for j in range(3))
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        recs = [(c, m, tag, float(pr[i]), float(pn[i].max()), *map(float, pn[i]), *map(float, pa[i].ravel()), now)
                for i, (c, m, _) in enumerate(part)]
        out.executemany(f"INSERT OR REPLACE INTO article_target_scores VALUES ({','.join('?' * len(recs[0]))})", recs)
        out.commit()
        el = time.time() - t0
        print(f"  {s + len(part)}/{len(rows)} · {el:.0f} с · залишилось ≈ {el / (s + len(part)) * (len(rows) - s - len(part)) / 60:.0f} хв", flush=True)
    out.close()


if __name__ == "__main__":
    main()

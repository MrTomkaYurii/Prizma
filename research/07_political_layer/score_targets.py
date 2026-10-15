"""Оцінює всі пости Telegram (довжина ≥ 20) власним класифікатором політичного шару (ваги фолду 0).

Результат — таблиця target_scores у PRIZMA_HOME/data/analysis.sqlite:
channel, msg_id, model, lang, relevant_p, narr_p (імовірність «є наратив» = максимум N1…N10),
для кожного актора A1…A10: <A>_none, <A>_neg, <A>_neu, <A>_pos (сума = 1).

Запуск:  python research/07_political_layer/score_targets.py --model-run targets_xlmr_v1
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from transformers import AutoTokenizer

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prizma.annotate.political import ACTORS  # noqa: E402
from prizma.config import MODELS_DIR, PRIZMA_HOME  # noqa: E402
from prizma.data.unlp import guess_lang  # noqa: E402
from train_targets import TargetModel, batches, predict  # noqa: E402

POSTS_DB = PRIZMA_HOME / "data" / "telegram" / "posts.sqlite"
ANALYSIS_DB = PRIZMA_HOME / "data" / "analysis.sqlite"
SUF = ["none", "neg", "neu", "pos"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-run", required=True)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--limit", type=int, default=0, help="лише для перевірки")
    ap.add_argument("--ensemble", action="store_true", help="середнє ймовірностей усіх fold*.pt (тег моделі <run>_ens)")
    a = ap.parse_args()
    mdir = MODELS_DIR / "m7_political" / a.model_run
    cfg = json.loads((mdir / "config.json").read_text(encoding="utf-8"))
    weights = sorted(mdir.glob("fold*.pt")) if a.ensemble else [mdir / "fold0.pt"]
    model_tag = f"{a.model_run}_ens" if a.ensemble else f"{a.model_run}_fold0"

    con = sqlite3.connect(POSTS_DB)
    rows = con.execute("SELECT channel, msg_id, text FROM posts WHERE length(text) >= 20").fetchall()
    con.close()
    if a.limit:
        rows = rows[:a.limit]
    out = sqlite3.connect(ANALYSIS_DB)
    cols = ", ".join(f"{ac}_{s} REAL" for ac in ACTORS for s in SUF)
    out.execute(f"CREATE TABLE IF NOT EXISTS target_scores (channel TEXT, msg_id INTEGER, model TEXT, lang TEXT, "
                f"relevant_p REAL, narr_p REAL, {cols}, scored_at TEXT, PRIMARY KEY (channel, msg_id, model))")
    done = {(c, m) for c, m in out.execute("SELECT channel, msg_id FROM target_scores WHERE model=?", (model_tag,))}
    rows = [r for r in rows if (r[0], r[1]) not in done]
    print(f"До оцінювання: {len(rows)} постів (уже є {len(done)})", flush=True)
    if not rows:
        return

    device = torch.device("cuda")
    tok = AutoTokenizer.from_pretrained(cfg["model_name"])
    model = TargetModel(cfg["model_name"], grad_ckpt=False).to(device)
    states = [torch.load(w, map_location="cpu") for w in weights]
    print(f"Ваги: {[w.name for w in weights]}", flush=True)
    rows.sort(key=lambda r: len(r[2]))  # схожі довжини в батчі — менше паддингу
    t0 = time.time()
    chunk = 4096
    for s in range(0, len(rows), chunk):
        part = rows[s:s + chunk]
        enc = tok([r[2] for r in part], truncation=True, max_length=cfg["max_len"])
        outs = []
        for st in states:  # ансамбль фолдів: середнє ймовірностей
            model.load_state_dict(st)
            outs.append(predict(model, enc, list(range(len(part))), a.batch_size, tok.pad_token_id, device, True))
        pr, pn, pa = (sum(o[j] for o in outs) / len(outs) for j in range(3))
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        recs = [(c, m, model_tag, guess_lang(t), float(pr[i]), float(pn[i].max()), *map(float, pa[i].ravel()), now)
                for i, (c, m, t) in enumerate(part)]
        out.executemany(f"INSERT OR REPLACE INTO target_scores VALUES ({','.join('?' * len(recs[0]))})", recs)
        out.commit()
        print(f"  {s + len(part)}/{len(rows)} · {time.time() - t0:.0f} с", flush=True)
    out.close()


if __name__ == "__main__":
    main()

"""Конвеєр обробки зображень постів.

Кроки (кожен кешується в таблиці images, повторний запуск обробляє лише нове):
  1. download   — завантаження зображень за photo_url у PRIZMA_HOME/data/telegram/media/<канал>/<номер>.jpg;
  2. hash       — перцептивні хеші PDQ (алгоритм Meta, 256 біт) і pHash (64 біти);
  3. ocr        — розпізнавання тексту на зображенні (EasyOCR, українська + російська + англійська);
  4. clip       — косинусна подібність ембедінгів зображення і підпису (SigLIP 2, багатомовна модель).
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from prizma.collect import store

SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
    channel TEXT NOT NULL,
    msg_id INTEGER NOT NULL,
    path TEXT,                 -- відносно PRIZMA_HOME/data/telegram
    width INTEGER, height INTEGER,
    pdq TEXT,                  -- PDQ-хеш (64 шістнадцяткові символи = 256 біт)
    pdq_quality INTEGER,       -- якість хешу PDQ (0–100; < 50 — малоінформативне зображення)
    phash TEXT,                -- pHash (16 шістнадцяткових символів = 64 біти)
    ocr_text TEXT,             -- розпізнаний текст
    ocr_chars INTEGER,         -- кількість розпізнаних символів
    clip_sim REAL,             -- подібність «зображення — підпис» (SigLIP 2)
    PRIMARY KEY (channel, msg_id)
);
"""
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}


def connect() -> sqlite3.Connection:
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def _set(con, ch, mid, **f):
    con.execute("INSERT OR IGNORE INTO images (channel, msg_id) VALUES (?, ?)", (ch, mid))
    con.execute(f"UPDATE images SET {', '.join(f'{k}=?' for k in f)} WHERE channel=? AND msg_id=?",
                list(f.values()) + [ch, mid])


# ---------------- 1. Завантаження ----------------
def download(con, pause: float = 0.3, log=print) -> int:
    rows = con.execute("""SELECT p.channel, p.msg_id, p.photo_url FROM posts p
                          LEFT JOIN images i ON i.channel = p.channel AND i.msg_id = p.msg_id
                          WHERE p.photo_url IS NOT NULL AND (i.path IS NULL)""").fetchall()
    n = 0
    for ch, mid, url in rows:
        rel = Path("media") / ch / f"{mid}.jpg"
        dst = store.TG_DIR / rel
        try:
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                r = requests.get(url, headers=UA, timeout=30); r.raise_for_status()
                dst.write_bytes(r.content); time.sleep(pause)
            from PIL import Image
            with Image.open(dst) as im:
                w, h = im.size
            _set(con, ch, mid, path=str(rel).replace("\\", "/"), width=w, height=h)
            n += 1
        except Exception as e:
            log(f"  {ch}/{mid}: {type(e).__name__}")
    con.commit()
    return n


# ---------------- 2. Перцептивні хеші ----------------
def compute_hashes(con) -> int:
    import imagehash
    import pdqhash
    from PIL import Image

    rows = con.execute("SELECT channel, msg_id, path FROM images WHERE path IS NOT NULL AND pdq IS NULL").fetchall()
    for ch, mid, rel in rows:
        try:
            im = Image.open(store.TG_DIR / rel).convert("RGB")
        except OSError:  # порожній або обірваний файл (перерваний збір) не повинен зупиняти конвеєр
            continue
        vec, q = pdqhash.compute(np.asarray(im))
        bits = "".join(str(int(b)) for b in vec)
        pdq = f"{int(bits, 2):064x}"
        _set(con, ch, mid, pdq=pdq, pdq_quality=int(q), phash=str(imagehash.phash(im)))
    con.commit()
    return len(rows)


def hamming_hex(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def near_duplicates(img: pd.DataFrame, max_dist: int = 31) -> pd.DataFrame:
    """Пари зображень з PDQ-відстанню ≤ max_dist (рекомендований Meta поріг для «того самого» зображення — 31 з 256 біт).

    img: channel, msg_id, date, pdq, pdq_quality. Пари з малоінформативними хешами (якість < 50) відкидаються.
    """
    d = img[(img["pdq"].notna()) & (img["pdq_quality"] >= 50)].reset_index(drop=True)
    H = np.array([[int(c, 16) for c in h] for h in d["pdq"]], dtype=np.uint8)  # 64 «ніблів» по 4 біти
    bits = np.unpackbits(H[:, :, None], axis=2)[:, :, 4:].reshape(len(d), -1)  # [n, 256]
    rows = []
    for i in range(len(d)):
        dist = (bits[i + 1:] != bits[i]).sum(1)
        for j in np.where(dist <= max_dist)[0] + i + 1:
            rows.append((i, j, int(dist[j - i - 1])))
    out = []
    for i, j, dist in rows:
        a, b = d.loc[i], d.loc[j]
        first, second = (a, b) if a["date"] <= b["date"] else (b, a)
        out.append({"ch_first": first["channel"], "msg_first": first["msg_id"], "date_first": first["date"],
                    "ch_second": second["channel"], "msg_second": second["msg_id"], "date_second": second["date"],
                    "pdq_dist": dist, "lag_hours": (second["date"] - first["date"]).total_seconds() / 3600})
    return pd.DataFrame(out)


# ---------------- 3. OCR ----------------
def run_ocr(con, gpu: bool | None = None, log=print) -> int:
    import easyocr
    import torch

    gpu = torch.cuda.is_available() if gpu is None else gpu
    reader = easyocr.Reader(["uk", "ru", "en"], gpu=gpu, verbose=False)
    rows = con.execute("SELECT channel, msg_id, path FROM images WHERE path IS NOT NULL AND ocr_text IS NULL").fetchall()
    t0 = time.time()
    for k, (ch, mid, rel) in enumerate(rows, 1):
        res = reader.readtext(str(store.TG_DIR / rel), detail=1, paragraph=False)
        txt = " ".join(t for _, t, conf in res if conf >= 0.4)
        _set(con, ch, mid, ocr_text=txt, ocr_chars=len(txt))
        if k % 50 == 0:
            con.commit(); log(f"  OCR: {k}/{len(rows)} ({time.time() - t0:.0f} с)")
    con.commit()
    return len(rows)


# ---------------- 4. Подібність «зображення — підпис» ----------------
def run_clip(con, model_name: str = "google/siglip2-base-patch16-224", batch: int = 16, log=print) -> int:
    """Косинусна подібність ембедінгів зображення і тексту поста багатомовною моделлю SigLIP 2 (без донавчання)."""
    import torch
    from PIL import Image
    from transformers import AutoModel, AutoProcessor

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModel.from_pretrained(model_name).to(dev).eval()
    proc = AutoProcessor.from_pretrained(model_name)
    rows = con.execute("""SELECT i.channel, i.msg_id, i.path, p.text FROM images i JOIN posts p
                          ON p.channel = i.channel AND p.msg_id = i.msg_id
                          WHERE i.path IS NOT NULL AND i.clip_sim IS NULL AND length(p.text) >= 20""").fetchall()
    for s in range(0, len(rows), batch):
        part = rows[s:s + batch]
        ims = [Image.open(store.TG_DIR / r[2]).convert("RGB") for r in part]
        txt = [r[3][:300] for r in part]
        with torch.no_grad():
            inp = proc(text=txt, images=ims, padding="max_length", truncation=True, max_length=64, return_tensors="pt").to(dev)
            out = model(**inp)
            ie = torch.nn.functional.normalize(out.image_embeds, dim=-1)
            te = torch.nn.functional.normalize(out.text_embeds, dim=-1)
            sims = (ie * te).sum(-1).cpu().numpy()
        for r, v in zip(part, sims):
            _set(con, r[0], r[1], clip_sim=float(v))
        con.commit()
    return len(rows)


def load_images() -> pd.DataFrame:
    con = connect()
    df = pd.read_sql("""SELECT i.*, p.date, p.text, p.fwd_from, c.grp, c.title FROM images i
                        JOIN posts p ON p.channel = i.channel AND p.msg_id = i.msg_id
                        LEFT JOIN channels c ON c.handle = i.channel""", con)
    con.close()
    df["date"] = pd.to_datetime(df["date"], utc=True, format="ISO8601")
    return df

"""Обробка фото з Telegram (модуль 4) на повному архіві: реєстрація → PDQ-хеші → (за бажанням) OCR.

    python research/05_images/process_images.py            # реєстрація фото, зібраних через API, і хеші PDQ (хвилини)
    python research/05_images/process_images.py --ocr      # + розпізнавання тексту на фото (години — краще на ніч)

Фото, зібрані через API, лежать у posts.photo_path; конвеєр prizma.images.pipeline раніше реєстрував лише ті,
що скачував сам за photo_url (веб-режим). Повторний запуск обробляє лише нове.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.collect import store  # noqa: E402
from prizma.images import pipeline as ip  # noqa: E402


def register_api_photos(con, log=print) -> int:
    """Додає в images фото з posts.photo_path, яких там ще немає (шлях, розміри)."""
    from PIL import Image

    rows = con.execute("""SELECT p.channel, p.msg_id, p.photo_path FROM posts p
                          LEFT JOIN images i ON i.channel = p.channel AND i.msg_id = p.msg_id
                          WHERE p.photo_path IS NOT NULL AND i.path IS NULL""").fetchall()
    n, bad = 0, 0
    for ch, mid, rel in rows:
        rel = rel.replace("\\", "/")
        f = store.TG_DIR / rel
        try:
            with Image.open(f) as im:
                w, h = im.size
            ip._set(con, ch, mid, path=rel, width=w, height=h)
            n += 1
        except Exception:
            bad += 1
        if (n + bad) % 5000 == 0:
            con.commit(); log(f"  зареєстровано {n} (пошкоджених/відсутніх {bad})")
    con.commit()
    log(f"Реєстрація: {n} фото, пропущено {bad}")
    return n


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Обробка фото з Telegram")
    ap.add_argument("--ocr", action="store_true", help="також OCR (довго)")
    a = ap.parse_args()

    con = ip.connect()
    t0 = time.time()
    register_api_photos(con)
    print(f"Хеші PDQ: {ip.compute_hashes(con)} фото ({time.time() - t0:.0f} с від початку)")
    if a.ocr:
        print(f"OCR: {ip.run_ocr(con)} фото ({(time.time() - t0) / 60:.0f} хв від початку)")
    print("Готово.")


if __name__ == "__main__":
    main()

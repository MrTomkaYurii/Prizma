# 03 · Збір постів з Telegram

**Мета.** Власний корпус україномовних і російськомовних новинних каналів з еталонними мітками джерел.

**Реєстр.** `configs/sources/channels_seed.csv` — 28 каналів: 15 білий список ІМІ / 6 переліки СБУ/РНБО / 7 без мітки.
Еталонні мітки — зовнішні (ІМІ, СБУ/РНБО), не наші.

## Що зроблено
- Telethon (вхід за QR, `--login-qr`) + веб-режим t.me/s для проби без ключів (`src/prizma/collect`).
- База `C:\prizma\data\telegram\posts.sqlite` (не в git): ≈ 95 тис. постів (02–10.2026), 51 897 фото.
- Пробна вибірка (web, ~50 постів/канал): AUC каналів 0,94; **вперше помічено мовний зсув +0,13** — рос.
  неманіпулятивні пости мали вищий k1. Це стало початком ядра роботи (core).

## Як запустити
```
python research/03_collection/collect_telegram.py --login-qr          # вхід (один раз)
python research/03_collection/collect_telegram.py --days 90 --media   # збір з фото
python research/03_collection/build_notebook_m2.py                    # ноутбук 02
```
Одночасно — лише один збір (інакше «database is locked»). Ключі — у `.env`, сесія — у `C:\prizma\secrets` (не в git).
Інструкція: `docs/guides/04_telegram_collection.md`.

## Звіти
`reports/m2_collection/`; ноутбук `notebooks/02_telegram_collection.ipynb`.

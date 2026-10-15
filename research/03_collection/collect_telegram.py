"""Збір постів з Telegram-каналів реєстру (модуль 2).

Перший запуск (вхід в акаунт; вводите номер телефону й код з застосунку Telegram):
    python research/03_collection/collect_telegram.py --login

Повний збір за останні 90 днів для всіх каналів реєстру (з фото):
    python research/03_collection/collect_telegram.py --days 90 --media

Лише одна група каналів:
    python research/03_collection/collect_telegram.py --group official_list --days 30

Пробна вибірка без ключів (останні ≈ 60 постів кожного каналу з публічної сторінки t.me/s):
    python research/03_collection/collect_telegram.py --web-sample --pages 3
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.collect import store, web  # noqa: E402
from prizma.collect.registry import load_registry  # noqa: E402


def web_sample(handles, reg, pages: int):
    con = store.connect()
    for h in handles:
        r = reg.loc[h]
        try:
            info, posts = web.fetch_recent(h, pages=pages)
        except Exception as e:
            print(f"  {h}: помилка — {e}"); continue
        store.upsert_channel(con, h, title=r["title"], grp=r["group"],
                             ref_label=r["ref_label"] or None, subscribers=info.get("subscribers"), checked_at=store.now())
        for p in posts:
            p["collected_at"] = store.now()
        store.insert_posts(con, posts)
        last = max((p["date"] for p in posts), default="—")
        print(f"  {h:16s} постів: {len(posts):3d}; підписників: {info.get('subscribers')}; останній пост: {last[:10]}")
        time.sleep(1.0)
    con.close()


async def _login_qr(telegram):
    """Вхід через QR-код: Telegram → Налаштування → Пристрої → «Підключити пристрій» → навести камеру на QR.

    Не потребує коду підтвердження. QR діє ≈ 30 с, тому оновлюється щохвилини. Картинка з QR — це тимчасовий
    ключ входу, тож вона лежить у SECRETS_DIR і видаляється одразу після входу.
    """
    import getpass
    import os

    import qrcode
    from telethon.errors import SessionPasswordNeededError

    c = telegram.make_client()
    await c.connect()
    try:
        if not await c.is_user_authorized():
            import datetime as dt
            qr = await c.qr_login()
            pngs = []
            print("Відкрийте Telegram на телефоні: Налаштування → Пристрої → «Підключити пристрій»\n"
                  "і одразу наведіть камеру на QR-код у вікні, що відкрилося.")
            try:
                for n in range(1, 30):
                    png = telegram.SECRETS_DIR / f"login_qr_{n}.png"  # новий файл: переглядач не покаже старий QR
                    qrcode.make(qr.url).save(png); pngs.append(png)
                    os.startfile(png)  # відкриває картинку у стандартному переглядачі Windows
                    left = (qr.expires - dt.datetime.now(dt.timezone.utc)).total_seconds()
                    print(f"QR №{n} дійсний ≈ {left:.0f} с. Скануйте саме останнє вікно; попередні можна закривати.")
                    try:
                        await qr.wait(timeout=max(left - 2, 5))
                        break
                    except asyncio.TimeoutError:
                        await qr.recreate()
                    except SessionPasswordNeededError:
                        await c.sign_in(password=getpass.getpass("Хмарний пароль Telegram (символи не видно): "))
                        break
            finally:
                for p in pngs:
                    p.unlink(missing_ok=True)
        me = await c.get_me()
        print(f"Вхід виконано: {me.first_name}. Сесію збережено в {telegram.SECRETS_DIR}")
    finally:
        await c.disconnect()


def main():
    ap = argparse.ArgumentParser(description="Модуль 2: збір постів з Telegram")
    ap.add_argument("--login", action="store_true", help="лише вхід в акаунт і створення сесії")
    ap.add_argument("--login-qr", action="store_true",
                    help="вхід через QR-код (якщо код підтвердження не приходить): відсканувати в застосунку Telegram")
    ap.add_argument("--days", type=int, default=90, help="глибина першого збору, днів")
    ap.add_argument("--media", action="store_true", help="завантажувати фото")
    ap.add_argument("--group", choices=["imi_white", "official_list", "unlabeled"], help="лише одна група каналів")
    ap.add_argument("--channels", help="конкретні канали через кому")
    ap.add_argument("--web-sample", action="store_true", help="пробна вибірка з t.me/s без ключів")
    ap.add_argument("--pages", type=int, default=3, help="сторінок t.me/s на канал (≈ 20 постів кожна)")
    a = ap.parse_args()

    reg = load_registry().set_index("handle")
    handles = list(reg.index)
    if a.group:
        handles = [h for h in handles if reg.loc[h, "group"] == a.group]
    if a.channels:
        handles = [h.strip().lstrip("@") for h in a.channels.split(",")]

    if a.web_sample:
        print(f"Пробна вибірка з t.me/s: {len(handles)} каналів")
        web_sample(handles, reg, a.pages)
        print(f"Готово: {store.DB_PATH}")
        return

    from prizma.collect import telegram  # імпорт тут, щоб веб-режим не вимагав Telethon

    if a.login:
        async def _login():
            c = telegram.make_client(); await c.start()
            me = await c.get_me(); print(f"Вхід виконано: {me.first_name}. Сесію збережено в {telegram.SECRETS_DIR}")
            await c.disconnect()
        asyncio.run(_login())
        return
    if a.login_qr:
        asyncio.run(_login_qr(telegram))
        return
    print(f"Збір через Telegram API: {len(handles)} каналів, глибина {a.days} днів, фото: {'так' if a.media else 'ні'}")
    asyncio.run(telegram.collect_all(handles, days=a.days, media=a.media))
    print(f"Готово: {store.DB_PATH}")


if __name__ == "__main__":
    main()

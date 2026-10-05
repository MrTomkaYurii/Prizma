"""Основний збирач постів через офіційний клієнтський API Telegram (бібліотека Telethon).

Як це працює:
  1. Ключі api_id і api_hash (з my.telegram.org) читаються з файлу .env — у код і git вони не потрапляють.
  2. Під час першого запуску Telegram надсилає код підтвердження в застосунок; його вводить власник акаунта.
     Після цього файл сесії зберігається в PRIZMA_HOME/secrets/ і наступні запуски не потребують входу.
  3. Для кожного каналу з реєстру завантажуються пости за останні N днів (перший запуск) або лише нові
     (наступні запуски — продовження з останнього збереженого номера повідомлення).
  4. Telethon сам чекає, якщо Telegram просить сповільнитися (FloodWait), а між каналами робиться пауза.
"""
from __future__ import annotations

import asyncio
import os
from datetime import datetime, timedelta, timezone

from telethon import TelegramClient
from telethon.tl.types import MessageMediaPhoto, PeerChannel

from prizma.config import PRIZMA_HOME
from prizma.collect import store

SECRETS_DIR = PRIZMA_HOME / "secrets"


def make_client() -> TelegramClient:
    api_id, api_hash = os.environ.get("TG_API_ID"), os.environ.get("TG_API_HASH")
    if not api_id or not api_hash:
        raise RuntimeError("Не задано TG_API_ID і TG_API_HASH у файлі .env (див. .env.example).")
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    client = TelegramClient(str(SECRETS_DIR / "prizma_session"), int(api_id), api_hash)
    client.flood_sleep_threshold = 120  # автоматично чекати, якщо Telegram просить паузу до 2 хв
    return client


async def _fwd_source(client, msg, cache: dict) -> str | None:
    """Звідки переслано пост: handle каналу-джерела або його числовий id."""
    f = msg.fwd_from
    if f is None:
        return None
    if isinstance(f.from_id, PeerChannel):
        cid = f.from_id.channel_id
        if cid not in cache:
            try:
                ent = await client.get_entity(f.from_id)
                cache[cid] = getattr(ent, "username", None) or f"id{cid}"
            except Exception:
                cache[cid] = f"id{cid}"
        return cache[cid]
    return f.from_name or "user"


async def collect_channel(client, con, handle: str, days: int, media: bool, log=print) -> int:
    ent = await client.get_entity(handle)
    store.upsert_channel(con, handle, channel_id=ent.id, title=getattr(ent, "title", handle), checked_at=store.now())
    last_id = store.last_msg_id(con, handle, source="api")
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows, cache = [], {}
    async for msg in client.iter_messages(ent, min_id=last_id):
        if last_id == 0 and msg.date < since:
            break
        is_photo = isinstance(msg.media, MessageMediaPhoto)
        if not (msg.message or is_photo):
            continue
        photo_path = None
        if media and is_photo:
            dst = store.MEDIA_DIR / handle / f"{msg.id}.jpg"
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                await msg.download_media(file=str(dst))
            photo_path = str(dst.relative_to(store.TG_DIR))
        rows.append({
            "channel": handle, "msg_id": msg.id, "date": msg.date.astimezone(timezone.utc).isoformat(timespec="seconds"),
            "text": msg.message or "", "views": msg.views, "forwards": msg.forwards,
            "fwd_from": await _fwd_source(client, msg, cache), "has_photo": int(is_photo), "photo_path": photo_path,
            "grouped_id": msg.grouped_id, "source": "api", "collected_at": store.now(),
        })
        if len(rows) >= 500:
            store.insert_posts(con, rows); rows = []
    store.insert_posts(con, rows)
    n = con.execute("SELECT COUNT(*) FROM posts WHERE channel=? AND source='api'", (handle,)).fetchone()[0]
    log(f"  {handle}: у базі {n} постів (API)")
    return n


async def collect_all(handles: list[str], days: int = 90, media: bool = False, pause: float = 3.0, log=print):
    from prizma.collect.registry import load_registry

    reg = load_registry().set_index("handle")
    con = store.connect()
    client = make_client()
    await client.start()  # при першому запуску запитає номер телефону й код (вводить власник акаунта)
    try:
        for h in handles:
            if h in reg.index:
                r = reg.loc[h]
                store.upsert_channel(con, h, grp=r["group"], ref_label=r["ref_label"] or None)
            try:
                await collect_channel(client, con, h, days, media, log)
            except Exception as e:  # канал видалено, приватний тощо — не зупиняємо весь збір
                log(f"  {h}: помилка — {type(e).__name__}: {e}")
            await asyncio.sleep(pause)
    finally:
        await client.disconnect()
        con.close()

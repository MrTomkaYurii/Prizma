"""Сховище зібраних постів: база SQLite у PRIZMA_HOME/data/telegram/posts.sqlite.

Чому SQLite: один файл, не потребує сервера, підтримує SQL-запити, легко читається з pandas.
Для MVP з кількома десятками каналів цього більш ніж достатньо; згодом дані переносяться в PostgreSQL.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from prizma.config import DATA_DIR

TG_DIR = DATA_DIR / "telegram"
DB_PATH = TG_DIR / "posts.sqlite"
MEDIA_DIR = TG_DIR / "media"

SCHEMA = """
CREATE TABLE IF NOT EXISTS channels (
    handle TEXT PRIMARY KEY,      -- @ім'я каналу без «@»
    title TEXT,
    grp TEXT,                     -- imi_white / official_list / unlabeled
    ref_label TEXT,               -- high / low / порожньо (еталонна мітка якості)
    channel_id INTEGER,           -- внутрішній ідентифікатор Telegram (після збору через API)
    subscribers INTEGER,
    checked_at TEXT
);
CREATE TABLE IF NOT EXISTS posts (
    channel TEXT NOT NULL,        -- handle каналу
    msg_id INTEGER NOT NULL,      -- номер повідомлення в каналі
    date TEXT NOT NULL,           -- час публікації, UTC, ISO 8601
    text TEXT,                    -- текст або підпис до медіа
    views INTEGER,
    forwards INTEGER,             -- скільки разів переслали (лише API)
    fwd_from TEXT,                -- звідки переслано: handle або id джерела
    has_photo INTEGER DEFAULT 0,
    photo_path TEXT,              -- локальний файл зображення (якщо завантажено)
    photo_url TEXT,               -- адреса зображення (веб-режим)
    grouped_id INTEGER,           -- ідентифікатор альбому (кілька фото в одному пості)
    source TEXT,                  -- api / web
    collected_at TEXT,
    PRIMARY KEY (channel, msg_id)
);
CREATE INDEX IF NOT EXISTS idx_posts_date ON posts(date);
"""


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=60)  # збір і повільний цикл сервісу пишуть одночасно — чекаємо
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(posts)")}
    if "photo_url" not in cols:  # міграція баз, створених до ітерації 4
        con.execute("ALTER TABLE posts ADD COLUMN photo_url TEXT")
    return con


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def upsert_channel(con, handle: str, **fields) -> None:
    cols = ["handle"] + list(fields)
    con.execute(
        f"INSERT INTO channels ({','.join(cols)}) VALUES ({','.join('?' * len(cols))}) "
        f"ON CONFLICT(handle) DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in fields),
        [handle] + list(fields.values()))


def insert_posts(con, rows: list[dict]) -> int:
    """Додає пости; наявні (той самий канал і номер) оновлюються — наприклад, кількість переглядів."""
    if not rows:
        return 0
    cols = ["channel", "msg_id", "date", "text", "views", "forwards", "fwd_from", "has_photo",
            "photo_path", "photo_url", "grouped_id", "source", "collected_at"]
    con.executemany(
        f"INSERT INTO posts ({','.join(cols)}) VALUES ({','.join('?' * len(cols))}) "
        "ON CONFLICT(channel, msg_id) DO UPDATE SET views=excluded.views, forwards=excluded.forwards, "
        "text=excluded.text, photo_path=COALESCE(excluded.photo_path, posts.photo_path), "
        "photo_url=COALESCE(excluded.photo_url, posts.photo_url), "
        "source=CASE WHEN posts.source='api' THEN 'api' ELSE excluded.source END",
        [[r.get(c) for c in cols] for r in rows])
    con.commit()
    return len(rows)


def last_msg_id(con, channel: str, source: str | None = None) -> int:
    q = "SELECT MAX(msg_id) FROM posts WHERE channel=?" + (" AND source=?" if source else "")
    v = con.execute(q, (channel, source) if source else (channel,)).fetchone()[0]
    return int(v or 0)


def load_posts(path: Path = DB_PATH) -> pd.DataFrame:
    """Усі пости разом з групою й еталонною міткою каналу — для аналізу в ноутбуці."""
    if not path.exists():
        return pd.DataFrame()
    con = sqlite3.connect(path)
    df = pd.read_sql("SELECT p.*, c.title, c.grp, c.ref_label FROM posts p LEFT JOIN channels c ON c.handle = p.channel", con)
    con.close()
    df["date"] = pd.to_datetime(df["date"], utc=True, format="ISO8601")
    return df

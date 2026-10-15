"""Текст за посиланням для «Аналізу тексту»: пост Telegram (з нашої бази або з публічної сторінки t.me) чи стаття з сайту
(trafilatura). Довгі тексти ділимо на частини по абзацах (моделі бачать ≈ 512 токенів) — результати зводить app.py.
Перенесення моделей «пост → стаття» ще не перевірено (план модуля 2б) — інтерфейс про це попереджає.
"""
from __future__ import annotations

import re
import sqlite3
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from prizma.service.live import POSTS_DB

UA = {"User-Agent": "Mozilla/5.0 (PRIZMA research; +https://github.com/MrTomkaYurii)"}
TG = re.compile(r"^(?:https?://)?(?:www\.)?t(?:elegram)?\.me/(?:s/)?([A-Za-z0-9_]{4,})/(\d+)")


def fetch(url: str) -> dict:
    """{kind: telegram|web, title, text, channel?, msg_id?, date?, in_db} або виняток ValueError з поясненням."""
    url = url.strip()
    m = TG.match(url)
    if m:
        ch, mid = m.group(1), int(m.group(2))
        con = sqlite3.connect(POSTS_DB)
        row = con.execute("SELECT text, date FROM posts WHERE lower(channel) = lower(?) AND msg_id = ?", (ch, mid)).fetchone()
        con.close()
        if row and row[0]:
            return {"kind": "telegram", "title": f"@{ch}, пост {mid}", "text": row[0], "channel": ch, "msg_id": mid,
                    "date": row[1], "in_db": True}
        r = requests.get(f"https://t.me/{ch}/{mid}?embed=1&mode=tme", headers=UA, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        t = soup.select_one(".tgme_widget_message_text")
        if t is None:
            raise ValueError("Не вдалося отримати текст поста: канал приватний, пост видалено або в ньому немає тексту.")
        tm = soup.select_one("time[datetime]")
        return {"kind": "telegram", "title": f"@{ch}, пост {mid}", "text": t.get_text("\n", strip=True), "channel": ch,
                "msg_id": mid, "date": tm["datetime"] if tm else None, "in_db": False}
    if not urlparse(url if "://" in url else "https://" + url).netloc:
        raise ValueError("Це не схоже на посилання.")
    import trafilatura
    html = trafilatura.fetch_url(url if "://" in url else "https://" + url)
    if not html:
        raise ValueError("Сторінка не відкрилася (сайт недоступний або блокує автоматичне завантаження).")
    text = trafilatura.extract(html, include_comments=False, include_tables=False, favor_precision=True)
    if not text or len(text) < 80:
        raise ValueError("На сторінці не знайдено тексту статті.")
    meta = trafilatura.extract_metadata(html)
    return {"kind": "web", "title": (meta.title if meta and meta.title else urlparse(url).netloc), "text": text,
            "date": meta.date if meta else None, "site": meta.sitename if meta else None, "in_db": False}


def chunks(text: str, size: int = 1500) -> list[tuple[int, str]]:
    """Частини тексту по абзацах, не довші за size символів: [(зсув у тексті, частина)]."""
    out, start, cur = [], 0, ""
    pos = 0
    for para in re.split(r"(\n+)", text):
        if len(cur) + len(para) > size and cur.strip():
            out.append((start, cur))
            start, cur = pos, ""
        cur += para
        pos += len(para)
    if cur.strip():
        out.append((start, cur))
    return out or [(0, text)]

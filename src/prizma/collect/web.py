"""Режим «веб-перегляд»: останні пости з публічної сторінки t.me/s/<канал> без ключів Telegram API.

Призначення — перевірка каналів (чи існує, чи активний) і невелика пробна вибірка для налагодження
конвеєра. Основний збір виконується через офіційний API (telegram.py): там більше полів (пересилання,
кількість поширень, альбоми) і немає обмеження на глибину історії.
Запити робляться з паузою, щоб не створювати навантаження на сервери.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}


def _int(s: str | None) -> int | None:
    """«1.2K» → 1200, «3.4M» → 3400000."""
    if not s:
        return None
    s = s.strip().replace(" ", "")
    m = re.match(r"([\d.]+)([KM]?)", s)
    if not m:
        return None
    v = float(m.group(1)) * {"": 1, "K": 1e3, "M": 1e6}[m.group(2)]
    return int(v)


def fetch_page(handle: str, before: int | None = None) -> tuple[dict, list[dict]]:
    """Одна сторінка t.me/s (≈ 20 постів). Повертає (інформація про канал, список постів)."""
    url = f"https://t.me/s/{handle}" + (f"?before={before}" if before else "")
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    info = {}
    t = soup.select_one(".tgme_channel_info_header_title")
    if t:
        info["title"] = t.get_text(strip=True)
    for c in soup.select(".tgme_channel_info_counter"):
        if "subscriber" in c.get_text():
            info["subscribers"] = _int(c.select_one(".counter_value").get_text())
    posts = []
    for m in soup.select(".tgme_widget_message[data-post]"):
        ch, mid = m["data-post"].split("/")
        tm = m.select_one("time[datetime]")
        txt = m.select_one(".tgme_widget_message_text")
        fwd = m.select_one(".tgme_widget_message_forwarded_from_name")
        fwd_from = None
        if fwd is not None:
            href = fwd.get("href", "")
            # посилання має вигляд https://t.me/<канал>/<номер>: беремо саме назву каналу
            parts = href.split("t.me/")[-1].strip("/").split("/") if "t.me/" in href else []
            fwd_from = parts[0] if parts and parts[0] not in ("s", "c") else (parts[1] if len(parts) > 1 else fwd.get_text(strip=True))
        views = m.select_one(".tgme_widget_message_views")
        ph = m.select_one(".tgme_widget_message_photo_wrap")
        has_photo = ph is not None
        photo_url = None
        if ph is not None:  # URL зображення записано у стилі: background-image:url('https://...')
            mm = re.search(r"url\('([^']+)'\)", ph.get("style", ""))
            photo_url = mm.group(1) if mm else None
        if txt is None and not has_photo:
            continue  # службові повідомлення, опитування, стікери тощо
        posts.append({
            "channel": handle, "msg_id": int(mid),
            "date": datetime.fromisoformat(tm["datetime"]).astimezone(timezone.utc).isoformat(timespec="seconds") if tm else None,
            "text": txt.get_text("\n", strip=True) if txt else "",
            "views": _int(views.get_text()) if views else None, "forwards": None, "fwd_from": fwd_from,
            "has_photo": int(has_photo), "photo_path": None, "photo_url": photo_url, "grouped_id": None, "source": "web",
        })
    return info, posts


def fetch_recent(handle: str, pages: int = 3, pause: float = 1.5) -> tuple[dict, list[dict]]:
    """Кілька сторінок поспіль (≈ 20 × pages найновіших постів)."""
    info, allp, before = {}, [], None
    for _ in range(pages):
        inf, ps = fetch_page(handle, before)
        info = info or inf
        if not ps:
            break
        allp.extend(ps)
        before = min(p["msg_id"] for p in ps)
        time.sleep(pause)
    return info, [p for p in allp if p["date"]]

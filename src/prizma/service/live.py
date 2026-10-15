"""Живий конвеєр: нові пости з Telegram → моделі → база застосунку (застосунок підхоплює їх сам).

Цикл (кожні `interval` с):
  1. Збір нових постів 28 каналів через Telethon (продовження з останнього номера; сесія вже збережена —
     якщо вона недійсна, збір пропускається, а не запитує код у консолі).
  2. Пости з posts.sqlite, яких ще немає в базі застосунку (довжина ≥ 20, не старші за `max_age_h`),
     оцінюються всіма моделями.
  3. Результати дописуються в таблицю `news` бази застосунку з часом надходження `ingested_at`.
Тему (подію) новим постам поки не призначаємо — це робить пакетне групування (export_app_db.py).
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from prizma.config import PRIZMA_HOME

POSTS_DB = PRIZMA_HOME / "data" / "telegram" / "posts.sqlite"
APP_DIR = PRIZMA_HOME / "data" / "app"


def newest_app_db() -> Path:
    dbs = sorted(APP_DIR.glob("app_v*.sqlite"), key=lambda p: int(p.stem[5:]) if p.stem[5:].isdigit() else 0)
    if not dbs:
        raise FileNotFoundError("Немає бази застосунку — спершу research/08_app/export_app_db.py")
    return dbs[-1]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class LivePipeline:
    def __init__(self, models, app_db: Path, interval: int = 300, max_age_h: int = 48, collect: bool = True, log=print):
        self.models, self.app_db, self.interval, self.max_age_h, self.collect, self.log = models, app_db, interval, max_age_h, collect, log
        self.status = {"app_db": str(app_db), "cycles": 0, "last_cycle": None, "last_collect": None, "last_new": 0,
                       "total_new": 0, "collect_ok": None, "error": None}
        con = sqlite3.connect(app_db)
        con.execute("PRAGMA journal_mode=WAL")  # застосунок читає, поки ми пишемо
        cols = {r[1] for r in con.execute("PRAGMA table_info(news)")}
        if "ingested_at" not in cols:
            con.execute("ALTER TABLE news ADD COLUMN ingested_at TEXT")
        con.commit(); con.close()

    async def run(self):
        while True:
            try:
                await self.cycle()
                self.status["error"] = None
            except Exception as e:  # цикл не зупиняється через одну помилку
                self.status["error"] = f"{type(e).__name__}: {e}"
                self.log(f"[live] помилка: {self.status['error']}")
            await asyncio.sleep(self.interval)

    async def cycle(self):
        if self.collect:
            self.status["collect_ok"] = await self._collect()
            self.status["last_collect"] = _now()
        new = self._pending()
        if new:
            res = await asyncio.to_thread(self.models.analyze, [t for _, _, _, t, _ in new])
            self._write(new, res)
        self.status.update(cycles=self.status["cycles"] + 1, last_cycle=_now(), last_new=len(new),
                           total_new=self.status["total_new"] + len(new))
        self.log(f"[live] цикл {self.status['cycles']}: нових постів {len(new)}")

    async def _collect(self) -> bool:
        from prizma.collect import store
        from prizma.collect.registry import load_registry
        from prizma.collect.telegram import collect_channel, make_client

        client = make_client()
        await client.connect()
        try:
            if not await client.is_user_authorized():
                self.log("[live] сесія Telegram недійсна — увійдіть заново (--login-qr); збір пропущено")
                return False
            con = store.connect()
            try:
                for h in load_registry()["handle"]:
                    try:
                        await collect_channel(client, con, h, days=2, media=False, log=lambda *_: None)
                    except Exception as e:
                        self.log(f"[live] {h}: {type(e).__name__}: {e}")
                    await asyncio.sleep(1.0)
            finally:
                con.close()
            return True
        finally:
            await client.disconnect()

    def _pending(self) -> list[tuple]:
        since = (datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)).isoformat(timespec="seconds")
        app = sqlite3.connect(self.app_db)
        have = {r[0] for r in app.execute("SELECT id FROM news WHERE date >= ?", (since,))}
        known = {r[0] for r in app.execute("SELECT channel FROM sources")}
        app.close()
        pc = sqlite3.connect(POSTS_DB)
        rows = pc.execute("SELECT channel, msg_id, date, text, views FROM posts WHERE date >= ? AND length(text) >= 20 "
                          "ORDER BY date DESC", (since,)).fetchall()
        pc.close()
        # спершу найновіші (живий потік), решта — у наступних циклах; не більше 600 за цикл
        return [r for r in rows if f"{r[0]}/{r[1]}" not in have and r[0] in known][:600]

    def _write(self, rows, res):
        now = _now()
        con = sqlite3.connect(self.app_db)
        recs = [(f"{c}/{m}", c, m, d, t, int(v or 0), r["lang"], json.dumps(r["techniques"]), ",".join(r["detected"]),
                 json.dumps(r["spans"]), r["k1"], r["relevant_p"], r["narr_p"],
                 json.dumps(r["narratives"], ensure_ascii=False), json.dumps(r["targets"], ensure_ascii=False), now)
                for (c, m, d, t, v), r in zip(rows, res)]
        con.executemany("""INSERT INTO news (id, channel, msg_id, date, text, views, lang, techniques, detected, spans, k1,
                           relevant_p, narr_p, narratives, targets, ingested_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", recs)
        con.commit(); con.close()

"""Живий конвеєр: нові пости з Telegram → моделі → база застосунку (застосунок підхоплює їх сам).

Цикл (кожні `interval` с):
  1. Збір нових постів 28 каналів через Telethon (продовження з останнього номера; сесія вже збережена —
     якщо вона недійсна, збір пропускається, а не запитує код у консолі).
  2. Пости з posts.sqlite, яких ще немає в базі застосунку (довжина ≥ 20, не старші за `max_age_h`),
     оцінюються всіма моделями.
  3. Результати дописуються в таблицю `news` бази застосунку з часом надходження `ingested_at`.
Повільний цикл (раз на interval): фото, кольори фрагментів, живі теми постів; після тем — теми статей сайтів
(якщо працює цикл сайтів prizma.service.web_live: номери живих тем можуть змінитися).
Переклад у потоці (якщо переданий `mt` — prizma.service.translate.StreamQueue): заголовки й тексти нових постів —
одразу після запису, назви тем і свіжі новини — у повільному циклі. Переклад лише прогріває кеш речень
(translations.sqlite), тож стрічки й новини в режимі EN відкриваються без очікування моделі; оцінки — за оригіналом.
"""
from __future__ import annotations

import asyncio
from contextlib import nullcontext
import json
import sqlite3
import traceback
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

from prizma.config import PRIZMA_HOME

LIVE_CONFIG = PRIZMA_HOME / "data" / "app" / "live_config.json"  # налаштування суперадміна (розмір пачки)
CHUNKS = (1, 2, 4, 8, 16, 32, 64)
POSTS_DB = PRIZMA_HOME / "data" / "telegram" / "posts.sqlite"
APP_DIR = PRIZMA_HOME / "data" / "app"


def newest_app_db() -> Path:
    dbs = sorted(APP_DIR.glob("app_v*.sqlite"), key=lambda p: int(p.stem[5:]) if p.stem[5:].isdigit() else 0)
    if not dbs:
        raise FileNotFoundError("Немає бази застосунку — спершу research/08_app/export_app_db.py")
    return dbs[-1]


def _brief(r) -> dict:
    """Короткий опис поста для живого монітора: id, канал, дата, перший рядок тексту."""
    c, m, d, t = r[0], r[1], r[2], r[3] or ""
    first = next((x.strip() for x in t.splitlines() if x.strip()), "")
    return {"id": f"{c}/{m}", "channel": c, "date": d, "title": first[:110]}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class LivePipeline:
    def __init__(self, models, app_db: Path, interval: int = 300, max_age_h: int = 48, collect: bool = True, log=print,
                 topics=None, poll: int = 60, web=None, mt=None):
        self.topics, self.poll, self.web = topics, poll, web
        self.mt = mt  # StreamQueue: переклад англійською в потоці (EN-інтерфейс); None — вимкнено
        self.models, self.app_db, self.interval, self.max_age_h, self.collect, self.log = models, app_db, interval, max_age_h, collect, log
        self.status = {"app_db": str(app_db), "cycles": 0, "last_cycle": None, "last_collect": None, "last_new": 0,
                       "total_new": 0, "collect_ok": None, "error": None}
        # реальний процес для сторінки «Наживо» (GET /live/feed): що надійшло, черга, пачка на GPU з етапом, що збережено
        self.feed = {"queue_total": 0, "queue": [], "batch": None, "arrived": deque(maxlen=40), "saved": deque(maxlen=40)}
        self._seen: set[str] = set()
        self.chunk = self._load_chunk()  # None — авто (мало нових — по одному, багато — по 32)
        self.paused = False              # пульт: пауза обробки (збір теж не йде)
        self._wake = {"fast": asyncio.Event(), "slow": asyncio.Event()}  # пульт: «запустити зараз»
        con = sqlite3.connect(app_db)
        con.execute("PRAGMA journal_mode=WAL")  # застосунок читає, поки ми пишемо
        cols = {r[1] for r in con.execute("PRAGMA table_info(news)")}
        if "ingested_at" not in cols:
            con.execute("ALTER TABLE news ADD COLUMN ingested_at TEXT")
        if "changed_at" not in cols:  # коли рядок змінено після запису (фрагменти, фото) — застосунок перечитує
            con.execute("ALTER TABLE news ADD COLUMN changed_at TEXT")
        con.execute("CREATE INDEX IF NOT EXISTS ix_news_ingested ON news(ingested_at)")  # «Наживо»: збережене за добу
        con.commit(); con.close()

    async def run(self):
        """Два цикли: швидкий (щохвилини: збір нових постів → моделі → база) і повільний (раз на interval:
        дозавантаження фото, повтори фото, кольори фрагментів старих постів, теми)."""
        await asyncio.gather(self._loop(self.fast, self.poll, "fast"), self._loop(self.slow, self.interval, "slow"))

    async def _loop(self, fn, every: int, name: str):
        while True:
            t0 = asyncio.get_event_loop().time()
            try:
                await fn()
                self.status["error"] = None
            except Exception as e:  # цикл не зупиняється через одну помилку
                at = traceback.extract_tb(e.__traceback__)
                where = next((f"{Path(f.filename).name}:{f.lineno}" for f in reversed(at) if "prizma" in f.filename), "")
                self.status["error"] = f"{name}: {type(e).__name__}: {e} ({where})"
                self.log(f"[live] помилка: {self.status['error']}")
            wait = max(5.0, every - (asyncio.get_event_loop().time() - t0))
            self.status[f"next_{name}"] = (datetime.now(timezone.utc) + timedelta(seconds=wait)).isoformat(timespec="seconds")
            try:  # чекаємо до наступного циклу або до «запустити зараз» з пульта
                await asyncio.wait_for(self._wake[name].wait(), wait)
            except asyncio.TimeoutError:
                pass
            self._wake[name].clear()

    def wake(self, name: str = "fast") -> None:
        self._wake[name].set()

    async def fast(self):
        if self.paused:
            self.status["paused"] = True
            return
        self.status["paused"] = False
        if self.collect:
            self.status["collect_ok"] = await self._collect()
            self.status["last_collect"] = _now()
        new = self._pending()
        now = _now()
        for r in new:  # «надійшло»: уперше побачили пост, що чекає на моделі
            k = f"{r[0]}/{r[1]}"
            if k not in self._seen:
                self._seen.add(k)
                self.feed["arrived"].appendleft({**_brief(r), "at": now})
        self.feed["queue"] = [_brief(r) for r in new]
        # пачками по CHUNK: кожна пачка одразу йде в базу (пости з'являються в застосунку поступово, а не після
        # всіх 600), а в status — хід циклу «розібрано X з N» для монітора; між пачками GPU-замок вільний
        # мало нових (звичайний живий потік) — по одному: на «Наживо» кожен пост проходить етапи окремо;
        # багато (після простою, сплеск) — пачками по 32: GPU ефективна на пачках
        CHUNK = self.chunk or (1 if len(new) <= 8 else 32)
        for b in range(0, len(new), CHUNK):
            part = new[b:b + CHUNK]
            self.status["analyzing"] = f"{b}/{len(new)}"
            self.feed["queue"] = [_brief(r) for r in new[b + CHUNK:]]
            batch = {"items": [_brief(r) for r in part], "stage": "wait_gpu", "started": _now(), "stage_at": _now(),
                     "done": b, "of": len(new)}
            self.feed["batch"] = batch

            def on_stage(name, batch=batch):
                batch["stage"], batch["stage_at"] = name, _now()

            res = await asyncio.to_thread(self.models.analyze, [t for _, _, _, t, _ in part], "post", on_stage)
            on_stage("spectrum")  # результати моделей готові: техніки, фрагменти, мішені → фото
            batch["results"] = [{"id": f"{c}/{m}", "detected": r["detected"], "k1": round(r["k1"], 3)}
                                for (c, m, *_), r in zip(part, res)]
            photos = await asyncio.to_thread(self._photos, part)
            on_stage("saving")
            self._write(part, res, photos)
            saved_at = _now()
            for x, r in zip(batch["items"], res):
                self.feed["saved"].appendleft({**x, "detected": r["detected"], "k1": round(r["k1"], 3), "at": saved_at})
            self.feed["batch"] = None
            self.status["last_new_at"] = _now()
            self.status["total_new"] = self.status["total_new"] + len(part)
            if self.mt is not None:
                from prizma.service.translate import title_of
                self.mt.add([title_of(t) for _, _, _, t, _ in part], [t for _, _, _, t, _ in part])
        self.status.pop("analyzing", None)
        self.feed["queue"] = []
        self.status.update(cycles=self.status["cycles"] + 1, last_cycle=_now(), last_new=len(new))
        if new:
            self.log(f"[live] нових постів {len(new)}")

    async def slow(self):
        if self.collect and self._client is not None:
            from prizma.collect import store
            con = store.connect()
            try:
                await self._backfill_photos(self._client, con)
            finally:
                con.close()
        await asyncio.to_thread(self._recheck_photos)
        self.status["spans_attributed"] = self.status.get("spans_attributed", 0) + await asyncio.to_thread(self._attribute_old)
        if self.topics is not None:
            self.status["topics"] = await asyncio.to_thread(self._topics_locked)
            if self.web is not None and not self.web.status["running"]:
                self.status["article_topics"] = await asyncio.to_thread(self.web.assign_topics)
        if self.mt is not None:
            await asyncio.to_thread(self._warm_recent)
        self.status["last_slow"] = _now()

    def _warm_recent(self, limit: int = 400) -> None:
        """У чергу перекладу: назви тем (ключові слова — ні: без контексту NLLB їх спотворює) і найсвіжіші новини (зокрема статті сайтів і пости до запуску сервісу);
        уже перекладені речення беруться з кешу й моделі не чіпають."""
        from prizma.service.translate import title_of
        since = (datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)).isoformat(timespec="seconds")
        con = sqlite3.connect(self.app_db, timeout=60)  # цикл сайтів теж пише в базу — чекаємо, а не падаємо
        cols = {r[1] for r in con.execute("PRAGMA table_info(news)")}
        art = "kind, title" if {"kind", "title"} <= cols else "NULL, NULL"
        rows = con.execute(f"SELECT text, {art} FROM news WHERE date >= ? ORDER BY date DESC LIMIT ?", (since, limit)).fetchall()
        topics = [t for (t,) in con.execute("SELECT title FROM topics WHERE title IS NOT NULL")]
        con.close()
        news = [tt if k == "web" and tt else title_of(t or "") for t, k, tt in rows]
        self.mt.add(topics + news, [t for t, _, _ in rows if t])

    def _topics_locked(self) -> dict:
        # замок GPU — лише коли e5 на відеокарті: на процесорі теми після простою рахуються хвилинами,
        # і пости не повинні весь цей час чекати на моделі технік
        with self.models.lock if self.topics.device.type == "cuda" else nullcontext():
            return self.topics.update(self.app_db)

    _client = None

    async def _collect(self) -> bool:
        """Нові пости всіх каналів (з номера, більшого за останній збережений) через постійне з'єднання Telethon."""
        from prizma.collect import store
        from prizma.collect.registry import load_registry
        from prizma.collect.telegram import collect_channel, make_client

        if self._client is None or not self._client.is_connected():
            self._client = make_client()
            await self._client.connect()
            if not await self._client.is_user_authorized():
                self.log("[live] сесія Telegram недійсна — увійдіть заново (--login-qr); збір пропущено")
                await self._client.disconnect()
                self._client = None
                return False
        con = store.connect()
        try:
            for h in load_registry()["handle"]:
                try:
                    await collect_channel(self._client, con, h, days=2, media=True, log=lambda *_: None)
                except Exception as e:
                    self.log(f"[live] {h}: {type(e).__name__}: {e}")
                await asyncio.sleep(0.3)
        finally:
            con.close()
        return True

    async def _backfill_photos(self, client, con, limit: int = 80):
        """Фото постів за max_age_h, зібраних без медіа (has_photo = 1, файла немає): дозавантажуємо за номерами."""
        from prizma.collect import store
        since = (datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)).isoformat(timespec="seconds")
        rows = con.execute("SELECT channel, msg_id FROM posts WHERE has_photo = 1 AND photo_path IS NULL AND date >= ? "
                           "ORDER BY date DESC LIMIT ?", (since, limit)).fetchall()
        by_ch: dict[str, list[int]] = {}
        for c, m in rows:
            by_ch.setdefault(c, []).append(m)
        n = 0
        for c, ids in by_ch.items():
            try:
                for msg in await client.get_messages(c, ids=ids):
                    if msg is None or msg.photo is None:
                        continue
                    dst = store.MEDIA_DIR / c / f"{msg.id}.jpg"
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    if not dst.exists():
                        await msg.download_media(file=str(dst))
                    con.execute("UPDATE posts SET photo_path = ? WHERE channel = ? AND msg_id = ?",
                                (str(dst.relative_to(store.TG_DIR)).replace("\\", "/"), c, msg.id))
                    n += 1
            except Exception as e:
                self.log(f"[live] фото {c}: {type(e).__name__}: {e}")
        con.commit()
        self.status["photos_backfilled"] = self.status.get("photos_backfilled", 0) + n

    @staticmethod
    def _load_chunk():
        try:
            v = json.loads(LIVE_CONFIG.read_text(encoding="utf-8")).get("chunk")
            return v if v in CHUNKS else None
        except (OSError, ValueError):
            return None

    def set_chunk(self, value):
        """Розмір пачки живого конвеєра (суперадмін): 1…64 або None — авто; зберігається між перезапусками."""
        if value is not None and value not in CHUNKS:
            raise ValueError(f"розмір пачки — {CHUNKS} або null (авто)")
        self.chunk = value
        LIVE_CONFIG.write_text(json.dumps({"chunk": value}), encoding="utf-8")

    def _day(self) -> dict:
        """Останні 24 год з баз (а не лише з пам'яті з моменту запуску): що надійшло з Telegram і що збережено.
        Кеш на 5 с — сторінка «Наживо» питає щосекунди."""
        now = datetime.now(timezone.utc)
        if (c := getattr(self, "_day_cache", None)) and (now - c[0]).total_seconds() < 5:
            return c[1]
        since = (now - timedelta(hours=24)).isoformat(timespec="seconds")
        res = {"arrived": [], "saved": [], "arrived_24h": 0, "saved_24h": 0}
        try:
            pc = sqlite3.connect(f"file:{POSTS_DB.as_posix()}?mode=ro", uri=True, timeout=2)
            res["arrived_24h"] = pc.execute("SELECT count(*) FROM posts WHERE date >= ?", (since,)).fetchone()[0]
            rows = pc.execute("SELECT channel, msg_id, date, text, collected_at FROM posts WHERE date >= ? AND length(text) >= 20 "
                              "ORDER BY COALESCE(collected_at, date) DESC LIMIT 20", (since,)).fetchall()
            pc.close()
            res["arrived"] = [{**_brief(r), "at": r[4] or r[2]} for r in rows]
            ac = sqlite3.connect(f"file:{Path(self.app_db).as_posix()}?mode=ro", uri=True, timeout=2)
            res["saved_24h"] = ac.execute("SELECT count(*) FROM news WHERE ingested_at >= ?", (since,)).fetchone()[0]
            rows = ac.execute("SELECT channel, msg_id, date, COALESCE(title, text), ingested_at, detected, k1 FROM news "
                              "WHERE ingested_at >= ? ORDER BY ingested_at DESC LIMIT 20", (since,)).fetchall()
            ac.close()
            res["saved"] = [{**_brief(r), "at": r[4], "detected": [x for x in (r[5] or "").split(",") if x], "k1": r[6]} for r in rows]
        except sqlite3.Error:
            pass
        self._day_cache = (now, res)
        return res

    def feed_snapshot(self) -> dict:
        f = self.feed
        b = f["batch"]
        day = self._day()

        def merge(mem, db):  # спершу свіже з пам'яті (щойно), далі — з бази за добу, без повторів
            seen, out = set(), []
            for x in list(mem) + db:
                if x["id"] not in seen:
                    seen.add(x["id"]); out.append(x)
            return out[:20]

        return {"now": _now(), "queue_total": f["queue_total"], "queue_n": len(f["queue"]), "queue": f["queue"][:12],
                "batch": dict(b) if b else None, "arrived": merge(f["arrived"], day["arrived"]), "saved": merge(f["saved"], day["saved"]),
                "arrived_24h": day["arrived_24h"], "saved_24h": day["saved_24h"],
                "last_collect": self.status.get("last_collect"), "next_fast": self.status.get("next_fast"),
                "chunk": self.chunk}

    def _pending(self) -> list[tuple]:
        since = (datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)).isoformat(timespec="seconds")
        app = sqlite3.connect(self.app_db, timeout=60)  # цикл сайтів теж пише в базу — чекаємо, а не падаємо
        have = {r[0] for r in app.execute("SELECT id FROM news WHERE date >= ?", (since,))}
        known = {r[0] for r in app.execute("SELECT channel FROM sources")}
        app.close()
        pc = sqlite3.connect(POSTS_DB, timeout=60)
        rows = pc.execute("SELECT channel, msg_id, date, text, views FROM posts WHERE date >= ? AND length(text) >= 20 "
                          "ORDER BY date DESC", (since,)).fetchall()
        pc.close()
        # спершу найновіші (живий потік), решта — у наступних циклах; не більше 600 за цикл
        todo = [r for r in rows if f"{r[0]}/{r[1]}" not in have and r[0] in known]
        self.feed["queue_total"] = len(todo)
        return todo[:600]

    _H: "np.ndarray | None" = None   # PDQ усіх фото (по 32 байти), для пошуку повторів
    _H_meta: list = []

    def _photos(self, rows) -> dict:
        """Фото нових постів: реєструємо, рахуємо PDQ і шукаємо ту саму картинку (відстань ≤ 31, якість ≥ 50)
        раніше в посту ІНШОГО каналу, опублікованому понад добу тому (як міжканальні повтори модуля 4). Повертає {(канал, номер): (дата, канал, номер)}."""
        import numpy as np
        from prizma.images import pipeline as ip

        keys = {(c, m) for c, m, *_ in rows}
        con = ip.connect()
        try:
            for c, m, path in con.execute("SELECT channel, msg_id, photo_path FROM posts WHERE photo_path IS NOT NULL "
                                          "AND date >= ?", (min(d for _, _, d, _, _ in rows),)).fetchall():
                if (c, m) in keys:
                    con.execute("INSERT OR IGNORE INTO images (channel, msg_id, path) VALUES (?, ?, ?)", (c, m, path))
            con.commit()
            ip.compute_hashes(con)
            if self._H is None:  # усі хеші один раз; далі лише дописуємо
                allh = con.execute("SELECT i.channel, i.msg_id, i.pdq, p.date FROM images i JOIN posts p USING(channel, msg_id) "
                                   "WHERE i.pdq IS NOT NULL AND i.pdq_quality >= 50").fetchall()
                self._H = np.array([np.frombuffer(bytes.fromhex(h), np.uint8) for _, _, h, _ in allh])
                self._H_meta = [(c, m, d) for c, m, _, d in allh]
            mine = con.execute(f"SELECT i.channel, i.msg_id, i.pdq, p.date FROM images i JOIN posts p USING(channel, msg_id) "
                               f"WHERE i.pdq IS NOT NULL AND i.pdq_quality >= 50").fetchall()
        finally:
            con.close()
        mine = [r for r in mine if (r[0], r[1]) in keys]
        pop = np.unpackbits(np.arange(256, dtype=np.uint8)[:, None], axis=1).sum(1)  # кількість одиниць у байті
        out = {}
        for c, m, h, d in mine:
            v = np.frombuffer(bytes.fromhex(h), np.uint8)
            dist = pop[np.bitwise_xor(self._H, v)].sum(1)
            t = datetime.fromisoformat(d)
            best = None
            for j in np.where(dist <= 31)[0]:
                c2, m2, d2 = self._H_meta[j]
                # лише інший канал: свої шаблонні заставки й логотипи канал перевикористовує постійно — це не маніпуляція
                if c2 != c and t - datetime.fromisoformat(d2) > timedelta(hours=24):
                    if best is None or d2 < best[0]:
                        best = (d2, c2, m2)
            if best:
                out[(c, m)] = (best[0][:10], best[1], int(best[2]))
        new = [(c, m, d) for c, m, _, d in mine if (c, m, d) not in set(self._H_meta)]
        if new:
            self._H = np.vstack([self._H] + [np.frombuffer(bytes.fromhex(h), np.uint8)[None] for c, m, h, d in mine
                                              if (c, m, d) in set(new)])
            self._H_meta += new
        return out

    def _attribute_old(self, limit: int = 1500) -> int:
        """Старі пости (пакетний експорт) мають фрагменти без техніки — доопрацьовуємо поступово, найновіші першими."""
        app = sqlite3.connect(self.app_db, timeout=60)  # цикл сайтів теж пише в базу — чекаємо, а не падаємо
        # лише пости Telegram: фрагменти статей уже мають техніку від моделі для статей
        rows = app.execute("SELECT id, text, spans, detected FROM news WHERE detected != '' AND spans != '[]' "
                           "AND spans NOT LIKE '%\"%' AND (kind IS NULL OR kind = 'telegram') ORDER BY date DESC LIMIT ?",
                           (limit,)).fetchall()
        if not rows:
            app.close(); return 0
        with self.models.lock:
            res = self.models.attribute([r[1] for r in rows], [json.loads(r[2]) for r in rows], [r[3].split(",") for r in rows])
        # фрагменти без приписаної техніки позначаємо порожнім кодом, щоб не обробляти повторно
        now = _now()
        upd = [(json.dumps([x if len(x) == 3 else x + [""] for x in sp], ensure_ascii=False), now, r[0]) for sp, r in zip(res, rows)]
        app.executemany("UPDATE news SET spans = ?, changed_at = ? WHERE id = ?", upd)
        app.commit(); app.close()
        return len(rows)

    _photo_checked: set = set()

    def _recheck_photos(self):
        """Пости, які вже в базі застосунку, але їхнє фото дозавантажилось пізніше: шукаємо повтори й дописуємо."""
        since = (datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)).isoformat(timespec="seconds")
        app = sqlite3.connect(self.app_db, timeout=60)  # цикл сайтів теж пише в базу — чекаємо, а не падаємо
        cand = app.execute("SELECT channel, msg_id, date FROM news WHERE date >= ? AND photo_first_date IS NULL", (since,)).fetchall()
        app.close()
        pc = sqlite3.connect(POSTS_DB, timeout=60)
        with_photo = {(c, m) for c, m in pc.execute("SELECT channel, msg_id FROM posts WHERE photo_path IS NOT NULL AND date >= ?", (since,))}
        pc.close()
        todo = [(c, m, d, "", 0) for c, m, d in cand if (c, m) in with_photo and (c, m) not in self._photo_checked]
        if not todo:
            return
        found = self._photos(todo)
        self._photo_checked |= {(c, m) for c, m, *_ in todo}
        if found:
            app = sqlite3.connect(self.app_db, timeout=60)  # цикл сайтів теж пише в базу — чекаємо, а не падаємо
            now = _now()
            app.executemany("UPDATE news SET photo_first_date = ?, photo_first_channel = ?, photo_first_msg = ?, changed_at = ? "
                            "WHERE id = ?", [(d, c2, m2, now, f"{c}/{m}") for (c, m), (d, c2, m2) in found.items()])
            app.commit(); app.close()
        self.log(f"[live] фото перевірено: {len(todo)}, повторів: {len(found)}")

    def _write(self, rows, res, photos=None):
        photos = photos or {}
        now = _now()
        con = sqlite3.connect(self.app_db, timeout=60)  # цикл сайтів теж пише в базу — чекаємо, а не падаємо
        recs = [(f"{c}/{m}", c, m, d, t, int(v or 0), r["lang"], json.dumps(r["techniques"]), ",".join(r["detected"]),
                 json.dumps(r["spans"]), r["k1"], r["relevant_p"], r["narr_p"],
                 json.dumps(r["narratives"], ensure_ascii=False), json.dumps(r["targets"], ensure_ascii=False), now,
                 *(photos.get((c, m)) or (None, None, None)))
                for (c, m, d, t, v), r in zip(rows, res)]
        con.executemany("""INSERT INTO news (id, channel, msg_id, date, text, views, lang, techniques, detected, spans, k1,
                           relevant_p, narr_p, narratives, targets, ingested_at, photo_first_date, photo_first_channel,
                           photo_first_msg) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", recs)
        con.commit(); con.close()

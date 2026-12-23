"""Живий цикл онлайн-видань і фактчекерів: RSS → абзаци → модель для статей → база застосунку.

Цикл (кожні `every` с, типово 30 хв; поруч із циклами постів Telegram у prizma.service.live):
  1. Збір: RSS (або свіжі адреси sitemap) 22 сайтів `configs/sources/sites_seed.csv` → `data/web/articles.sqlite` і фактчекерів
     `configs/sources/factcheck_seed.csv` → `data/factcheck/refutations.sqlite` (той самий збирач, що й архів: web_news.collect_site;
     уже відомі адреси не завантажуються вдруге). Позначка запуску в posts.run — `web_live_v1` / `factcheck_live_v1`.
  2. Оцінювання: статті без оцінок запуску `articles_scores_art_v1` — по абзацах (+ заголовок) моделлю технік ДЛЯ СТАТЕЙ
     (`gemma2_2b_lora_art_v1`, рішення автора 21.10.2026; адаптер перемикається на тій самій Gemma, що й для постів),
     підсвітка й політичний шар — ті самі моделі, що й для постів. Формат — як research/10_online_media/score_articles.py;
     уже оцінені статті не перераховуються (ключ channel, msg_id, run).
  3. База застосунку: нові статті — у `news` (kind = 'web', як research/08_app/export_web_factcheck.py; detected — без
     зсуву порогів, бо модель уже для статей), нові спростування — у `refutations`.
     Політичний шар статті — за лідом (заголовок + 1 000 символів, Models.political), наративи статей не показуємо
     (рішення 22.10.2026 за перевіркою article_targets_eval_v1, як пакетне --article-targets …_ens_lead).
  4. Теми статтям: ембедінг e5 (заголовок + початок, 700 символів) ↔ центроїд постів теми, тема активна в час статті
     ± 24 год, схожість ≥ 0,92 — метод assign_article_topics, але лише для статей за горизонт живих тем (72 год).
  5. Збіги «спростування ↔ пост/стаття»: нові спростування × пости й статті за 60 днів + усі спростування × нові пости
     й статті — через одну функцію prizma.service.claims.find_matches (правило match_rule_v1 кроку 11: e5 ≥ 0,90 і
     IDF-частка основ ≥ 0,60; позиція spread / debunk).
"""
from __future__ import annotations

from contextlib import nullcontext
import asyncio
import hashlib
import json
import sqlite3
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from prizma import events as ev
from prizma.config import DATA_DIR, REPO_ROOT
from prizma.service import claims
from prizma.service.articles import (ARTICLE_SQL, NEWS_COLS, REF_COLS, REFUTATION_SQL, SCHEMA, article_news, lead,
                                     refutation, score_chunk, site_titles, unscored)

WEB_DB = DATA_DIR / "web" / "articles.sqlite"
FC_DB = DATA_DIR / "factcheck" / "refutations.sqlite"
SITES_CSV = REPO_ROOT / "configs" / "sources" / "sites_seed.csv"
FC_CSV = REPO_ROOT / "configs" / "sources" / "factcheck_seed.csv"
SCORES_RUN = "articles_scores_art_v1"   # той самий запуск, що й пакетне переоцінювання статей (app_v8)
GROUP = {"imi_white": "imi_white", "unlabeled": "unlabeled", "sanctioned": "official_list"}
TOPIC_TH, TOPIC_MARGIN_H, TOPIC_HORIZON_H, ART_CHARS = 0.92, 24.0, 72, 700
MATCH_DAYS = 60
META_ROWID = "claim_match_live_rowid"   # до якого рядка news уже шукали збіги


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def article_text(title: str | None, text: str | None) -> str:
    """Текст статті для ембедінга теми — як research/09_diffusion_graph/article_events.py (заголовок + початок)."""
    t = ((title or "").strip() + "\n" + (text or "")[:1500]).strip()
    return ev.clean_text(t) or t


class WebLivePipeline:
    def __init__(self, models, app_db: Path, topics, every: int = 1800, collect: bool = True, log=print,
                 max_articles: int = 400, rss_days: int = 3, per_site: int = 60, mt=None):
        self.mt = mt  # StreamQueue: переклад англійською в потоці (заголовки й тексти статей, твердження спростувань)
        self.models, self.app_db, self.topics, self.every, self.collect, self.log = models, app_db, topics, every, collect, log
        self.max_articles, self.rss_days, self.per_site = max_articles, rss_days, per_site
        self.status = {"every_s": every, "scores_run": SCORES_RUN, "technique_model": models.version.get("techniques_articles"),
                       "runs": 0, "last_run": None, "next_run": None, "running": False, "last": {}, "total": {}, "errors": []}
        self._emb: dict[str, np.ndarray] = {}      # ембедінги e5 (ключ — хеш тексту): твердження, пости, статті
        self._refs_todo: list[dict] = []
        self._idf, self._idf_at = None, None
        self._backlog = False
        con = sqlite3.connect(app_db)
        con.execute("PRAGMA journal_mode=WAL")
        for col in ("kind", "title", "url", "ingested_at"):
            if col not in {r[1] for r in con.execute("PRAGMA table_info(news)")}:
                con.execute(f"ALTER TABLE news ADD COLUMN {col} TEXT")
        con.execute("CREATE TABLE IF NOT EXISTS refutations (id TEXT PRIMARY KEY, factchecker TEXT, date TEXT, title TEXT, "
                    "claim TEXT, verdict TEXT, url TEXT, lang TEXT, alt_url TEXT, lead TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS claim_matches (ref_id TEXT, news_id TEXT, score REAL, overlap REAL, "
                    "after INTEGER, stance TEXT, method TEXT, PRIMARY KEY (ref_id, news_id))")
        if con.execute("SELECT 1 FROM meta WHERE key = ?", (META_ROWID,)).fetchone() is None:
            # пакетний експорт уже шукав збіги для всього, що є в базі, — живий цикл починає з наступного рядка
            con.execute("INSERT INTO meta (key, value) VALUES (?, ?)",
                        (META_ROWID, str(con.execute("SELECT COALESCE(MAX(rowid), 0) FROM news").fetchone()[0])))
        con.commit(); con.close()
        for db in (WEB_DB, FC_DB):
            c = sqlite3.connect(db, timeout=120)
            c.executescript(SCHEMA)
            c.close()

    # ---------- цикл ----------

    paused = False  # пульт суперадміна: пауза циклу сайтів

    def wake(self) -> None:
        self._wake.set()

    async def run(self):
        self._wake = asyncio.Event()
        while True:
            t0 = asyncio.get_event_loop().time()
            if self.paused:
                self.status["paused"] = True
            else:
                self.status["paused"] = False
                await self.cycle()
            # після перерви (сотні неоцінених статей) — наступний цикл за хвилину, доки не наздоженемо
            wait = 60.0 if self._backlog else max(60.0, self.every - (asyncio.get_event_loop().time() - t0))
            self.status["next_run"] = (datetime.now(timezone.utc) + timedelta(seconds=wait)).isoformat(timespec="seconds")
            try:
                await asyncio.wait_for(self._wake.wait(), wait if not self.paused else 15)
            except asyncio.TimeoutError:
                pass
            self._wake.clear()

    async def cycle(self):
        """Один прохід; помилка етапу не зупиняє наступні — потрапляє в status['errors']."""
        self.status.update(running=True, started=_now())
        last, errors = {}, []

        async def step(name, fn, *args):
            try:
                return await asyncio.to_thread(fn, *args)
            except Exception as e:
                errors.append(f"{name}: {type(e).__name__}: {e}"[:300])
                self.log(f"[web] помилка ({name}): {type(e).__name__}: {e}")

        if self.collect:
            for name, csv, db, run in (("sites", SITES_CSV, WEB_DB, "web_live_v1"), ("factcheck", FC_CSV, FC_DB, "factcheck_live_v1")):
                st = await step(f"збір {name}", self._collect, csv, db, run)
                if st:
                    last[f"collected_{name}"] = st["saved"]
                    last[f"collected_{name}_alt"] = st["alt"]
                    if st["site_errors"]:
                        last[f"site_errors_{name}"] = st["site_errors"]
            self.status["last_collect"] = _now()
        last["articles_scored"] = await step("оцінювання", self._score) or 0
        last["articles_added"] = await step("статті → застосунок", self._export_articles) or 0
        new_refs = await step("спростування → застосунок", self._export_refutations) or []
        last["refutations_added"] = len(new_refs)
        last["article_topics"] = await step("теми статей", self.assign_topics)
        self._refs_todo += new_refs        # якщо пошук збігів упаде, нові спростування дочекаються наступного циклу
        n = await step("збіги", self._match, self._refs_todo)
        if n is not None:
            self._refs_todo = []
        last["claim_matches_added"] = n or 0
        tot = self.status["total"]
        for k in ("collected_sites", "collected_factcheck", "articles_scored", "articles_added", "refutations_added",
                  "claim_matches_added"):
            tot[k] = tot.get(k, 0) + (last.get(k) or 0)
        self.status.update(running=False, runs=self.status["runs"] + 1, last_run=_now(), last=last, errors=errors)
        self.log(f"[web] цикл: статей +{last.get('collected_sites', 0)}, оцінено {last['articles_scored']}, "
                 f"у застосунку +{last['articles_added']}, спростувань +{last['refutations_added']}, "
                 f"збігів +{last['claim_matches_added']}" + (f", помилок {len(errors)}" if errors else ""))

    # ---------- 1. збір ----------

    def _collect(self, csv: Path, db: Path, run: str) -> dict:
        from prizma.collect import web_news as wn
        # ≤ per_site нових адрес сайту за цикл: великий сайт (rbc.ua — сотні в стрічці) не затримує весь цикл
        args = Namespace(mode="rss", since=None, until=None, per_day=20, alt_every=3, limit=self.per_site, delay=1.5,
                         rss_days=self.rss_days, langs=["uk", "ru"], verbose=False, run=run)
        con = wn.connect(db)
        try:
            with ThreadPoolExecutor(8) as ex:          # різні сайти паралельно, кожен сайт — один потік із паузою
                stats = list(ex.map(lambda r: wn.collect_site(r, con, args), wn.load_sites(None, csv)))
        finally:
            con.close()
        errs = {s["site"]: s.get("fatal") or f"помилок завантаження: {s['errors']}" for s in stats if s.get("fatal") or s["errors"]}
        return {"saved": sum(s["saved"] for s in stats), "alt": sum(s["alt_saved"] for s in stats), "site_errors": errs}

    # ---------- 2. оцінювання ----------

    def _score(self) -> int:
        """Нові статті (найсвіжіші першими, ≤ max_articles за цикл) — пачками по 16; між пачками замок GPU вільний
        (Models.analyze бере його на кожен виклик), тож пости Telegram і «Аналіз тексту» не чекають на весь цикл."""
        con = sqlite3.connect(WEB_DB, timeout=120)
        try:
            todo = unscored(con, SCORES_RUN, newest=True, limit=self.max_articles)
            self._backlog = len(todo) >= self.max_articles      # лишилися неоцінені — наступний цикл раніше
            done = 0
            for b in range(0, len(todo), 16):
                done += score_chunk(con, todo[b:b + 16], lambda t: self.models.analyze(t, kind="article"), SCORES_RUN)
                self.status["scoring"] = f"{min(b + 16, len(todo))}/{len(todo)}"
            return done
        finally:
            con.close()
            self.status.pop("scoring", None)

    # ---------- 3. база застосунку ----------

    def _export_articles(self) -> int:
        app = sqlite3.connect(self.app_db, timeout=60)
        have = {r[0] for r in app.execute("SELECT id FROM news WHERE kind = 'web'")}
        web = sqlite3.connect(WEB_DB, timeout=120)
        rows = [r for r in web.execute(ARTICLE_SQL, (SCORES_RUN,)).fetchall() if f"{r[0]}/{r[1]}" not in have]
        st = site_titles(web)
        news = [article_news(web, r, SCORES_RUN, st) for r in rows]   # ath = None: модель уже для статей
        self._lead_politics(web, news)
        # сайти: нові — додаємо (як пакетний експорт), кількість зібраних статей — оновлюємо
        sites = web.execute("SELECT c.handle, c.title, c.grp, c.ref_label, c.url, COUNT(p.msg_id) FROM channels c "
                            "LEFT JOIN posts p ON p.channel = c.handle AND p.source != 'alt' GROUP BY c.handle").fetchall()
        web.close()
        known = {r[0] for r in app.execute("SELECT channel FROM sources")}
        app.executemany('INSERT INTO sources (channel, title, "group", ref_label, posts, window_posts, kind, url, notes) '
                        "VALUES (?,?,?,?,?,?,'web',?,'SQI сайту ще не обчислено')",
                        [(h, t, GROUP.get(g, "unlabeled"), r, n, n, u) for h, t, g, r, u, n in sites if h not in known])
        app.executemany("UPDATE sources SET posts = ?, window_posts = ? WHERE channel = ? AND kind = 'web'",
                        [(n, n, h) for h, *_, n in sites])
        now = _now()
        cols = NEWS_COLS + ["ingested_at"]
        app.executemany(f"INSERT OR IGNORE INTO news ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                        [[x[c] for c in NEWS_COLS] + [now] for x in sorted(news, key=lambda x: x["date"])])
        app.commit(); app.close()
        if self.mt is not None:
            self.mt.add([x["title"] for x in news], [x["text"] for x in news])
        return len(news)

    def _lead_politics(self, web: sqlite3.Connection, news: list[dict]) -> None:
        """Політичний шар статей — за ЛІДОМ (заголовок + 1 000 символів), як пакетний export_web_factcheck
        --article-targets targets_xlmr_claude_aug_v2_ens_lead (перевірка article_targets_eval_v1: політичність α 0,49 → 0,74,
        мішень+тон 0,45 → 0,63 проти max по абзацах). Наративи статей не показуємо (обидві одиниці відтворюють їх погано).
        Статті коротші за 200 символів — як і в пакетному оцінюванні, лишаються з оцінкою по абзацах."""
        todo = []
        for x in news:
            t, txt = web.execute("SELECT title, text FROM posts WHERE channel = ? AND msg_id = ?", (x["channel"], x["msg_id"])).fetchone() or (None, None)
            x["narratives"], x["narr_p"] = "[]", 0.0
            if len(txt or "") >= 200:
                todo.append((x, lead(t, txt)))
        for b in range(0, len(todo), 16):
            part = todo[b:b + 16]
            for (x, _), r in zip(part, self.models.political([ld for _, ld in part])):
                x["relevant_p"] = r["relevant_p"]
                x["targets"] = json.dumps(r["targets"], ensure_ascii=False)

    def _export_refutations(self) -> list[dict]:
        app = sqlite3.connect(self.app_db, timeout=60)
        have = {r[0] for r in app.execute("SELECT id FROM refutations")}
        fc = sqlite3.connect(FC_DB, timeout=120)
        refs = [refutation(fc, r) for r in fc.execute(REFUTATION_SQL).fetchall() if f"{r[0]}/{r[1]}" not in have]
        fc.close()
        app.executemany(f"INSERT OR IGNORE INTO refutations ({','.join(REF_COLS)}) VALUES ({','.join('?' * len(REF_COLS))})",
                        [[r[c] for c in REF_COLS] for r in refs])
        app.commit(); app.close()
        if self.mt is not None:  # короткі — як «заголовки»: назва матеріалу й спростоване твердження
            self.mt.add([r["title"] for r in refs] + [r["claim"] for r in refs])
        return refs

    # ---------- e5 ----------

    def _embed(self, texts: list[str], chunk: int = 256) -> np.ndarray:
        """Ембедінги e5 моделі живих тем (та сама intfloat/multilingual-e5-base, префікс «passage: ») з кешем у пам'яті.
        Пачками під замком GPU — між пачками моделі доступні постам Telegram і аналізу тексту."""
        keys = [hashlib.md5(t.encode("utf-8")).hexdigest() for t in texts]
        if len(self._emb) > 300_000:             # пам'ять не росте без меж (≈ 1 ГБ); кеш наповниться знову
            self._emb = {}
        miss = list({k: i for i, k in enumerate(keys) if k not in self._emb}.values())
        for s in range(0, len(miss), chunk):
            idx = miss[s:s + chunk]
            with self.models.lock if self.topics.device.type == "cuda" else nullcontext():  # e5 на процесорі GPU не займає
                E = self.topics._embed([texts[i] for i in idx])
            for i, v in zip(idx, E):
                self._emb[keys[i]] = v
        return np.stack([self._emb[k] for k in keys]) if keys else np.zeros((0, 768), np.float32)

    # ---------- 4. теми статей ----------

    def assign_topics(self) -> dict:
        """Статті за горизонт живих тем → найближча тема (центроїд її постів), активна в час статті ± 24 год, ≥ 0,92.
        Викликається й після кожного оновлення живих тем (повільний цикл постів), бо номери L-тем можуть змінюватися."""
        if self.topics is None:
            return {}
        import pandas as pd
        since = (datetime.now(timezone.utc) - timedelta(hours=TOPIC_HORIZON_H)).isoformat(timespec="seconds")
        app = sqlite3.connect(self.app_db, timeout=60)
        arts = pd.read_sql("SELECT id, date, title, text, topic_id FROM news WHERE kind = 'web' AND date >= ?", app, params=(since,))
        if arts.empty:
            app.close()
            return {"articles": 0}
        posts = pd.read_sql("SELECT id, topic_id FROM news WHERE (kind IS NULL OR kind = 'telegram') AND date >= ? "
                            "AND topic_id IS NOT NULL AND topic_id != ''", app,
                            params=((datetime.now(timezone.utc) - timedelta(hours=TOPIC_HORIZON_H + TOPIC_MARGIN_H))
                                    .isoformat(timespec="seconds"),))
        with self.models.lock:           # знімок: живі теми оновлюють кеш під тим самим замком
            cache = dict(self.topics.cache)
        posts = posts[posts.id.isin(list(cache))]   # ембедінги постів уже порахували живі теми
        topics = pd.read_sql('SELECT id, start, "end" FROM topics', app).drop_duplicates("id", keep="last")
        topics = topics[topics.id.isin(set(posts.topic_id))].reset_index(drop=True)
        new = {}
        if len(topics):
            cent = np.stack([(lambda c: c / np.linalg.norm(c))(np.mean([cache[i] for i in posts.id[posts.topic_id == t]], 0))
                             for t in topics.id])
            E = self._embed([article_text(t, x)[:ART_CHARS] for t, x in zip(arts.title, arts.text)])
            ts = pd.to_datetime(arts.date, utc=True, format="ISO8601")
            lo = pd.to_datetime(topics.start, utc=True, format="ISO8601") - pd.Timedelta(hours=TOPIC_MARGIN_H)
            hi = pd.to_datetime(topics["end"], utc=True, format="ISO8601") + pd.Timedelta(hours=TOPIC_MARGIN_H)
            for i, (aid, t) in enumerate(zip(arts.id, ts)):
                m = np.flatnonzero(((lo <= t) & (t <= hi)).to_numpy())
                if len(m):
                    s = cent[m] @ E[i]
                    if s.max() >= TOPIC_TH:
                        new[aid] = topics.id[m[int(np.argmax(s))]]
        upd = [(new.get(a), a) for a, old in zip(arts.id, arts.topic_id) if new.get(a) != (old or None)]
        if upd:
            app.executemany("UPDATE news SET topic_id = ? WHERE id = ?", upd)
            app.commit()
        app.close()
        return {"articles": int(len(arts)), "with_topic": len(new), "changed": len(upd)}

    # ---------- 5. збіги зі спростуваннями ----------

    def _match(self, new_refs: list[dict]) -> int:
        app = sqlite3.connect(self.app_db, timeout=60)
        start = int(app.execute("SELECT value FROM meta WHERE key = ?", (META_ROWID,)).fetchone()[0])
        top = app.execute("SELECT COALESCE(MAX(rowid), 0) FROM news").fetchone()[0]
        refs = [dict(zip(("id", "claim", "verdict", "date"), r)) for r in
                app.execute("SELECT id, claim, verdict, date FROM refutations")]
        # текст для пошуку — як у research/11_factcheck/nli_rerank.py: пост цілком, стаття — назва + 600 символів
        text = ("CASE WHEN kind = 'web' THEN COALESCE(title, '') || char(10) || substr(text, 1, 600) ELSE text END, "
                "CASE WHEN kind = 'web' THEN COALESCE(title, '') || ' ' || substr(text, 1, 1500) ELSE text END")  # + для позиції
        last = app.execute("SELECT max(date) FROM news").fetchone()[0]
        recent = f"SELECT id, date, {text} FROM news WHERE date >= date(?, ?)"
        if self._idf is None or (datetime.now(timezone.utc) - self._idf_at) > timedelta(hours=24):
            # IDF основ — по постах і статтях за 60 днів (раз на добу)
            self._idf = claims.build_idf([r[2] or "" for r in app.execute(recent, (last, f"-{MATCH_DAYS} days"))])
            self._idf_at = datetime.now(timezone.utc)
        fresh = app.execute(f"SELECT id, date, {text} FROM news WHERE rowid > ? AND rowid <= ?", (start, top)).fetchall()
        matches = claims.find_matches(refs, fresh, self._embed, self._idf) if fresh else []
        if claims.candidates(new_refs):
            pool = app.execute(recent, (last, f"-{MATCH_DAYS} days")).fetchall()
            matches += claims.find_matches(new_refs, pool, self._embed, self._idf)
        cols = [r[1] for r in app.execute("PRAGMA table_info(claim_matches)")]
        keys = [c for c in ("ref_id", "news_id", "score", "overlap", "after", "stance", "method") if c in cols]
        app.executemany(f"INSERT OR IGNORE INTO claim_matches ({','.join(keys)}) VALUES ({','.join('?' * len(keys))})",
                        [[int(x[k]) if k == "after" else x[k] for k in keys] for x in matches])
        app.execute("UPDATE meta SET value = ? WHERE key = ?", (str(top), META_ROWID))
        app.commit(); app.close()
        return len(matches)

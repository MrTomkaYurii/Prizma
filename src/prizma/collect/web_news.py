"""Збір статей новинних сайтів (крок 10, `research/10_online_media`).

Звідки: реєстр `configs/sources/sites_seed.csv` (сайт, група, стрічка RSS, sitemap, мовні версії).
Як: нові статті — зі стрічки RSS (або sitemap, якщо стрічки немає); архів — з sitemap за період.
Текст — trafilatura (без меню, реклами й коментарів), абзаци — окремою таблицею (моделі бачать ≈ 512 токенів).
Іншомовна версія тієї самої статті (uk ↔ ru, за <link rel="alternate" hreflang>) зберігається окремим рядком
і зв'язується полем `alt_url` — це природні пари від однієї редакції для тесту мовного ярлика.

Куди: окрема база PRIZMA_HOME/data/web/articles.sqlite з тими самими таблицями `channels` і `posts`, що й у
Telegram (сайт = «канал» `web:<домен>`, стаття = «пост» з `msg_id` = хеш URL) + колонки `kind`, `url`, `title`,
`lang`, `alt_url` і таблиця `article_paragraphs`. Окремо — щоб живий конвеєр Telegram не підхопив статті
до перевірки перенесення моделей (етапи 4–6 плану); об'єднання — на етапі 9.

Ввічливість: robots.txt, один потік і пауза ≥ `delay` с на кожен сайт, власний User-Agent, лише публічні сторінки.
Обхід блокувань (VPN, дзеркала) не використовується: недоступний сайт просто пропускається.

Запуск (з кореня репозиторію):
  python -m prizma.collect.web_news --mode rss --run web_rss_v1
  python -m prizma.collect.web_news --mode archive --since 2026-02-05 --until 2026-10-15 --per-day 20 --run web_archive_v1
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import random
import re
import sqlite3
import threading
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin, urlparse, urlunparse

import requests
import trafilatura
from bs4 import BeautifulSoup

from prizma.config import DATA_DIR, REPO_ROOT, REPORTS_DIR

WEB_DIR = DATA_DIR / "web"
DB_PATH = WEB_DIR / "articles.sqlite"
SITES_CSV = REPO_ROOT / "configs" / "sources" / "sites_seed.csv"
UA = "Mozilla/5.0 (PRIZMA research; +https://github.com/MrTomkaYurii)"
EN_PATH = __import__("re").compile(r"/(en|eng)(/|$)")   # англомовні версії сайтів не беремо
MIN_CHARS = 300          # коротше — не стаття (анонс, відео без тексту, сторінка рубрики)
ATOM = "{http://www.w3.org/2005/Atom}"
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

SCHEMA = """
CREATE TABLE IF NOT EXISTS channels (
    handle TEXT PRIMARY KEY,      -- web:<домен>
    title TEXT,
    grp TEXT,                     -- imi_white / unlabeled / sanctioned
    ref_label TEXT,               -- high / low / порожньо
    kind TEXT DEFAULT 'web',
    url TEXT,
    paired_channel TEXT,          -- Telegram-канал тієї самої редакції (якщо є)
    checked_at TEXT
);
CREATE TABLE IF NOT EXISTS posts (
    channel TEXT NOT NULL,        -- handle сайту
    msg_id INTEGER NOT NULL,      -- стабільний хеш нормалізованої URL
    date TEXT NOT NULL,           -- час публікації, UTC, ISO 8601
    text TEXT,                    -- повний текст статті (заголовок не входить)
    views INTEGER, forwards INTEGER, fwd_from TEXT,
    has_photo INTEGER DEFAULT 0, photo_path TEXT, photo_url TEXT, grouped_id INTEGER,
    source TEXT,                  -- rss / sitemap / alt (іншомовна версія)
    collected_at TEXT,
    kind TEXT DEFAULT 'web',
    url TEXT,
    title TEXT,
    lang TEXT,                    -- uk / ru / … (з <html lang> або hreflang)
    alt_url TEXT,                 -- іншомовна версія тієї самої статті
    run TEXT,                     -- назва запуску збору
    verdict TEXT,                 -- вердикт фактчекера з заголовка («фейк», «маніпуляція», …); для новин — порожньо
    PRIMARY KEY (channel, msg_id)
);
CREATE INDEX IF NOT EXISTS idx_posts_date ON posts(date);
CREATE INDEX IF NOT EXISTS idx_posts_url ON posts(url);
CREATE TABLE IF NOT EXISTS article_paragraphs (
    channel TEXT NOT NULL, msg_id INTEGER NOT NULL, idx INTEGER NOT NULL, text TEXT,
    PRIMARY KEY (channel, msg_id, idx)
);
CREATE TABLE IF NOT EXISTS failures (url TEXT PRIMARY KEY, channel TEXT, reason TEXT, at TEXT);
"""

_db_lock = threading.Lock()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=60, check_same_thread=False)
    con.executescript(SCHEMA)
    if "verdict" not in {r[1] for r in con.execute("PRAGMA table_info(posts)")}:   # бази, створені до кроку 11
        con.execute("ALTER TABLE posts ADD COLUMN verdict TEXT")
    return con


def norm_url(u: str) -> str:
    """Нормалізація для дедуплікації: https, без www, без параметрів і якорів, без кінцевого «/»."""
    p = urlparse(u.strip())
    host = p.netloc.lower().removeprefix("www.")
    return urlunparse(("https", host, p.path.rstrip("/") or "/", "", "", ""))


def url_id(u: str) -> int:
    return int(hashlib.sha1(norm_url(u).encode()).hexdigest()[:15], 16)


def load_sites(only: list[str] | None = None, registry: Path = SITES_CSV) -> list[dict]:
    with open(registry, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if only:
        rows = [r for r in rows if any(o in r["handle"] for o in only)]
    return rows


class Site:
    """Один сайт = один потік із паузою між запитами (ввічливість) і перевіркою robots.txt."""

    def __init__(self, row: dict, delay: float):
        self.row, self.delay, self.last = row, delay, 0.0
        self.handle, self.base = row["handle"], row["url"].rstrip("/")
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        self.rp = robotparser.RobotFileParser()
        try:
            self.rp.parse(self.get(self.base + "/robots.txt").text.splitlines())
        except Exception:
            self.rp = None

    def get(self, url: str, timeout: int = 20) -> requests.Response:
        wait = self.delay - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        self.last = time.time()
        r = self.s.get(url, timeout=timeout)
        r.raise_for_status()
        return r

    def allowed(self, url: str) -> bool:
        return self.rp is None or self.rp.can_fetch(UA, url)

    # --- пошук адрес статей ---
    def from_rss(self) -> list[tuple[str, str | None]]:
        root = ET.fromstring(self.get(self.row["feed"]).content)
        out = []
        for it in root.findall(".//item") or root.findall(f".//{ATOM}entry"):
            link = it.findtext("link") or (it.find(f"{ATOM}link").get("href") if it.find(f"{ATOM}link") is not None else None)
            d = it.findtext("pubDate") or it.findtext(f"{ATOM}updated") or it.findtext(f"{ATOM}published")
            if link:
                out.append((link.strip(), _iso(d)))
        return out

    def from_sitemap(self, since: str, until: str, max_maps: int = 600) -> list[tuple[str, str | None]]:
        """Обхід sitemap (індекс → дочірні карти) з відсіюванням за lastmod / датою в адресі карти."""
        todo, seen, urls, n = [self.row["sitemap"]], set(), {}, 0
        while todo and n < max_maps:
            sm = todo.pop(0)
            if sm in seen:
                continue
            seen.add(sm)
            n += 1
            try:
                raw = self.get(sm, timeout=40).content
                if raw[:2] == b"\x1f\x8b":                  # карти *.xml.gz (ZN.UA, Радіо Свобода)
                    raw = gzip.decompress(raw)
                root = ET.fromstring(raw)
            except Exception:
                continue
            for e in root.findall(f"{SM}sitemap"):
                loc, lm = e.findtext(f"{SM}loc"), _iso(e.findtext(f"{SM}lastmod"))
                if not loc:
                    continue
                if lm and lm[:10] < since:
                    continue
                ym = re.search(r"(20\d\d)[-_/]?(\d\d)", loc)
                if ym:   # карта за місяць / за діапазон днів: запас в один місяць до початку періоду
                    m = int(ym.group(1)) * 12 + int(ym.group(2)) - 1
                    lo_m = int(since[:4]) * 12 + int(since[5:7]) - 2
                    hi_m = int(until[:4]) * 12 + int(until[5:7]) - 1
                    if not (lo_m <= m <= hi_m):
                        continue
                todo.append(loc.strip())
            for e in root.findall(f"{SM}url"):
                loc = e.findtext(f"{SM}loc")
                lm = _iso(e.findtext(f"{SM}lastmod")) or _iso(e.findtext(".//{http://www.google.com/schemas/sitemap-news/0.9}publication_date"))
                if loc and (lm is None or since <= lm[:10] <= until):
                    urls[loc.strip()] = lm
        return list(urls.items())

    # --- завантаження статті ---
    def fetch_article(self, url: str) -> dict | None:
        html = self.get(url).text
        text = trafilatura.extract(html, include_comments=False, include_tables=False, favor_precision=True)
        if not text or len(text) < MIN_CHARS:
            return None
        meta = trafilatura.extract_metadata(html)
        soup = BeautifulSoup(html, "html.parser")
        lang = (soup.html.get("lang") if soup.html else None) or None
        alts = {}
        for l in soup.select('link[rel="alternate"][hreflang]'):
            hl = (l.get("hreflang") or "").lower()[:2]
            if hl in ("uk", "ru") and l.get("href"):
                alts[hl] = urljoin(url, l["href"])
        lang = norm_lang(lang, text)
        img = soup.select_one('meta[property="og:image"]')
        return {"url": url, "title": meta.title if meta else None, "date": published(soup) or (_iso(meta.date) if meta and meta.date else None),
                "text": text, "lang": lang, "alts": alts, "photo_url": img.get("content") if img else None}


def published(soup: BeautifulSoup) -> str | None:
    """Точний час публікації: article:published_time → JSON-LD datePublished → <time datetime>."""
    for sel in ('meta[property="article:published_time"]', 'meta[itemprop="datePublished"]', 'meta[name="pubdate"]'):
        m = soup.select_one(sel)
        if m and m.get("content") and "T" in m["content"]:
            return _iso(m["content"])
    for sc in soup.select('script[type="application/ld+json"]'):
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', sc.string or "")
        if m and "T" in m.group(1):
            return _iso(m.group(1))
    t = soup.select_one("time[datetime]")
    if t and "T" in t["datetime"]:
        return _iso(t["datetime"])
    return None


def norm_lang(lang: str | None, text: str) -> str | None:
    """Мова з <html lang> (ua → uk); якщо не вказана — за характерними літерами."""
    lang = (lang or "").lower()[:2]
    lang = {"ua": "uk"}.get(lang, lang)
    if lang in ("uk", "ru", "en"):
        return lang
    uk, ru = len(re.findall(r"[іїєґІЇЄҐ]", text)), len(re.findall(r"[ыэъёЫЭЪЁ]", text))
    return "uk" if uk > ru else "ru" if ru > uk else None


def _iso(d: str | None) -> str | None:
    if not d:
        return None
    d = d.strip()
    try:
        dt = parsedate_to_datetime(d)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(d.replace("Z", "+00:00"))
        except ValueError:
            m = re.match(r"\d{4}-\d\d-\d\d", d)
            return m.group(0) + "T00:00:00+00:00" if m else None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def paragraphs(text: str) -> list[str]:
    """Абзаци статті; дрібні (підписи, «Читайте також») приклеюються до сусідніх."""
    out, buf = [], ""
    for p in (x.strip() for x in text.split("\n")):
        if not p:
            continue
        buf = f"{buf} {p}".strip() if buf else p
        if len(buf) >= 120:
            out.append(buf)
            buf = ""
    if buf:
        (out.__setitem__(-1, out[-1] + " " + buf) if out else out.append(buf))
    return out


VERDICT = re.compile(r"^\s*(фейк|фотофейк|відеофейк|маніпуляція|неправда|напівправда|правда|перебільшення|"
                     r"фейк|манипуляция|неправда|полуправда|fake|manipulation)\b", re.I)
VERDICT_URL = {"feiki": "фейк", "pravda": "правда"}


def verdict_of(title: str | None, url: str) -> str | None:
    """Вердикт фактчекера: з початку заголовка («Фейк: …») або з розділу в адресі (behindthenews: /feiki/, /pravda/)."""
    m = VERDICT.match(title or "")
    if m:
        return m.group(1).lower()
    for k, v in VERDICT_URL.items():
        if f"/{k}/" in url:
            return v
    return None


def save(con, site: Site, art: dict, source: str, run: str, date_hint: str | None, alt_url: str | None = None) -> bool:
    date = art["date"] if art["date"] and not art["date"].endswith("T00:00:00+00:00") else (date_hint or art["date"])
    if not date:
        return False
    mid = url_id(art["url"])
    row = (site.handle, mid, date, art["text"], 1 if art["photo_url"] else 0, art["photo_url"], source, now(),
           "web", norm_url(art["url"]), art["title"], art["lang"], alt_url, run, verdict_of(art["title"], art["url"]))
    paras = paragraphs(art["text"])
    with _db_lock:
        con.execute("INSERT OR IGNORE INTO posts (channel, msg_id, date, text, has_photo, photo_url, source, collected_at, "
                    "kind, url, title, lang, alt_url, run, verdict) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
        con.executemany("INSERT OR IGNORE INTO article_paragraphs VALUES (?,?,?,?)",
                        [(site.handle, mid, i, p) for i, p in enumerate(paras)])
        con.commit()
    return True


def known_urls(con, handle: str) -> set[str]:
    with _db_lock:
        a = {r[0] for r in con.execute("SELECT url FROM posts WHERE channel=?", (handle,))}
        b = {r[0] for r in con.execute("SELECT url FROM failures WHERE channel=?", (handle,))}
    return a | b


def fail(con, handle: str, url: str, reason: str) -> None:
    with _db_lock:
        con.execute("INSERT OR REPLACE INTO failures VALUES (?,?,?,?)", (norm_url(url), handle, reason[:200], now()))
        con.commit()


def sample_per_day(cands: list[tuple[str, str | None]], per_day: int, seed: int = 13) -> list[tuple[str, str | None]]:
    """Рівномірна вибірка: не більше per_day статей на день — щоб великі сайти не домінували в корпусі."""
    by = defaultdict(list)
    for u, d in cands:
        by[(d or "")[:10]].append((u, d))
    rnd, out = random.Random(seed), []
    for day in sorted(by):
        xs = sorted(by[day])
        rnd.shuffle(xs)
        out += xs[:per_day] if day else xs[:per_day]
    return out


def collect_site(row: dict, con, args) -> dict:
    st = {"site": row["handle"], "found": 0, "new": 0, "saved": 0, "alt_saved": 0, "skipped_short": 0, "errors": 0,
          "robots_blocked": 0}
    try:
        site = Site(row, args.delay)
        today = datetime.now(timezone.utc).date()
        lo = args.since or (today - timedelta(days=args.rss_days)).isoformat()
        hi = args.until or today.isoformat()
        if args.mode == "rss" and row["feed"]:
            cands = site.from_rss()
        else:
            cands = site.from_sitemap(lo, hi)
            if args.mode == "rss":                      # сайт без RSS: лише свіжі адреси з sitemap
                cands = sorted(cands, key=lambda x: x[1] or "", reverse=True)[:100]
        st["found"] = len(cands)
        have = known_urls(con, row["handle"])
        cands = [(u, d) for u, d in cands if norm_url(u) not in have and not EN_PATH.search(u)]
        if row.get("url_filter"):                         # лише потрібні розділи сайту (напр. лише спростування)
            rx = re.compile(row["url_filter"])
            cands = [(u, d) for u, d in cands if rx.search(u)]
        if args.mode == "archive":
            cands = sample_per_day(cands, args.per_day)
        if args.limit:
            cands = cands[: args.limit]
        st["new"] = len(cands)
        want_alt = "ru" in row["lang_versions"] and "uk" in row["lang_versions"]
        for i, (u, d) in enumerate(cands):
            if not site.allowed(u):
                st["robots_blocked"] += 1
                continue
            try:
                art = site.fetch_article(u)
            except Exception as e:
                st["errors"] += 1
                fail(con, row["handle"], u, f"{type(e).__name__}: {e}")
                continue
            if art is None:
                st["skipped_short"] += 1
                fail(con, row["handle"], u, "short")
                continue
            dt = (art["date"] if art["date"] and not art["date"].endswith("T00:00:00+00:00") else d or art["date"]) or ""
            if art["lang"] not in args.langs or not (lo <= dt[:10] <= hi):
                st["skipped_filter"] = st.get("skipped_filter", 0) + 1
                fail(con, row["handle"], u, f"filter lang={art['lang']} date={dt[:10]}")
                continue
            other = None
            if want_alt and (args.mode == "rss" or i % args.alt_every == 0):
                tgt = "ru" if (art["lang"] or "uk") == "uk" else "uk"
                other = art["alts"].get(tgt)
                if other and norm_url(other) == norm_url(u):
                    other = None
            if save(con, site, art, args.mode if args.mode == "rss" and row["feed"] else "sitemap", args.run, d,
                    norm_url(other) if other else None):
                st["saved"] += 1
            if other and norm_url(other) not in have and site.allowed(other):
                try:
                    alt = site.fetch_article(other)
                    if alt and save(con, site, alt, "alt", args.run, art["date"] or d, norm_url(u)):
                        st["alt_saved"] += 1
                except Exception as e:
                    fail(con, row["handle"], other, f"{type(e).__name__}: {e}")
            if args.verbose and (i + 1) % 50 == 0:
                print(f"  {row['handle']}: {i + 1}/{len(cands)}", flush=True)
    except Exception as e:
        st["fatal"] = f"{type(e).__name__}: {e}"[:200]
    with _db_lock:
        con.execute("INSERT INTO channels (handle, title, grp, ref_label, kind, url, paired_channel, checked_at) "
                    "VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(handle) DO UPDATE SET checked_at=excluded.checked_at",
                    (row["handle"], row["title"], row["group"], row["ref_label"] or None, "web", row["url"],
                     row["paired_channel"] or None, now()))
        con.commit()
    print(json.dumps(st, ensure_ascii=False), flush=True)
    return st


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mode", choices=["rss", "archive"], default="rss")
    ap.add_argument("--run", required=True, help="назва запуску (пишеться в posts.run і reports/m10_online_media/<run>)")
    ap.add_argument("--since"), ap.add_argument("--until")
    ap.add_argument("--per-day", type=int, default=20, help="архів: макс. статей на день на сайт")
    ap.add_argument("--alt-every", type=int, default=3, help="архів: іншомовна версія для кожної N-ї статті")
    ap.add_argument("--sites", nargs="*", help="лише ці сайти (частина домену)")
    ap.add_argument("--limit", type=int, default=0, help="макс. статей на сайт (для проби)")
    ap.add_argument("--delay", type=float, default=1.5, help="пауза між запитами до одного сайту, с")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rss-days", type=int, default=7, help="режим rss: брати статті не старші за N днів")
    ap.add_argument("--registry", default=str(SITES_CSV), help="реєстр сайтів (CSV)")
    ap.add_argument("--db", default=str(DB_PATH), help="база для збереження")
    ap.add_argument("--langs", default="uk,ru", help="мови, які зберігаємо")
    ap.add_argument("--reports", default="m10_online_media", help="тека звітів у reports/")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    args.langs = args.langs.split(",")
    con = connect(Path(args.db))
    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as ex:
        stats = list(ex.map(lambda r: collect_site(r, con, args), load_sites(args.sites, Path(args.registry))))
    out = REPORTS_DIR / args.reports / args.run
    out.mkdir(parents=True, exist_ok=True)
    summary = {"run": args.run, "mode": args.mode, "since": args.since, "until": args.until, "per_day": args.per_day,
               "started": datetime.fromtimestamp(t0, timezone.utc).isoformat(timespec="seconds"),
               "minutes": round((time.time() - t0) / 60, 1), "sites": stats,
               "total_saved": sum(s["saved"] for s in stats), "total_alt": sum(s["alt_saved"] for s in stats)}
    (out / "collect_stats.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Збережено статей: {summary['total_saved']} (+ іншомовних версій {summary['total_alt']}) за {summary['minutes']} хв")


if __name__ == "__main__":
    main()

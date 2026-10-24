"""Монітор сервісу моделей у консолі: що зараз робить відеокарта, скільки постів чекає, цикл сайтів, переклад.

    python research/_automation/watch_service.py

Лише читає GET /status сервісу (:8077) і бази — на сервіс не впливає. Ctrl+C — закрити.
"""
import json
import sqlite3
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
URL = "http://127.0.0.1:8077/status"
POSTS = Path(r"C:\prizma\data\telegram\posts.sqlite")
Y, G, R, C, D, B, X = "\x1b[93m", "\x1b[92m", "\x1b[91m", "\x1b[96m", "\x1b[90m", "\x1b[1m", "\x1b[0m"
SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


def bar(frac, width=30, col=Y):
    n = int(round(max(0.0, min(1.0, frac)) * width))
    return f"{col}{'█' * n}{D}{'░' * (width - n)}{X}"


def gpu():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout
        u, mu, mt, tc = [int(x.strip()) for x in out.strip().split(",")]
        return u, mu / 1024, mt / 1024, tc
    except Exception:
        return None


def ago(iso):
    if not iso:
        return "ще не було"
    s = (datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds()
    return f"{int(s)} с тому" if s < 90 else f"{int(s // 60)} хв тому"


def backlog(app_db, hours=48):
    """Скільки зібраних постів Telegram ще не дійшли до бази застосунку (за останні hours год)."""
    try:
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
        p = sqlite3.connect(f"file:{POSTS.as_posix()}?mode=ro", uri=True, timeout=2)
        a = sqlite3.connect(f"file:{Path(app_db).as_posix()}?mode=ro", uri=True, timeout=2)
        n_tg = p.execute("SELECT count(*) FROM posts WHERE date >= ?", (since,)).fetchone()[0]
        n_app = a.execute("SELECT count(*) FROM news WHERE COALESCE(kind, '') != 'web' AND date >= ?", (since,)).fetchone()[0]
        newest = a.execute("SELECT max(ingested_at) FROM news WHERE COALESCE(kind, '') != 'web'").fetchone()[0]
        return n_tg, n_app, newest
    except Exception:
        return None


def render(k):
    try:
        st = json.loads(urllib.request.urlopen(URL, timeout=3).read())
    except Exception:
        return f"{B}{Y}ПРИЗМА · сервіс моделей{X}\n\n {R}Сервіс не відповідає на :8077{X} — не запущено або ще вантажить моделі."
    live, web, tr = st.get("live") or {}, st.get("web") or {}, st.get("translate") or {}
    sp = SPIN[k % len(SPIN)]
    out = [f"{B}{Y}ПРИЗМА · сервіс моделей{X}   {D}{datetime.now():%H:%M:%S}{X}", ""]
    g = gpu()
    if g:
        u, mu, mt, tc = g
        out.append(f" Відеокарта  {bar(u / 100, 30, G if u > 50 else D)} {u:3d} %   пам'ять {bar(mu / mt, 12)} {mu:.1f}/{mt:.0f} ГБ   {tc} °C")
    out.append("")
    # --- Telegram ---
    cyc = live.get("cycles", 0)
    busy = cyc == 0 or (live.get("next_fast") and datetime.fromisoformat(live["next_fast"]) < datetime.now(timezone.utc))
    out.append(f" {B}Telegram (живий конвеєр){X}")
    out.append(f"   збір з Telegram: {G + 'працює' if live.get('collect_ok') else R + 'недоступний'}{X} · останній {ago(live.get('last_collect'))}")
    bl = backlog(live.get("app_db", "")) if live.get("app_db") else None
    if bl:
        n_tg, n_app, newest = bl
        wait = max(0, n_tg - n_app)
        out.append(f"   за 48 год: зібрано {n_tg} · у застосунку {n_app} · {Y}чекають на моделі {wait}{X}  {bar(n_app / max(n_tg, 1), 24, G)}")
        out.append(f"   останній пост у застосунку: {D}{newest or '—'}{X}")
    if live.get("analyzing"):
        a_, b_ = map(int, live["analyzing"].split("/"))
        out.append(f"   {C}{sp} моделі розбирають пости{X} {bar(a_ / max(b_, 1), 24)} {a_}/{b_} (малий потік — по одному, хвіст — пачками по 32)")
    elif busy:
        out.append(f"   {C}{sp} збір нових постів / підготовка циклу{X}")
    out.append(f"   циклів: {cyc} · нових постів усього: {live.get('total_new', 0)} · останній цикл: {ago(live.get('last_cycle'))}")
    if live.get("error"):
        out.append(f"   {R}помилка: {live['error'][:120]}{X}")
    out.append("")
    # --- сайти ---
    out.append(f" {B}Сайти й фактчекери{X}")
    if web.get("scoring"):
        a, b = map(int, str(web["scoring"]).split("/"))
        out.append(f"   {C}{sp} оцінювання статей{X} {bar(a / max(b, 1), 24)} {a}/{b}")
    elif web.get("running"):
        out.append(f"   {C}{sp} збір статей і спростувань (RSS){X}")
    out.append(f"   циклів: {web.get('runs', 0)} · останній: {ago(web.get('last_run'))}" + (f" · {R}{web['error'][:80]}{X}" if web.get("error") else ""))
    out.append("")
    # --- переклад ---
    if tr:
        out.append(f" {B}Переклад (EN){X}")
        out.append(f"   запитів {tr.get('requests', 0)} · речень {tr.get('sentences', 0)} (з кешу {tr.get('cached', 0)})"
                   + (f" · у черзі потоку {tr['queue']}" if "queue" in tr else ""))
        out.append("")
    out.append(f" {D}Оновлення кожні 2 с · Ctrl+C — закрити монітор (сервіс працює далі){X}")
    return "\n".join(out)


def main():
    k = 0
    try:
        while True:
            sys.stdout.write("\x1b[2J\x1b[H" + render(k) + "\n")
            sys.stdout.flush()
            k += 1
            time.sleep(2)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

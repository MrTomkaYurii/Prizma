"""Окно прогресу збору статей: таблиця по сайтах, оновлюється кожні N секунд (Ctrl+C — вихід).

Що показує для кожного сайту:
  статей     — збережено статей (без іншомовних версій);
  пари       — скільки статей мають іншомовну версію (uk ↔ ru);
  днів       — скільки днів періоду вже покрито хоча б однією статтею, і відсоток покриття;
  відкинуто  — адреси, що не підійшли (короткий текст, не та мова чи дата, помилка завантаження).

Запуск:  python research/10_online_media/progress.py --run web_archive_v1 --since 2026-02-05 --until 2026-10-20
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from datetime import date
from pathlib import Path

DB = Path(r"C:\prizma\data\web\articles.sqlite")
LOG = Path(r"C:\prizma\data\web\web_archive_v1.log")


def bar(p: float, w: int = 20) -> str:
    n = int(round(p * w))
    return "█" * n + "░" * (w - n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="web_archive_v1")
    ap.add_argument("--since", default="2026-02-05")
    ap.add_argument("--until", default="2026-10-20")
    ap.add_argument("--per-day", type=int, default=20)
    ap.add_argument("--every", type=int, default=30)
    ap.add_argument("--db", default=str(DB), help="база (статті або спростування)")
    ap.add_argument("--log", default=str(LOG), help="журнал збору")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    db, log = Path(a.db), Path(a.log)
    days = (date.fromisoformat(a.until) - date.fromisoformat(a.since)).days + 1
    start = time.time()
    first_total = None
    while True:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
        rows = con.execute(
            "SELECT c.handle, c.grp, "
            " SUM(p.source != 'alt'), SUM(p.source != 'alt' AND p.alt_url IS NOT NULL), "
            " COUNT(DISTINCT CASE WHEN p.source != 'alt' THEN substr(p.date, 1, 10) END) "
            "FROM channels c LEFT JOIN posts p ON p.channel = c.handle AND p.run = ? AND substr(p.date,1,10) BETWEEN ? AND ? "
            "GROUP BY c.handle ORDER BY c.grp, c.handle", (a.run, a.since, a.until)).fetchall()
        fails = dict(con.execute("SELECT channel, COUNT(*) FROM failures GROUP BY channel").fetchall())
        con.close()
        total = sum(r[2] or 0 for r in rows)
        first_total = total if first_total is None else first_total
        rate = (total - first_total) / max((time.time() - start) / 60, 1e-9)
        os.system("cls" if os.name == "nt" else "clear")
        print(f"ЗБІР · {db.name} · запуск {a.run} · період {a.since} — {a.until} ({days} дн.) · {time.strftime('%H:%M:%S')}\n")
        print(f"{'сайт':<24}{'група':<11}{'статей':>7}{'пари':>6}  {'покриття днів':<34}{'відкинуто':>9}")
        print("─" * 93)
        for h, g, n, pairs, d in rows:
            n, pairs, d = n or 0, pairs or 0, d or 0
            print(f"{h.removeprefix('web:'):<24}{g:<11}{n:>7}{pairs:>6}  {bar(d / days)} {d:>3}/{days} {d / days:>4.0%}"
                  f"{fails.get(h, 0):>9}")
        print("─" * 93)
        print(f"Усього статей: {total} · швидкість: {rate:.0f} статей/хв (з моменту відкриття вікна)")
        if log.exists():
            tail = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-3:]
            print("\nОстанні рядки журналу:\n  " + "\n  ".join(t[:110] for t in tail))
            if any(t.startswith("Збережено статей") for t in tail):
                print("\n✅ Збір завершено.")
        print(f"\nОновлення кожні {a.every} с · Ctrl+C — закрити вікно (збір при цьому не зупиняється)")
        time.sleep(a.every)


if __name__ == "__main__":
    main()

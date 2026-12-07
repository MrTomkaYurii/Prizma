"""Нова версія бази застосунку з підсумковим індексом SQI-L (без поправки на подію).

Копіює найновішу app_vN.sqlite в app_v(N+1).sqlite і в копії замінює стовпці *_E таблиці sources значеннями без
поправки на подію (SQI, SQI_ci_lo, SQI_ci_hi). Стара база не змінюється.

    C:\\prizma\\.venv\\Scripts\\python.exe research/08_app/apply_sqil_db.py
"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.service.live import newest_app_db  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
src = newest_app_db()
dst = src.with_name(f"app_v{int(src.stem[5:]) + 1}.sqlite")
if dst.exists():
    raise SystemExit(f"{dst} вже існує")
a, b = sqlite3.connect(src), sqlite3.connect(dst)
a.backup(b)  # узгоджена копія разом із незаписаним журналом WAL
a.close()
cols = [r[1] for r in b.execute("PRAGMA table_info(sources)")]
pairs = [(c, c.replace("_E", "")) for c in cols if "_E" in c and c.replace("_E", "") in cols]
if not pairs:
    raise SystemExit(f"у sources немає стовпців *_E: {cols}")
b.execute("UPDATE sources SET " + ", ".join(f'"{e}" = "{r}"' for e, r in pairs))
b.commit()
print("замінено:", pairs)
print("новин у новій базі:", b.execute("SELECT COUNT(*) FROM news").fetchone()[0])
b.close()
print("нова база:", dst)

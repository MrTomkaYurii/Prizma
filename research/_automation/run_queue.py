"""Нічний конвеєр: запускає кроки дослідження по черзі, сам ухвалює рішення і пише підсумок.

    python research/_automation/run_queue.py research/_automation/queues/core_finish.py
    python research/_automation/run_queue.py <черга> --from 3        # продовжити з 3-го кроку
    python research/_automation/run_queue.py <черга> --dry-run       # лише показати план

Черга — звичайний .py-файл зі списком STEPS (див. queues/). Кожен крок:
    Step(name="...", cmd=[...],                      # команда (python підставляється автоматично, якщо cmd[0] — .py)
         gate=lambda: (True, "пояснення"),           # необов'язково: перевірка ПІСЛЯ кроку → продовжувати?
         on_gate_fail="stop" | "skip_next_group" | "continue",  # що робити, якщо перевірка не пройдена
         group="...",                                 # кроки однієї групи пропускаються разом
         optional=False)                              # True — помилка кроку не зупиняє чергу
Журнал і підсумок: reports/automation/<черга>_<дата-час>/ (log.txt — повний вивід, summary.md — коротко).
Підсумок також копіюється в reports/automation/LATEST.md — його варто читати першим вранці.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
PY = os.environ.get("PRIZMA_PYTHON", r"C:\prizma\.venv\Scripts\python.exe")


@dataclass
class Step:
    name: str
    cmd: list[str]
    gate: Callable[[], tuple[bool, str]] | None = None
    on_gate_fail: str = "stop"
    group: str | None = None
    optional: bool = False
    notes: list[str] = field(default_factory=list)


def load_queue(path: Path):
    spec = importlib.util.spec_from_file_location("queue", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["queue_mod"] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Нічний конвеєр кроків дослідження")
    ap.add_argument("queue", help="файл черги (.py зі списком STEPS)")
    ap.add_argument("--from", dest="start", type=int, default=1, help="почати з кроку N (нумерація з 1)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    qpath = Path(a.queue).resolve()
    q = load_queue(qpath)
    steps: list[Step] = q.STEPS
    title = getattr(q, "TITLE", qpath.stem)
    out = ROOT / "reports" / "automation" / f"{qpath.stem}_{datetime.now():%Y%m%d_%H%M}"
    if a.dry_run:
        for i, s in enumerate(steps, 1):
            print(f"{i:2d}. [{s.group or '-'}] {s.name}\n      {' '.join(s.cmd)}")
        return
    out.mkdir(parents=True, exist_ok=True)
    log = open(out / "log.txt", "a", encoding="utf-8")
    rows, skip_groups, stopped = [], set(), None
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    t_all = time.time()
    for i, s in enumerate(steps, 1):
        if i < a.start:
            continue
        if s.group and s.group in skip_groups:
            rows.append((i, s.name, "⏭ пропущено (рішення попереднього кроку)", "", 0)); continue
        cmd = [PY, *s.cmd] if s.cmd[0].endswith(".py") else s.cmd
        print(f"\n== [{i}/{len(steps)}] {s.name} · {datetime.now():%H:%M}", flush=True)
        log.write(f"\n\n===== [{i}] {s.name} · {datetime.now():%Y-%m-%d %H:%M}\n$ {' '.join(cmd)}\n"); log.flush()
        t0 = time.time()
        p = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                             text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in p.stdout:
            log.write(line); log.flush()  # щоб монітор (watch_queue.py) бачив хід кроку наживо
            tail = (tail + [line.rstrip()])[-8:]
            if "it/s]" not in line and "s/it]" not in line:
                print("   " + line.rstrip()[:160], flush=True)
        p.wait(); log.flush()
        dt = (time.time() - t0) / 60
        if p.returncode != 0:
            rows.append((i, s.name, f"❌ помилка (код {p.returncode})", " / ".join(tail[-3:]), dt))
            if s.optional:
                continue
            stopped = f"крок {i} завершився з помилкою"; break
        status, note = "✅", ""
        if s.gate:
            try:
                ok, note = s.gate()
            except Exception as e:  # перевірка не змогла прочитати результат — вважаємо, що не пройдена
                ok, note = False, f"перевірка не виконалась: {e}"
            if not ok:
                status = "⚠ перевірка не пройдена"
                if s.on_gate_fail == "stop":
                    rows.append((i, s.name, status, note, dt)); stopped = f"рішення після кроку {i}: зупинка"; break
                nxt = None if s.on_gate_fail == "continue" else next((x.group for x in steps[i:] if x.group), None)
                if nxt:
                    skip_groups.add(nxt)
        rows.append((i, s.name, status, note, dt))

    total = (time.time() - t_all) / 60
    md = [f"# {title}", "", f"Запуск {datetime.now():%Y-%m-%d %H:%M} · тривалість {total:.0f} хв · черга `{qpath.relative_to(ROOT).as_posix()}`", "",
          "| № | Крок | Стан | Рішення / вивід | хв |", "|---|---|---|---|---|"]
    md += [f"| {i} | {n} | {st} | {nt.replace('|', '/')} | {dt:.0f} |" for i, n, st, nt, dt in rows]
    md += ["", f"**Підсумок:** {stopped or 'усі кроки виконано'}.", "", f"Повний журнал: `{(out / 'log.txt').relative_to(ROOT).as_posix()}`"]
    (out / "summary.md").write_text("\n".join(md), encoding="utf-8")
    (ROOT / "reports" / "automation" / "LATEST.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()

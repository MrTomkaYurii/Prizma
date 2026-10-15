"""Монітор навчання XLM-R у консолі: прогрес фолдів і епох, втрати, macro-F1, стан відеокарти.

Запускається в ОКРЕМОМУ вікні PowerShell, поки в іншому йде навчання:
    python research/_automation/monitor_training.py                 # найсвіжіший запуск
    python research/_automation/monitor_training.py --run xlmr_large_v1

Лише читає PRIZMA_HOME/models/m1_text/<run>/progress.json (його пише навчання) і опитує nvidia-smi,
тому закриття монітора (Ctrl+C) навчанню не шкодить.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

import psutil
from rich.console import Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію
from prizma.config import MODELS_DIR  # noqa: E402

BASELINE_F1 = 0.402  # для фрагментів (char-F1) орієнтир інший — див. заголовок таблиці  # TF-IDF + LR, Private (модуль 1)
STATUS = {"start": "запуск", "load": "завантаження моделі", "train": "навчання",
          "eval": "оцінювання на валідації", "test": "прогноз для тесту", "done": "завершено ✔"}
BLOCKS = "▁▂▃▄▅▆▇█"


def find_progress(run: str | None) -> Path | None:
    """Шукає progress.json у всіх задачах (m1_text — техніки, m1_spans — фрагменти)."""
    files = sorted(MODELS_DIR.glob("*/*/progress.json"), key=lambda p: p.stat().st_mtime)
    if run:
        files = [f for f in files if f.parent.name == run]
    return files[-1] if files else None


def read_json(p: Path | None) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p else None
    except (OSError, ValueError):  # файл саме перезаписується — візьмемо наступного разу
        return None


def gpu_stats() -> dict | None:
    q = "name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,power.limit,fan.speed"
    try:
        out = subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout.strip().splitlines()[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return None
    vals = [v.strip() for v in out.split(",")]

    def num(v):
        try:
            return float(v)
        except ValueError:
            return None
    return {"name": vals[0], **dict(zip(["util", "mem", "mem_total", "temp", "power", "power_limit", "fan"],
                                        map(num, vals[1:])))}


def bar(frac: float, width: int = 40, color: str = "cyan") -> Text:
    frac = min(max(frac, 0.0), 1.0)
    n = round(frac * width)
    return Text("█" * n, style=color) + Text("░" * (width - n), style="grey35")


def spark(values, width: int = 60, lo=None, hi=None, color="cyan") -> Text:
    v = list(values)[-width:]
    if not v:
        return Text("—", style="grey50")
    lo = min(v) if lo is None else lo
    hi = max(v) if hi is None else hi
    span = (hi - lo) or 1.0
    return Text("".join(BLOCKS[min(int((x - lo) / span * (len(BLOCKS) - 1) + 0.5), len(BLOCKS) - 1)] for x in v),
                style=color)


def smooth(v, k=10):
    out, acc = [], deque(maxlen=k)
    for x in v:
        acc.append(x); out.append(sum(acc) / len(acc))
    return out


def hms(sec: float) -> str:
    sec = int(max(sec, 0))
    return f"{sec // 3600}:{sec // 60 % 60:02d}:{sec % 60:02d}"


def temp_color(t):
    return "green" if t is None or t < 70 else ("yellow" if t < 80 else "bold red")


def render(p: Path | None, s: dict | None, g: dict | None, hist: dict) -> Group:
    parts = []
    now = time.time()

    # --- Навчання ---
    if s is None:
        parts.append(Panel(Text("Очікую запуск навчання… (файл progress.json ще не з'явився)\n"
                                f"Шукаю в {MODELS_DIR / 'm1_text'}", style="yellow"), title="Навчання"))
    else:
        folds = s.get("folds_to_run", [])
        n_f, E = len(folds), s.get("epochs", 1)
        spe, fold_steps = s.get("steps_per_epoch") or 0, s.get("fold_steps") or 0
        total = max(n_f * fold_steps, 1)
        done = s.get("steps_done", 0)
        status = s.get("status", "?")
        elapsed = s.get("updated", now) - s.get("started", now)
        if status == "done":
            eta_txt = "—"
        elif done > 0:
            eta_txt = "≈ " + hms(elapsed / done * (total - done))
        else:
            eta_txt = "оцінюю…"
        stale = now - s.get("updated", now)

        head = Table.grid(padding=(0, 2))
        head.add_column(style="bold"); head.add_column()
        head.add_row("Запуск", f"{s.get('run')}  ({s.get('model')}, {s.get('device')})")
        st = Text(STATUS.get(status, status), style="bold green" if status != "done" else "bold cyan")
        if status != "done" and stale > 600:
            st += Text(f"   ⚠ {stale / 60:.0f} хв без оновлень — процес, імовірно, зупинився", style="bold red")
        elif status == "train" and stale > 90:
            st += Text(f"   ({stale:.0f} с без оновлень)", style="yellow")
        head.add_row("Стан", st)
        head.add_row("Минуло / лишилось", f"{hms(elapsed)}  /  {eta_txt}")
        head.add_row("Загалом", bar(done / total, color="cyan") + Text(f"  {done / total:5.1%}  ({done}/{total} кроків)"))
        fold_no, f_idx = s.get("fold", 0), s.get("fold_idx", 0)
        fold_done = (max(s.get("epoch", 1), 1) - 1) * spe + s.get("step_in_epoch", 0)
        head.add_row(f"Фолд {fold_no} ({f_idx + 1} з {n_f})",
                     bar(fold_done / max(fold_steps, 1), color="magenta") + Text(f"  {fold_done}/{fold_steps}"))
        head.add_row(f"Епоха {s.get('epoch', 0)} з {E}",
                     bar(s.get("step_in_epoch", 0) / max(spe, 1), color="blue") + Text(f"  {s.get('step_in_epoch', 0)}/{spe}"))

        loss = s.get("loss", [])
        sm = smooth(loss)
        loss_line = spark(sm, color="yellow")
        if sm:
            loss_line += Text(f"  зараз {sm[-1]:.3f} (на початку фолду {sm[0]:.3f})")
        head.add_row("Втрати (loss) ↓", loss_line)
        parts.append(Panel(head, title=f"Навчання · {p.parent.name if p else ''}", border_style="cyan"))

        # --- Таблиця macro-F1 ---
        t = Table(expand=False)
        t.add_column("Фолд", justify="center")
        for e in range(1, E + 1):
            t.add_column(f"Епоха {e}", justify="center")
        t.add_column("Найкраща", justify="center", style="bold")
        val = s.get("val", {})
        for k in folds:
            scores = val.get(str(k), [])
            cells = []
            for e in range(E):
                if e < len(scores):
                    x = scores[e]
                    cells.append(Text(f"{x:.4f}", style="green" if x >= BASELINE_F1 else "white"))
                elif k == fold_no and e + 1 == s.get("epoch") and status in ("train", "eval"):
                    cells.append(Text("…", style="yellow"))
                else:
                    cells.append(Text("·", style="grey50"))
            best = Text(f"{max(scores):.4f}", style="green" if max(scores) >= BASELINE_F1 else "white") if scores else Text("")
            t.add_row(str(k), *cells, best)
        all_best = [max(v) for v in val.values() if v]
        if all_best:
            t.caption = f"Середнє найкращих по фолдах: {sum(all_best) / len(all_best):.4f}"
        parts.append(Panel(t, title=(f"macro-F1 на валідації (з порогами) · орієнтир TF-IDF+LR = {BASELINE_F1:.3f}" if s.get("metric", "macro-F1") == "macro-F1" else f"{s['metric']} на валідації (поріг 0,5) · орієнтир XLM-R-large у UNLP ≈ 0,605"),
                           border_style="magenta"))

    # --- Відеокарта і система ---
    if g:
        hist["util"].append(g["util"] or 0); hist["temp"].append(g["temp"] or 0)
        gt = Table.grid(padding=(0, 2))
        gt.add_column(style="bold"); gt.add_column()
        gt.add_row("Завантаження", bar((g["util"] or 0) / 100, 30, "green") + Text(f" {g['util'] or 0:3.0f} %  ")
                   + spark(hist["util"], 40, 0, 100, "green"))
        if g["mem"] and g["mem_total"]:
            mf = g["mem"] / g["mem_total"]
            gt.add_row("Відеопам'ять", bar(mf, 30, "red" if mf > 0.95 else "cyan")
                       + Text(f" {g['mem'] / 1024:.1f} / {g['mem_total'] / 1024:.1f} ГБ"))
        tc = temp_color(g["temp"])
        gt.add_row("Температура", Text(f"{g['temp'] or 0:.0f} °C", style=tc) + Text("  ")
                   + spark(hist["temp"], 40, 30, 90, tc))
        if g["power"] is not None:
            pw = f"{g['power']:.0f}" + (f" / {g['power_limit']:.0f}" if g["power_limit"] else "") + " Вт"
            fan = f"   вентилятор {g['fan']:.0f} %" if g["fan"] is not None else ""
            gt.add_row("Живлення", pw + fan)
        vm = psutil.virtual_memory()
        gt.add_row("Процесор / ОЗП", f"{psutil.cpu_percent():.0f} %   /   {vm.used / 2**30:.1f} з {vm.total / 2**30:.0f} ГБ")
        parts.append(Panel(gt, title=f"Відеокарта · {g['name']}", border_style="green"))
    else:
        parts.append(Panel(Text("nvidia-smi недоступна", style="red"), title="Відеокарта"))

    parts.append(Text(f"Оновлено {time.strftime('%H:%M:%S')} · Ctrl+C — закрити монітор (навчання не зупиниться)",
                      style="grey50"))
    return Group(*parts)


def main():
    ap = argparse.ArgumentParser(description="Консольний монітор навчання XLM-R")
    ap.add_argument("--run", default=None, help="назва запуску; за замовчуванням — найсвіжіший")
    ap.add_argument("--every", type=float, default=2.0, help="період оновлення, с")
    a = ap.parse_args()
    hist = {"util": deque(maxlen=120), "temp": deque(maxlen=120)}
    try:
        with Live(render(None, None, None, hist), refresh_per_second=4, screen=True) as live:
            while True:
                p = find_progress(a.run)
                live.update(render(p, read_json(p), gpu_stats(), hist))
                time.sleep(a.every)
    except KeyboardInterrupt:
        print("Монітор закрито. Навчання (якщо запущене) триває у своєму вікні.")


if __name__ == "__main__":
    main()

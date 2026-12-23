"""ПРИЗМА — запуск усього однією кнопкою (start.cmd) + монітор ресурсів у тому самому вікні.

    start.cmd                         # подвійний клік або з терміналу
    C:\\prizma\\.venv\\Scripts\\python.exe deploy/local/start_prizma.py [--no-web] [--no-browser] [--attach]

Що робить:
  1. Перевіряє середовище (Python, .NET, nvidia-smi, порти 8077 і 5093).
  2. Запускає сервіс моделей (FastAPI :8077: Gemma → підсвітка → політичний шар; переклад на CPU, у потоці — заголовки)
     і застосунок (.NET, http://localhost:5093) — з анімацією етапів завантаження.
  3. Показує монітор: відеокарта за процесами (виділена пам'ять і ПЕРЕЛИВ В ОЗП), CPU / ОЗП, конвеєр Telegram, сайти,
     переклад, журнал сервісу.
  4. Захист від переливу: якщо відеопам'ять сервісу понад 60 с переливається в ОЗП (> 600 МБ) — пульт сервісу зменшує
     розмір пачки (32 → 8 → 2) і пише про це в журнал монітора; повернути — на пульті (/admin/control).
  q або Ctrl+C — зупинити все (сервіс і застосунок), o — відкрити сайт, p — відкрити пульт.

Якщо сервіс чи застосунок уже працюють (порт зайнятий) — підключається до них і не запускає вдруге (--attach — завжди так).
Журнали — C:\\prizma\\cache\\logs\\service.log і web.log.
"""
from __future__ import annotations

import argparse
import json
import msvcrt
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from collections import deque
from datetime import datetime
from pathlib import Path

from rich.align import Align
from rich.console import Console, Group
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.progress_bar import ProgressBar
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text

ROOT = Path(__file__).resolve().parents[2]   # корінь репозиторію (deploy/local/)
HOME = Path(os.environ.get("PRIZMA_HOME", r"C:\prizma"))
PY = HOME / ".venv" / "Scripts" / "python.exe"
DOTNET = Path(r"C:\Program Files\dotnet\dotnet.exe")
LOGS = HOME / "cache" / "logs"
SVC, WEB = 8077, 5093
SVC_URL, WEB_URL = f"http://127.0.0.1:{SVC}", f"http://localhost:{WEB}"
YEL, DIM = "#FFD400", "grey50"
SPECTRUM = ["#FF3B30", "#FF6A2B", "#FF9F1C", "#FFD400", "#C6E33A", "#3DDC84", "#2EC4B6", "#3A9BFF", "#6B73FF", "#A76BFF"]
SPILL_LIMIT_MB, SPILL_SECONDS = 600, 60
console = Console()
events: deque[str] = deque(maxlen=8)


def note(msg: str) -> None:
    events.appendleft(f"[{DIM}]{datetime.now():%H:%M:%S}[/] {msg}")


# ---------------------------------------------------------------- допоміжне

def port_busy(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def get_json(url: str, timeout: float = 3):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None


def post_json(url: str, body: dict) -> bool:
    try:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5):
            return True
    except Exception:
        return False


def tail(path: Path, n: int = 400) -> list[str]:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 60_000))
            return f.read().decode("utf-8", "replace").splitlines()[-n:]
    except OSError:
        return []


def kill_tree(p: subprocess.Popen | None) -> None:
    if p and p.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)


def spectrum_title(text: str) -> Text:
    t = Text()
    for i, ch in enumerate(text):
        t.append(ch, style=f"bold {SPECTRUM[i % len(SPECTRUM)]}")
    return t


def bar(frac: float, width: int = 26, color: str = YEL) -> ProgressBar:
    return ProgressBar(total=100, completed=max(0.0, min(1.0, frac)) * 100, width=width, complete_style=color,
                       finished_style=color, style="grey23")


# ---------------------------------------------------------------- монітор GPU (окремий потік: лічильники Windows повільні)

class GpuWatch(threading.Thread):
    """nvidia-smi (загалом) + лічильники Windows «GPU Process Memory» (виділена й перелита в ОЗП пам'ять кожного процесу)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.total: dict | None = None
        self.procs: list[tuple[int, str, int, int]] = []   # pid, назва, виділено МБ, перелито МБ
        self.stop = False

    def run(self):
        ps = ("$c = Get-Counter '\\GPU Process Memory(*)\\Dedicated Usage','\\GPU Process Memory(*)\\Shared Usage' -ErrorAction SilentlyContinue;"
              "$c.CounterSamples | Where-Object { $_.CookedValue -gt 50MB } | ForEach-Object {"
              " $id = [int](($_.InstanceName -split '_')[1]); $n = (Get-Process -Id $id -ErrorAction SilentlyContinue).ProcessName;"
              " '{0}|{1}|{2}|{3}' -f $id, $n, ($_.Path.Split('\\')[-1]), [int]($_.CookedValue/1MB) }")
        while not self.stop:
            try:
                out = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                                      "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.strip()
                n, u, mu, mt, t, pw = [x.strip() for x in out.split(",")]
                self.total = {"name": n, "util": int(u), "used": int(mu), "total": int(mt), "temp": int(t), "power": pw}
            except Exception:
                self.total = None
            try:
                out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=15).stdout
                agg: dict[int, list] = {}
                for line in out.splitlines():
                    parts = line.strip().split("|")
                    if len(parts) != 4:
                        continue
                    pid, name, kind, mb = int(parts[0]), parts[1] or "?", parts[2], int(parts[3])
                    rec = agg.setdefault(pid, [name, 0, 0])
                    rec[1 if "dedicated" in kind else 2] += mb
                self.procs = sorted(((pid, r[0], r[1], r[2]) for pid, r in agg.items()), key=lambda x: -x[2])
            except Exception:
                pass
            time.sleep(4)


# ---------------------------------------------------------------- запуск

STAGES = [("Середовище", None), ("Сервіс: Gemma (техніки)", "Завантаження Gemma"),
          ("Сервіс: LoRA для статей", "Другий LoRA-адаптер"), ("Сервіс: підсвітка (XLM-R)", "Завантаження моделі підсвітки"),
          ("Сервіс: політичний шар (XLM-R ×5)", "Завантаження політичного шару"), ("Сервіс: моделі готові", "Моделі готові"),
          ("Сервіс: живий конвеєр", "[сервіс] готовий"), ("Застосунок .NET (збірка й запуск)", None)]


def startup(a) -> tuple[subprocess.Popen | None, subprocess.Popen | None]:
    LOGS.mkdir(parents=True, exist_ok=True)
    svc_log, web_log = LOGS / "service.log", LOGS / "web.log"
    done: dict[str, str] = {}
    problems: list[str] = []

    # 1. середовище
    if not PY.exists():
        problems.append(f"немає Python середовища {PY}")
    if not a.no_web and not DOTNET.exists():
        problems.append("немає .NET SDK (dotnet.exe)")
    if subprocess.run(["where", "nvidia-smi"], capture_output=True).returncode != 0:
        problems.append("немає nvidia-smi — моделі працюватимуть на CPU (повільно)")
    if problems and not PY.exists():
        console.print(Panel("\n".join(problems), title="Не можу запустити", border_style="red"))
        sys.exit(1)
    done["Середовище"] = "ok" if not problems else "увага: " + "; ".join(problems)

    svc = web = None
    if port_busy(SVC) or a.attach:
        done["Сервіс: Gemma (техніки)"] = "уже працює — підключаюсь"
        for name, _ in STAGES[2:7]:
            done[name] = "—"
    else:
        env = dict(os.environ, PRIZMA_MT_DEVICE="cpu", PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        f = open(svc_log, "w", encoding="utf-8")
        svc = subprocess.Popen([str(PY), "research/08_app/run_service.py", "--port", str(SVC), "--interval", "300", "--mt-stream", "titles"],
                               cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env=env, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        note(f"сервіс моделей запущено (pid {svc.pid})")
    if a.no_web:
        done["Застосунок .NET (збірка й запуск)"] = "пропущено (--no-web)"
    elif port_busy(WEB) or a.attach:
        done["Застосунок .NET (збірка й запуск)"] = "уже працює — підключаюсь"
    else:
        f2 = open(web_log, "w", encoding="utf-8")
        web = subprocess.Popen([str(DOTNET), "run", "--project", "app/src/Prizma.Web", "--urls", WEB_URL, "--launch-profile", "http"],
                               cwd=ROOT, stdout=f2, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        note(f"застосунок запущено (pid {web.pid})")

    t0 = time.time()
    with Live(console=console, refresh_per_second=10, transient=True) as live:
        while True:
            lines = tail(svc_log) if svc else []
            for name, marker in STAGES[1:7]:
                if name not in done and marker and any(marker in l for l in lines):
                    done[name] = "ok"
            if "Сервіс: LoRA для статей" not in done and "Сервіс: підсвітка (XLM-R)" in done:
                done["Сервіс: LoRA для статей"] = "ok"
            if svc and svc.poll() is not None:
                live.stop()
                console.print(Panel("\n".join(lines[-25:]), title="Сервіс моделей зупинився з помилкою", border_style="red"))
                kill_tree(web)
                sys.exit(1)
            svc_ok = (get_json(f"{SVC_URL}/health", 1) or {}).get("ok") is True
            if svc_ok:
                for name, _ in STAGES[1:7]:
                    done.setdefault(name, "ok")
            web_ok = a.no_web or port_busy(WEB)
            if web_ok:
                done.setdefault("Застосунок .NET (збірка й запуск)", "ok")
            if web and web.poll() is not None:
                live.stop()
                console.print(Panel("\n".join(tail(web_log)[-25:]), title="Застосунок зупинився з помилкою", border_style="red"))
                kill_tree(svc)
                sys.exit(1)

            tbl = Table.grid(padding=(0, 2))
            for name, _ in STAGES:
                st = done.get(name)
                if st is None:
                    icon = Spinner("dots", style=YEL)
                    label = Text(name, style="bold")
                elif st == "ok":
                    icon, label = Text("✔", style="bold green"), Text(name)
                else:
                    icon, label = Text("•", style=DIM), Text(f"{name}  {st}", style=DIM)
                tbl.add_row(icon, label)
            frac = sum(1 for n, _ in STAGES if n in done) / len(STAGES)
            body = Group(Align.center(spectrum_title("П Р И З М А")), Text(""), tbl, Text(""),
                         Group(bar(frac, 50), Text(f"{int(time.time() - t0)} с · журнали: {LOGS}", style=DIM)))
            live.update(Panel(body, title="запуск", border_style=YEL, width=78))
            if svc_ok and web_ok:
                break
            time.sleep(0.1)
    console.print(f"[bold green]✔[/] Усе запущено за {int(time.time() - t0)} с.  Сайт: [link={WEB_URL}]{WEB_URL}[/link]")
    if not a.no_browser and not a.no_web:
        webbrowser.open(WEB_URL)
    return svc, web


# ---------------------------------------------------------------- монітор

def fmt_mb(mb: float) -> str:
    return f"{mb / 1024:.1f} ГБ" if mb >= 1024 else f"{mb:.0f} МБ"


def render(gw: GpuWatch, st: dict | None, svc_pid: int | None, spill_state: dict) -> Layout:
    # --- відеокарта
    g = gw.total
    gt = Table.grid(padding=(0, 1))
    if g:
        gt.add_row(Text(g["name"], style="bold"), Text(f"{g['temp']} °C · {g['power']} Вт", style=DIM))
        gt.add_row("Завантаження", Group(bar(g["util"] / 100, 30, "green"), Text(f"{g['util']} %")))
        mcol = "red" if g["used"] / g["total"] > 0.95 else YEL
        gt.add_row("Пам'ять", Group(bar(g["used"] / g["total"], 30, mcol), Text(f"{fmt_mb(g['used'])} з {fmt_mb(g['total'])}")))
    else:
        gt.add_row(Text("nvidia-smi недоступна", style="red"))
    pt = Table(box=None, show_header=True, header_style=DIM, padding=(0, 1))
    pt.add_column("процес"); pt.add_column("у відеопам'яті", justify="right"); pt.add_column("перелито в ОЗП", justify="right")
    svc_spill = None
    for pid, name, ded, sh in gw.procs[:6]:
        mine = svc_pid and pid in {svc_pid} | set(spill_state.get("children", []))
        label = {"python": "сервіс моделей" if mine else "python", "dwm": "Windows (робочий стіл)"}.get(name, name)
        sh_style = "bold red blink" if sh > SPILL_LIMIT_MB else ("yellow" if sh > 150 else "green")
        pt.add_row(Text(f"{label} ({pid})", style="bold" if mine else ""), fmt_mb(ded), Text(fmt_mb(sh), style=sh_style))
        if name == "python" and (mine or svc_spill is None):
            svc_spill = max(svc_spill or 0, sh)
    spill_line = Text("")
    if svc_spill is not None:
        if svc_spill > SPILL_LIMIT_MB:
            spill_line = Text(f"⚠ ПЕРЕЛИВ В ОЗП {fmt_mb(svc_spill)} — обробка сповільнюється в десятки разів", style="bold red blink")
        else:
            spill_line = Text(f"✔ перелив в ОЗП {fmt_mb(svc_spill)} — норма (межа {SPILL_LIMIT_MB} МБ)", style="green")
    gpu_panel = Panel(Group(gt, Text(""), pt, spill_line), title="відеокарта", border_style=YEL)

    # --- сервіс
    stt = Table.grid(padding=(0, 2))
    if st:
        lv, wb, c = st.get("live") or {}, st.get("web") or {}, st.get("control") or {}
        sysd, pr = st.get("system") or {}, st.get("process") or {}
        stt.add_row("CPU / ОЗП", f"{sysd.get('cpu_pct', '—')} % · {sysd.get('ram_used_gb', '—')} з {sysd.get('ram_total_gb', '—')} ГБ")
        stt.add_row("Процес сервісу", f"{pr.get('rss_mb', '—')} МБ ОЗП · потоків {pr.get('threads', '—')}")
        q = lv.get("queue_total", 0)
        an = lv.get("analyzing")
        stt.add_row("Telegram", Text(("пауза · " if c.get("live_paused") else "") +
                                     (f"розбирається {an} · " if an else "") + f"черга {q} · нових {lv.get('total_new', 0)}",
                                     style="yellow" if c.get("live_paused") else ""))
        if an:
            a_, b_ = map(int, an.split("/"))
            stt.add_row("", Group(bar(a_ / max(b_, 1), 30), Text(f"пачка {c.get('chunk') or 'авто'}", style=DIM)))
        stt.add_row("Сайти", "пауза" if c.get("web_paused") else
                    (f"оцінювання {wb.get('scoring')}" if wb.get("scoring") else ("збір (RSS)" if wb.get("running") else "очікує")))
        ts = (st.get("translate") or {}).get("stream") or {}
        stt.add_row("Переклад", f"потік: {ts.get('mode', '—')} · заголовків {ts.get('titles', 0)}")
        db = st.get("db") or {}
        stt.add_row("База", f"{db.get('file', '—')} · постів {db.get('posts', '—')} · статей {db.get('articles', '—')}")
        if lv.get("error"):
            stt.add_row(Text("Помилка", style="red"), Text(str(lv["error"])[:90], style="red"))
        up = st.get("uptime_s", 0)
        stt.add_row("Працює", f"{up // 3600} год {up % 3600 // 60} хв")
    else:
        stt.add_row(Spinner("dots", style=YEL), Text("сервіс моделей не відповідає…", style="yellow"))
    svc_panel = Panel(stt, title="сервіс моделей", border_style="cyan")

    # --- журнал
    log = (st or {}).get("log", [])[-9:]
    log_panel = Panel(Group(*[Text(l[:150], style=DIM) for l in log] or [Text("—", style=DIM)]), title="журнал сервісу", border_style=DIM)
    ev_panel = Panel(Group(*[Text.from_markup(e) for e in events] or [Text("—", style=DIM)]), title="події монітора", border_style=DIM)

    head = Text.assemble(spectrum_title("ПРИЗМА"), ("  ·  ", DIM), ("сайт ", DIM), (WEB_URL, "bold"),
                         ("  ·  q — зупинити все · o — сайт · p — пульт", DIM), (f"   {datetime.now():%H:%M:%S}", DIM))
    root = Layout()
    # висота верхніх панелей — за вмістом (без порожнечі на невисоких екранах), журнал займає решту
    mid_h = max(14, min(26, 6 + len(gw.procs[:6]) * 2 + 4, console.size.height - 12))
    root.split_column(Layout(Align.center(head), size=1), Layout(name="mid", size=mid_h), Layout(name="bot"))
    root["mid"].split_row(Layout(gpu_panel), Layout(svc_panel))
    root["bot"].split_row(Layout(log_panel, ratio=3), Layout(ev_panel, ratio=2))
    return root


def guard(st: dict | None, gw: GpuWatch, svc_pid: int | None, state: dict) -> None:
    """Захист від переливу: > SPILL_LIMIT_MB довше SPILL_SECONDS — зменшити пачку (32 → 8 → 2)."""
    if not st:
        return
    spill = max((sh for pid, name, ded, sh in gw.procs if name == "python"), default=0)
    now = time.time()
    if spill > SPILL_LIMIT_MB:
        state.setdefault("since", now)
        if now - state["since"] > SPILL_SECONDS and now - state.get("acted", 0) > 120:
            cur = (st.get("control") or {}).get("chunk") or 32
            new = 8 if cur > 8 else 2 if cur > 2 else None
            if new and post_json(f"{SVC_URL}/admin/control", {"key": "chunk", "value": new}):
                note(f"[red]перелив {fmt_mb(spill)}[/] довше {SPILL_SECONDS} с → пачка {cur} → {new}")
            elif not new:
                note(f"[red]перелив {fmt_mb(spill)}[/] при пачці 2 — вимкніть шари на пульті або закрийте важкі програми")
            state["acted"] = now
    else:
        state.pop("since", None)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-web", action="store_true", help="лише сервіс моделей")
    ap.add_argument("--no-browser", action="store_true", help="не відкривати сайт у браузері")
    ap.add_argument("--attach", action="store_true", help="лише монітор: підключитися до вже запущених")
    a = ap.parse_args()
    os.chdir(ROOT)
    console.clear()
    try:
        svc, web = startup(a)
    except KeyboardInterrupt:  # Ctrl+C під час завантаження — зупинити те, що вже стартувало
        console.print(f"[{YEL}]Скасовано — зупиняю запущене…[/]")
        for name in ("Prizma.Web.exe",):
            subprocess.run(["taskkill", "/F", "/IM", name], capture_output=True)
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'run_service' } "
                        "| ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"], capture_output=True)
        return
    gw = GpuWatch()
    gw.start()
    guard_state: dict = {}
    svc_pid = svc.pid if svc else None
    if svc:  # venv-python запускає дочірній процес — його pid і бачить лічильник GPU
        try:
            import psutil
            guard_state["children"] = [c.pid for c in psutil.Process(svc.pid).children(recursive=True)]
        except Exception:
            pass
    last_state, last_fetch = None, 0.0
    try:
        with Live(console=console, refresh_per_second=4, screen=True) as live:
            while True:
                if time.time() - last_fetch > 2:
                    last_state, last_fetch = get_json(f"{SVC_URL}/admin/state", 5), time.time()
                    guard(last_state, gw, svc_pid, guard_state)
                live.update(render(gw, last_state, svc_pid, guard_state))
                if svc and svc.poll() is not None:
                    note("[red]сервіс моделей зупинився[/] — журнал: " + str(LOGS / "service.log"))
                    svc = None
                if msvcrt.kbhit():
                    k = msvcrt.getwch().lower()
                    if k in ("q", "й"):
                        break
                    if k in ("o", "щ"):
                        webbrowser.open(WEB_URL)
                    if k in ("p", "з"):
                        webbrowser.open(f"{WEB_URL}/admin/control")
                time.sleep(0.25)
    except KeyboardInterrupt:
        pass
    finally:
        gw.stop = True
        if svc or web:
            console.print(f"[{YEL}]Зупиняю сервіс моделей і застосунок…[/]")
            kill_tree(web)
            kill_tree(svc)
            console.print("[green]✔[/] Зупинено. Бувай!")
        else:
            console.print("Монітор закрито (сервіс і застосунок запускались не звідси — працюють далі).")


if __name__ == "__main__":
    main()

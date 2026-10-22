"""Монітор черги run_queue.py у консолі: кроки, смуга прогресу поточного кроку, час, відеокарта.

    python research/_automation/watch_queue.py              # остання черга з reports/automation/
    python research/_automation/watch_queue.py <тека_черги>  # конкретний запуск

Лише читає log.txt і summary.md запуску — на саму чергу не впливає. Ctrl+C — закрити.
"""
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run_queue import ROOT, load_queue  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
AUTO = ROOT / "reports" / "automation"
HEAD = re.compile(r"^===== \[(\d+)\] (.+) · (\d{4}-\d\d-\d\d \d\d:\d\d)")
PROG = re.compile(r"(\d+)/(\d+)\s*·\s*(\d+)\s*с(?:\s*·\s*залишилось ≈ (\d+) хв)?")
HEAD_OUT = re.compile(r"^== \[(\d+)/\d+\] (.+) · (\d\d:\d\d)")
OUT = None  # --out: файл живого виводу run_queue.py
FOLD = re.compile(r"Фолд (\d+)/(\d+)")
EPOCH = re.compile(r"епоха (\d+)/(\d+)")
TQDM = re.compile(r"(\d+)%\|.*?\|\s*(\d+)/(\d+)\s*\[([\d:]+)<([\d:?]+)")
Y, G, R, C, D, B, X = "\x1b[93m", "\x1b[92m", "\x1b[91m", "\x1b[96m", "\x1b[90m", "\x1b[1m", "\x1b[0m"


def bar(frac, width=40):
    n = int(round(max(0.0, min(1.0, frac)) * width))
    return f"{Y}{'█' * n}{D}{'░' * (width - n)}{X}"


def latest_run():
    runs = [p for p in AUTO.iterdir() if p.is_dir() and (p / "log.txt").exists()]
    return max(runs, key=lambda p: (p / "log.txt").stat().st_mtime)


def step_names(run):
    stem = re.sub(r"_\d{8}_\d{4}$", "", run.name)
    q = ROOT / "research" / "_automation" / "queues" / f"{stem}.py"
    try:
        return [s.name for s in load_queue(q).STEPS]
    except Exception:
        return []


def parse(run):
    steps, cur = {}, None
    # живий вивід черги (--out файл) повніший за log.txt: старі версії run_queue писали лог кроку лише в кінці
    src = OUT if OUT and OUT.exists() else run / "log.txt"
    day = datetime.fromtimestamp((run / "log.txt").stat().st_mtime).strftime("%Y-%m-%d")
    for line in src.read_text(encoding="utf-8", errors="replace").splitlines():
        m = HEAD.match(line)
        m2 = HEAD_OUT.match(line)
        if m or m2:
            cur = int((m or m2).group(1))
            when = m.group(3) if m else f"{day} {m2.group(3)}"
            steps[cur] = {"start": datetime.strptime(when, "%Y-%m-%d %H:%M"), "prog": None, "tail": [], "fold": None, "epoch": None}
            continue
        if cur is None or not line.strip() or line.startswith("$ "):
            continue
        s = steps[cur]
        p = PROG.search(line)
        t = TQDM.search(line)
        fo, ep = FOLD.search(line), EPOCH.search(line)
        if fo or ep or "Фінальна модель" in line:
            # навчання з фолдами: фолди 1..F + фінальна модель, у кожному E епох
            if fo:
                s["fold"] = (int(fo.group(1)), int(fo.group(2))); s["epoch"] = None
            elif "Фінальна модель" in line and s["fold"]:
                s["fold"] = (s["fold"][1] + 1, s["fold"][1]); s["epoch"] = None
            else:
                s["epoch"] = (int(ep.group(1)), int(ep.group(2)))
            if s["fold"]:
                f, F = s["fold"]; e, E = s["epoch"] or (0, 4)
                el = (datetime.now() - s["start"]).total_seconds() / 60
                done = ((f - 1) * E + e) / ((F + 1) * E)
                eta = f"≈ {el / done * (1 - done):.0f} хв" if done > 0 else None
                s["prog"] = (round(done * 1000), 1000, eta, f"фолд {min(f, F)}/{F}" if f <= F else "фінальна модель", f"епоха {e}/{E}")
            s["tail"] = (s["tail"] + [line.strip()[:110]])[-4:]
        elif p:
            s["prog"] = (int(p.group(1)), int(p.group(2)), p.group(4) and f"≈ {p.group(4)} хв")
        elif t:
            s["prog"] = (int(t.group(2)), int(t.group(3)), f"≈ {t.group(5)}")
        else:
            s["tail"] = (s["tail"] + [line.strip()[:110]])[-4:]
    return steps


def summary_status(run):
    f = run / "summary.md"
    if not f.exists():
        return None, {}
    txt = f.read_text(encoding="utf-8")
    st = {int(m.group(1)): (m.group(2).strip(), m.group(3).strip())
          for m in re.finditer(r"^\| (\d+) \| .*? \| (.*?) \| (.*?) \| \d+ \|$", txt, re.M)}
    last = re.search(r"\*\*Підсумок:\*\* (.*)", txt)
    return (last.group(1) if last else "готово"), st


def gpu():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout
        u, mu, mt, tc = [x.strip() for x in out.strip().split(",")]
        return f"GPU {u:>3} %  {bar(int(u) / 100, 20)}  пам'ять {int(mu) / 1024:.1f}/{int(mt) / 1024:.0f} ГБ  {tc} °C"
    except Exception:
        return "GPU: nvidia-smi недоступна"


def fmt_min(td):
    m = int(td.total_seconds() // 60)
    return f"{m // 60} год {m % 60:02d} хв" if m >= 60 else f"{m} хв"


def render(run, names):
    steps = parse(run)
    done_msg, st = summary_status(run)
    n = max(len(names), max(steps, default=0))
    cur = max(steps, default=0)
    now = datetime.now()
    t0 = steps[min(steps)]["start"] if steps else now
    out = [f"{B}{Y}ПРИЗМА · черга{X} {run.name}   {D}{now:%H:%M:%S}{X}", ""]
    for i in range(1, n + 1):
        name = names[i - 1] if i <= len(names) else (f"крок {i}")
        if i in st:
            mark, note = st[i]
            icon = G + "✔" if mark.startswith("✅") else (R + "✖" if mark.startswith("❌") else Y + "⚠")
            if mark.startswith("⏭"):
                icon = D + "⏭"
        elif i not in steps and steps and i < min(steps):
            icon, note = D + "↷", "виконано в попередньому запуску черги"
        elif i in steps and (i < cur or done_msg):
            icon, note = G + "✔", ""
        elif i == cur and not done_msg:
            icon, note = C + "▶", ""
        else:
            icon, note = D + "·", ""
        dur = ""
        if i in steps:
            if i + 1 in steps:
                end = steps[i + 1]["start"]
            elif done_msg:
                end = datetime.fromtimestamp((run / "summary.md").stat().st_mtime)
            else:
                end = now
            dur = fmt_min(end - steps[i]["start"])
        style = B if i == cur and not done_msg else ("" if i in steps else D)
        out.append(f" {icon}{X} {style}{i}. {name}{X}  {D}{dur}{X}")
        if note:
            out.append(f"      {D}{note[:150]}{X}")
    out.append("")
    skipped = (min(steps) - 1) if steps else 0  # кроки, виконані в попередньому запуску (--from N)
    ndone = skipped + sum(1 for i in steps if i < cur) + (1 if done_msg else 0)
    overall = ndone / max(n, 1)
    if not done_msg and cur in steps:
        s = steps[cur]
        if s["prog"]:
            a, b, eta, *extra = s["prog"]
            what = " · ".join(extra) if extra else f"{a:,}/{b:,}".replace(",", " ")
            out.append(f" Поточний крок  {bar(a / b)} {a / b:6.1%}  {what}  залишилось {eta or '?'}")
        else:
            out.append(f" Поточний крок  {D}(скрипт не виводить лічильник — останні рядки нижче){X}")
        for t in s["tail"]:
            out.append(f"   {D}{t}{X}")
        out.append("")
    out.append(f" Уся черга     {bar(overall)} {ndone}/{n} кроків · минуло {fmt_min(now - t0)}")
    out.append(" " + gpu())
    out.append("")
    if done_msg:
        out.append(f" {B}{G}Черга завершилась:{X} {done_msg}  →  reports/automation/LATEST.md")
    out.append(f" {D}Оновлення кожні 3 с · Ctrl+C — закрити монітор (черга працює далі){X}")
    return "\n".join(out)


def main():
    global OUT
    args = sys.argv[1:]
    if "--out" in args:
        i = args.index("--out"); OUT = Path(args[i + 1]); del args[i:i + 2]
    run = Path(args[0]) if args else latest_run()
    names = step_names(run)
    try:
        while True:
            sys.stdout.write("\x1b[2J\x1b[H" + render(run, names) + "\n")
            sys.stdout.flush()
            time.sleep(3)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

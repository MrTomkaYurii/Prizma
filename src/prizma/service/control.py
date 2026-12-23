"""Пульт суперадміна сервісу моделей: перемикачі конвеєра й моделей, монітори (GPU, CPU, ОЗП, кеші, база), журнал.

Перемикачі зберігаються в PRIZMA_HOME/data/app/live_config.json і застосовуються на льоту (без перезапуску):
  live_paused / collect     — живий конвеєр Telegram: пауза обробки / збір нових постів;
  chunk                     — розмір пачки постів на GPU (1…64; null — авто: мало нових — по одному, багато — по 32);
  web_paused                — цикл сайтів і фактчекерів;
  spans / political         — модель підсвітки (XLM-R) і політичний шар (XLM-R ×5); вимкнені — пости пишуться без них;
  localize                  — підсвітка за техніками на вимогу (POST /localize);
  mt_stream                 — переклад англійською в потоці: off / titles / full.
Модель технік (Gemma) — основа ПРИЗМИ, її не вимикаємо.
"""
from __future__ import annotations

import json
import sqlite3
import subprocess
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

from prizma.config import PRIZMA_HOME

APP_DIR = PRIZMA_HOME / "data" / "app"
CONFIG = APP_DIR / "live_config.json"
CHUNKS = (1, 2, 4, 8, 16, 32, 64)
DEFAULTS = {"live_paused": False, "collect": True, "chunk": None, "web_paused": False,
            "spans": True, "political": True, "localize": True, "mt_stream": None}


class LogBuffer:
    """Журнал сервісу для пульта: друкує як і раніше й тримає останні рядки з часом."""

    def __init__(self, n: int = 400):
        self.lines: deque[str] = deque(maxlen=n)

    def __call__(self, *args, **kw):
        msg = " ".join(str(a) for a in args)
        print(msg, **{k: v for k, v in kw.items() if k in ("flush", "end")}, flush=True)
        self.lines.append(f"{datetime.now():%H:%M:%S} {msg}")


class Control:
    def __init__(self, log: LogBuffer):
        self.log = log
        self.started = time.time()
        self.values = dict(DEFAULTS)
        try:
            self.values.update({k: v for k, v in json.loads(CONFIG.read_text(encoding="utf-8")).items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def save(self) -> None:
        CONFIG.write_text(json.dumps(self.values, ensure_ascii=False), encoding="utf-8")

    def validate(self, key: str, value):
        if key not in DEFAULTS:
            raise ValueError(f"невідоме налаштування {key}")
        if key == "chunk":
            if value is not None and value not in CHUNKS:
                raise ValueError(f"розмір пачки — {CHUNKS} або null (авто)")
        elif key == "mt_stream":
            if value not in ("off", "titles", "full"):
                raise ValueError("mt_stream — off / titles / full")
        elif not isinstance(value, bool):
            raise ValueError(f"{key} — true / false")
        return value

    def apply(self, state: dict) -> None:
        """Застосувати перемикачі до запущених частин сервісу."""
        v = self.values
        if (live := state.get("live")) is not None:
            live.paused, live.collect, live.chunk = v["live_paused"], v["collect"], v["chunk"]
        if (web := state.get("web")) is not None:
            web.paused = v["web_paused"]
        if (m := state.get("models")) is not None:
            m.enable_spans, m.enable_political = v["spans"], v["political"]
        if (mt := state.get("mt")) is not None and v["mt_stream"]:
            mt.mode = v["mt_stream"]
            mt.status["mode"] = mt.mode

    def set(self, state: dict, key: str, value) -> None:
        self.values[key] = self.validate(key, value)
        self.save()
        self.apply(state)
        self.log(f"[пульт] {key} = {value}")


def _gpu() -> dict | None:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.strip()
        name, u, mu, mt, t, p = [x.strip() for x in out.split(",")]
        return {"name": name, "util": int(u), "mem_used_mb": int(mu), "mem_total_mb": int(mt), "temp_c": int(t),
                "power_w": round(float(p), 1) if p.replace(".", "").isdigit() else None}
    except Exception:
        return None


_SPILL: list = [0.0, None]


def _spill_mb() -> int | None:
    """Скільки відеопам'яті сервісу Windows переклала в ОЗП (лічильник «GPU Process Memory / Shared Usage»).
    Саме це сповільнює обробку; загальна зайнятість GPU включає й робочий стіл, тож вона оманлива. Кеш 15 с."""
    import os
    if time.time() - _SPILL[0] < 15:
        return _SPILL[1]
    try:
        cmd = (f"(Get-Counter '\\GPU Process Memory(pid_{os.getpid()}_*)\\Shared Usage' -ErrorAction Stop).CounterSamples "
               "| Measure-Object CookedValue -Sum | ForEach-Object { [int]($_.Sum / 1MB) }")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=10).stdout.strip()
        _SPILL[1] = int(out) if out.isdigit() else None
    except Exception:
        _SPILL[1] = None
    _SPILL[0] = time.time()
    return _SPILL[1]


def _db_counts(app_db: Path) -> dict:
    try:
        con = sqlite3.connect(f"file:{app_db.as_posix()}?mode=ro", uri=True, timeout=2)
        q = lambda sql: con.execute(sql).fetchone()[0]
        res = {"file": app_db.name, "size_mb": round(app_db.stat().st_size / 2**20, 1),
               "posts": q("SELECT count(*) FROM news WHERE COALESCE(kind,'') != 'web'"),
               "articles": q("SELECT count(*) FROM news WHERE kind = 'web'"),
               "refutations": q("SELECT count(*) FROM refutations"),
               "claim_matches": q("SELECT count(*) FROM claim_matches"),
               "last_post": q("SELECT max(ingested_at) FROM news WHERE COALESCE(kind,'') != 'web'")}
        con.close()
        return res
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def _cache(path: Path, table: str) -> dict:
    if not path.exists():
        return {"rows": 0, "size_mb": 0}
    try:
        con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=2)
        n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        con.close()
    except Exception:
        n = None
    return {"rows": n, "size_mb": round(path.stat().st_size / 2**20, 1)}


def _size_mb(tensors) -> int:
    return round(sum(t.numel() * t.element_size() for t in tensors) / 2**20)


def _weights(module) -> tuple[str, int]:
    """Де лежить модель (gpu / ram) і скільки займають її ваги, МБ."""
    ts = [*module.parameters(), *module.buffers()]
    return ("gpu" if ts and ts[0].device.type == "cuda" else "ram"), _size_mb(ts)


def _model_memory(state: dict) -> dict:
    """Пам'ять ваг кожної моделі: {назва: {"gpu": МБ, "ram": МБ}}; без службової пам'яті CUDA й активацій."""
    res: dict[str, dict] = {}

    def put(name: str, where: str, mb: int) -> None:
        res.setdefault(name, {"gpu": 0, "ram": 0})[where] += mb

    try:
        if (m := state.get("models")) is not None:
            article = [p for n, p in m.g_model.named_parameters() if ".article." in n or n.endswith(".article")]
            where, total = _weights(m.g_model)
            extra = _size_mb(article)
            put("techniques", where, total - extra)
            if article:
                put("techniques_articles", where, extra)
            put("spans", *_weights(m.s_model))
            put("targets", *_weights(m.t_model))
            put("targets", "ram", _size_mb(v for sd in m.t_states for v in sd.values()))
        topics = getattr(state.get("live"), "topics", None)
        if topics is not None:
            put("topics", *_weights(topics.model))
        translator = getattr(state.get("translator"), "_model", None)
        if translator is not None:
            put("translator", *_weights(translator))
    except Exception as e:  # пульт не повинен падати через підрахунок пам'яті
        res["error"] = f"{type(e).__name__}: {e}"
    return res


def snapshot(state: dict, control: Control) -> dict:
    """Усе для пульта одним запитом."""
    import psutil
    import torch
    proc = psutil.Process()
    vm = psutil.virtual_memory()
    m, live, web, mt = state.get("models"), state.get("live"), state.get("web"), state.get("mt")
    tr = state.get("translator")
    torch_mem = None
    if torch.cuda.is_available():
        torch_mem = {"allocated_mb": round(torch.cuda.memory_allocated() / 2**20), "reserved_mb": round(torch.cuda.memory_reserved() / 2**20)}
    return {
        "now": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "uptime_s": int(time.time() - control.started),
        "control": control.values, "chunks": list(CHUNKS),
        "models": m.version if m else None, "models_ready": m is not None,
        "device": str(m.device) if m else None,
        "model_memory": _model_memory(state),
        "gpu": _gpu(), "torch": torch_mem, "spill_mb": _spill_mb(),
        "process": {"rss_mb": round(proc.memory_info().rss / 2**20), "cpu_pct": proc.cpu_percent(interval=None), "threads": proc.num_threads()},
        "system": {"cpu_pct": psutil.cpu_percent(interval=None), "ram_used_gb": round(vm.used / 2**30, 1), "ram_total_gb": round(vm.total / 2**30, 1)},
        "live": dict(live.status, queue_total=live.feed["queue_total"], paused=live.paused, chunk=live.chunk) if live else None,
        "web": dict(web.status, paused=getattr(web, "paused", False)) if web else None,
        "translate": {"stream": dict(mt.status) if mt else None, "translator": tr.stats if tr else None},
        "caches": {"translations": _cache(APP_DIR / "translations.sqlite", "seg"), "localize": _cache(APP_DIR / "localize.sqlite", "loc")},
        "db": _db_counts(live.app_db) if live else None,
        "log": list(control.log.lines)[-120:],
    }

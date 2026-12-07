"""Енергоспоживання робочої станції під навантаженням конвеєра (для розділу 4: тепловий баланс і ДБЖ).

Що міряємо на тих самих 500 постах закритого тесту UNLP:
  • простій: потужність GPU (nvidia-smi, кожні 0,5 с) 30 с без навантаження;
  • штатний режим: повний аналіз `Models.analyze` (техніки, фрагменти, політичний шар) на GPU —
    потужність GPU (середня, 95-й процентиль, максимум), температура, оберти вентилятора, завантаження CPU (psutil),
    час на пост; енергія GPU на 1 000 постів.
Потужність CPU, монітора й решти системи не вимірюється (немає датчиків) — у тексті беруться паспортні значення.

    python research/12_op_power/measure_power.py --run op_power_v1
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402

Q = "power.draw,temperature.gpu,fan.speed,utilization.gpu"


class Sampler(threading.Thread):
    def __init__(self, dt=0.5):
        super().__init__(daemon=True)
        self.dt, self.rows, self.cpu, self.stop_flag = dt, [], [], False

    def run(self):
        psutil.cpu_percent(None)
        while not self.stop_flag:
            out = subprocess.run(["nvidia-smi", f"--query-gpu={Q}", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True).stdout.strip().split(",")
            self.rows.append([float(x) for x in out])
            self.cpu.append(psutil.cpu_percent(None))
            time.sleep(self.dt)


def stats(s: Sampler) -> dict:
    a = np.array(s.rows)
    return {"n": len(a), "gpu_w_mean": round(float(a[:, 0].mean()), 1),
            "gpu_w_p95": round(float(np.percentile(a[:, 0], 95)), 1), "gpu_w_max": round(float(a[:, 0].max()), 1),
            "temp_max": round(float(a[:, 1].max()), 1), "fan_max_pct": round(float(a[:, 2].max()), 1),
            "gpu_util_mean": round(float(a[:, 3].mean()), 1), "cpu_pct_mean": round(float(np.mean(s.cpu)), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--idle", type=float, default=30)
    a = ap.parse_args()
    out = REPORTS_DIR / "op_power" / a.run
    out.mkdir(parents=True, exist_ok=False)

    s = Sampler(); s.start(); time.sleep(a.idle); s.stop_flag = True; s.join()
    idle = stats(s)
    print("простій:", idle)

    from prizma.service.models import Models
    m = Models(log=lambda *x: None)
    texts = unlp.load().test["content"].astype(str).tolist()[: a.n]
    m.analyze(texts[:16])  # прогрів
    s = Sampler(); s.start()
    t0 = time.perf_counter()
    for i in range(0, len(texts), 16):
        m.analyze(texts[i:i + 16])
    dt = time.perf_counter() - t0
    s.stop_flag = True; s.join()
    load = stats(s)
    load["sec_per_post"] = round(dt / len(texts), 3)
    load["gpu_wh_per_1000_posts"] = round(load["gpu_w_mean"] * dt / len(texts) * 1000 / 3600, 2)
    print("навантаження:", load)

    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,power.limit,power.min_limit,power.max_limit",
                          "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    res = {"run": a.run, "date": time.strftime("%Y-%m-%d %H:%M"), "gpu": gpu, "n_posts": len(texts),
           "idle": idle, "load": load}
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out / "metrics.json")


if __name__ == "__main__":
    main()

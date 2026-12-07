"""Інженерні розрахунки розділу 4 (охорона праці та БНС) на виміряних даних робочої станції.

Вхід: reports/op_power/op_power_v1/metrics.json (потужність GPU під навантаженням конвеєра і в простої).
Розрахунки:
  1) тепловий баланс приміщення аналітика й потрібний повітрообмін (за надлишковою теплотою);
  2) штучне освітлення методом коефіцієнта використання світлового потоку;
  3) електробезпека: струм навантаження лінії, опір петлі «фаза – нуль», час спрацювання автомата;
  4) автономна робота від ДБЖ / накопичувача в режимах конвеєра (БНС);
  5) пропускна здатність режиму без GPU проти живого потоку постів.
Прийняті (не виміряні) величини позначено в JSON полем «assumed».

    python research/12_op_power/calc_op.py --run op_calc_v1
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from prizma.config import REPORTS_DIR  # noqa: E402

# ---------------- прийняті параметри (джерело — у тексті розділу 4)
ROOM = dict(a=4.5, b=4.0, h=2.8, places=2)            # розрахункове приміщення на 2 робочі місця
P_CPU = 88.0       # Ryzen 5 7500F: PPT (максимальна потужність сокета), Вт
P_REST = 40.0      # материнська плата, ОЗП 32 ГБ, SSD, вентилятори, Вт
ETA_PSU = 0.90     # ККД блока живлення (клас 80 PLUS Gold при 50 % навантаження)
P_MON = 30.0       # монітор 27″, Вт (на кожне місце)
P_PC2 = 65.0       # друге місце: ноутбук аналітика, Вт
Q_MAN = 75.0       # явна теплота людини, помірно активна офісна робота (ASHRAE Fundamentals 2017, гл. 18, табл. 1), Вт
L_MAN = 36.0       # мінімальна витрата зовнішнього повітря на людину, м³/год (ДБН В.2.5-67:2013, дод. X, 10 дм³/с)
LUM = dict(E=400, Kz=1.45, z=1.1, Phi=3600, P=36, eta=0.47)  # освітлення: лк, коеф. запасу, нерівномірн., лм, Вт, коеф. викор.  # E і Kз = 1/MF за ДБН В.2.5-28:2018 (табл. Д.1 п. 5; дод. В: MF = 0,85·1·0,85·0,95 = 0,69)
C_AIR, RHO = 1.005, 1.2  # кДж/(кг·К), кг/м³
DT_AIR = 5.0       # різниця температур видаленого й припливного повітря, К
U0, COSPHI = 230.0, 0.95
LINE = dict(l=20.0, S=2.5, rho=0.0175, Ze=0.8, In=16, k_B=5)  # лінія: м, мм², Ом·мм²/м, Ом (прийнято), А, кратність B
STORAGE = {"ДБЖ 1500 ВА, 2×12 В 9 А·год (свинцево-кислотні)": dict(E=2 * 12 * 9, dod=0.8, eta=0.85),
           "ДБЖ 3000 ВА, 4×12 В 9 А·год": dict(E=4 * 12 * 9, dod=0.8, eta=0.85),
           "зарядна станція LiFePO4 2 кВт·год": dict(E=2048, dod=0.9, eta=0.88)}
CPU_SEC_PER_TEXT = 1.81  # детектор технік у 16 біт на процесорі (табл. В.2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--power", default="op_power_v1")
    a = ap.parse_args()
    out = REPORTS_DIR / "op_power" / a.run
    out.mkdir(parents=True, exist_ok=False)
    pw = json.loads((REPORTS_DIR / "op_power" / a.power / "metrics.json").read_text(encoding="utf-8"))
    g_load, g_idle = pw["load"]["gpu_w_p95"], pw["idle"]["gpu_w_mean"]

    # ---- 1. тепловий баланс
    S = ROOM["a"] * ROOM["b"]; V = S * ROOM["h"]
    ws_load = (g_load + P_CPU + P_REST) / ETA_PSU          # споживання з мережі робочої станції (теплота в приміщенні)
    ws_idle = (g_idle + 25 + P_REST) / ETA_PSU             # простій: CPU ≈ 25 Вт
    i_room = S / ((ROOM["h"] - 0.8) * (ROOM["a"] + ROOM["b"]))
    n_lum = math.ceil(LUM["E"] * S * LUM["Kz"] * LUM["z"] / (LUM["Phi"] * LUM["eta"]))
    E_fact = n_lum * LUM["Phi"] * LUM["eta"] / (S * LUM["Kz"] * LUM["z"])
    heat = {"робоча станція з GPU (навантаження)": ws_load, "монітори": P_MON * ROOM["places"],
            "ноутбук другого місця": P_PC2, "люди (явна теплота)": Q_MAN * ROOM["places"],
            "освітлення": n_lum * LUM["P"]}
    Q = sum(heat.values())
    L_heat = 3.6 * Q / (C_AIR * RHO * DT_AIR)
    L_hyg = L_MAN * ROOM["places"]
    L = max(L_heat, L_hyg)
    Q_ws_share = ws_load / Q

    # ---- 3. електробезпека
    P_line = ws_load + P_MON * ROOM["places"] + P_PC2
    I_load = P_line / (U0 * COSPHI)
    R_line = LINE["rho"] * 2 * LINE["l"] / LINE["S"] * 1.2   # 1,2 — нагрів жил до 70 °C
    Zs = LINE["Ze"] + R_line
    Ia = LINE["k_B"] * LINE["In"]
    Ik = U0 / Zs

    # ---- 4. автономна робота
    P_ups_modes = {"штатний (обробка на GPU)": ws_load + P_MON,
                   "черга (збір без обробки, GPU у простої)": ws_idle + P_MON,
                   "мінімальний (збір, монітор вимкнено)": ws_idle}
    runtime = {s: {m: round(v["E"] * v["dod"] * v["eta"] / p * 60, 1) for m, p in P_ups_modes.items()}
               for s, v in STORAGE.items()}
    posts_per_wh = 1000 / ((ws_load) * pw["load"]["sec_per_post"] * 1000 / 3600)

    # ---- 5. режим без GPU
    cap_cpu = 3600 / CPU_SEC_PER_TEXT
    res = {
        "inputs": {"power_run": a.power, "gpu_load_p95_w": g_load, "gpu_load_mean_w": pw["load"]["gpu_w_mean"],
                   "gpu_idle_w": g_idle, "sec_per_post_gpu": pw["load"]["sec_per_post"],
                   "assumed": dict(ROOM=ROOM, P_CPU=P_CPU, P_REST=P_REST, ETA_PSU=ETA_PSU, P_MON=P_MON, P_PC2=P_PC2,
                                   Q_MAN=Q_MAN, L_MAN=L_MAN, LUM=LUM, DT_AIR=DT_AIR, LINE=LINE)},
        "room": {"S_m2": S, "V_m3": round(V, 1), "S_per_place": S / ROOM["places"], "V_per_place": round(V / ROOM["places"], 1)},
        "lighting": {"room_index": round(i_room, 2), "n_luminaires": n_lum, "E_fact_lx": round(E_fact), "W": n_lum * LUM["P"]},
        "heat": {k: round(v, 1) for k, v in heat.items()} | {"Q_total_W": round(Q, 1), "ws_share": round(Q_ws_share, 3)},
        "ws_power": {"load_W": round(ws_load, 1), "idle_W": round(ws_idle, 1)},
        "air": {"L_heat_m3h": round(L_heat), "L_hyg_m3h": L_hyg, "L_m3h": round(L), "k_per_h": round(L / V, 1)},
        "electric": {"P_line_W": round(P_line), "I_load_A": round(I_load, 2), "R_line_Ohm": round(R_line, 3),
                     "Zs_Ohm": round(Zs, 3), "Zs_max_Ohm": round(U0 / Ia, 3), "Ia_A": Ia, "Ik_A": round(Ik)},
        "ups_modes_W": {k: round(v, 1) for k, v in P_ups_modes.items()},
        "ups_runtime_min": runtime,
        "posts_per_Wh_gpu": round(posts_per_wh, 1),
        "cpu_mode": {"posts_per_hour_capacity": round(cap_cpu)},
    }
    (out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out / "metrics.json")


if __name__ == "__main__":
    main()

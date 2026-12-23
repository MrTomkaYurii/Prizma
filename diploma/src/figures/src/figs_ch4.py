"""Рисунки розділу 4 (охорона праці та БНС), 07.12.2026.
Числа — зі звіту reports/op_power/op_calc_v2 (тепловий баланс, освітлення).
Запуск: python diploma/src/figures/src/figs_ch4.py [назва ...] → diploma/src/figures/acad/*.png"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from figs import *  # noqa: E402,F403
from figs import D, fsave  # noqa: E402

NL = "\n"
CALC = json.loads((REP / "op_power" / "op_calc_v2" / "metrics.json").read_text(encoding="utf-8"))


def op_factors():
    """4.1 Джерела, чинники й заходи на робочому місці аналітика."""
    L = CALC["lighting"]
    d = D(16.5, 8.9)
    X = [2.4, 7.5, 13.35]; Wc = [4.4, 4.6, 6.1]; H = 1.05
    for x, t in zip(X, ["Джерело", "Чинник", "Захід і норматив"]):
        d.text(x, 8.55, t, fontsize=11, fontweight="bold")
    rows = [
        (["екран, тексти", "і зображення"], ["зорове навантаження,", "недостатня освітленість"],
         [f"E = {L['E_fact_lx']} лк ({L['n_luminaires']} світильників),", "перерви (НПАОП 0.00-7.15-18)"]),
        (["робоча станція з GPU,", f"до {CALC['ws_power']['load_W']:.0f} Вт"],
         ["надлишкова теплота,", "порушення мікроклімату"],
         [f"повітрообмін {CALC['air']['L_m3h']} м³/год,", "кондиціонер (ДСН 3.3.6.042-99)"]),
        (["вентилятори GPU", "і блока живлення"], ["шум"],
         ["≤ 50 дБА, навчання моделей", "без людей у приміщенні"]),
        (["мережа 230 В,", "система TN-S"], ["ураження", "електричним струмом"],
         ["автомат B16 (Zs ≤ 2,88 Ом),", "ПЗВ 30 мА, провідник PE"]),
        (["стрічка пропаганди", "й воєнних зображень"], ["нервово-психічне", "перевантаження"],
         ["попередній відбір моделями,", "ліміт часу (ISO 45003)"]),
        (["тривала робота", "сидячи"], ["статичне навантаження,", "гіподинамія"],
         ["ергономіка місця,", "регламентовані перерви"]),
    ]
    y0, step = 7.6, 1.3
    for k, row in enumerate(rows):
        y = y0 - k * step
        fill = ACC_L if k == 4 else "white"
        for x, w, lines in zip(X, Wc, row):
            d.node(x, y, w, H, NL.join(lines), fill=fill if x != X[0] else "white", size=10)
        d.path([(X[0] + Wc[0] / 2, y), (X[1] - Wc[1] / 2, y)])
        d.path([(X[1] + Wc[1] / 2, y), (X[2] - Wc[2] / 2, y)])
    d.save("4_op_factors")


def bns_modes():
    """4.2 Алгоритм переходу конвеєра між режимами під час тривоги або відключення."""
    d = D(16.5, 10.6)
    XC, W, DW, DH = 5.9, 8.0, 7.0, 1.35
    d.oval(XC, 9.95, 6.6, 0.75, "Штатний режим: обробка на GPU")
    d.diamond(XC, 8.6, DW, DH, "Тривога\nабо зникнення 230 В?", size=10)
    d.node(XC, 7.1, W, 1.0, "Живлення від ДБЖ: збереження черги,\nконтрольна точка бази (SQLite WAL)", size=10)
    d.diamond(XC, 5.65, DW, DH, "Відключення\nдовше 10 хв?", size=10)
    d.node(XC, 4.2, W, 1.0, "Режим «черга»: обробку передано VPS (CPU),\nGPU-станцію коректно вимкнено", size=10)
    d.node(XC, 3.0, W, 0.75, "Персонал в укритті, пульт доступний дистанційно", size=10)
    d.diamond(XC, 1.6, DW, DH, "Живлення відновлено\nі відбій?", size=10)
    XR = 13.6
    d.node(XR, 5.65, 4.6, 1.1, "Повернення:\nдообробка черги на GPU", fill=ACC_L, edge=ACC, size=10)
    d.path([(XC, 9.575), (XC, 8.6 + DH / 2)])
    d.path([(XC, 8.6 - DH / 2), (XC, 7.6)], label="так", lpos=(XC + 0.15, 7.8))
    d.path([(XC + DW / 2, 8.6), (10.6, 8.6), (10.6, 9.95), (XC + 3.3, 9.95)], label="ні", lpos=(XC + DW / 2 + 0.15, 8.85))
    d.path([(XC, 6.6), (XC, 5.65 + DH / 2)])
    d.path([(XC, 5.65 - DH / 2), (XC, 4.7)], label="так", lpos=(XC + 0.15, 4.85))
    d.path([(XC + DW / 2, 5.65), (XR - 2.3, 5.65)], label="ні", lpos=(XC + DW / 2 + 0.15, 5.9))
    d.path([(XC, 3.7), (XC, 3.375)])
    d.path([(XC, 2.625), (XC, 1.6 + DH / 2)])
    d.path([(XC + DW / 2, 1.6), (XR, 1.6), (XR, 5.65 - 0.55)], label="так", lpos=(XC + DW / 2 + 0.15, 1.85))
    d.path([(XC - DW / 2, 1.6), (1.4, 1.6), (1.4, 4.2), (XC - W / 2, 4.2)], label="ні", lpos=(1.55, 1.85))
    d.path([(XR, 5.65 + 0.55), (XR, 9.95), (10.6, 9.95)], head=False)
    d.save("4_bns_modes")


ALL = {"op_factors": op_factors, "bns_modes": bns_modes}
if __name__ == "__main__":
    for n in (sys.argv[1:] or ALL):
        ALL[n]()

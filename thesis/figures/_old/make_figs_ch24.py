"""Рисунки до розділів 2.4 (архітектура гібридного конвеєра) і 4 (програмна реалізація, живий конвеєр).

    python thesis/figures/_old/make_figs_ch24.py

Схеми відображають фактичну реалізацію (src/prizma/*, app/); числа для рис. 4.2 читаються з бази застосунку
(C:\\prizma\\data\\app\\app_vN.sqlite, найновіша) — затримка «публікація в Telegram → оцінка в ПРИЗМІ».
"""
import glob
import os
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

OUT = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 13, "text.color": "black",
                     "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
                     "savefig.dpi": 250, "savefig.bbox": "tight", "savefig.facecolor": "white"})
K, MUTED, GRID = "black", "#6f6e69", "#bdbcb6"
C_DATA, C_MODEL, C_STORE, C_APP, C_POL = "#eef3fb", "#e8f6ef", "#f6f4ee", "#fff6d6", "#fdebe4"


def box(ax, x, y, w, h, title, sub="", fc="white", ec=K, fs=12):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.005,rounding_size=0.012", fc=fc, ec=ec, lw=1.0))
    ax.text(x + w / 2, y + h * (0.64 if sub else 0.5), title, ha="center", va="center", fontsize=fs, weight="bold")
    if sub:
        ax.text(x + w / 2, y + h * 0.3, sub, ha="center", va="center", fontsize=fs - 2.5, color="#333")


def arrow(ax, x1, y1, x2, y2, txt="", c=K, ls="-"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=c, lw=1.0, ls=ls, shrinkA=1, shrinkB=1))
    if txt:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.012, txt, ha="center", va="bottom", fontsize=9.5, color="#333")


def group(ax, x, y, w, h, label):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.01", fc="none", ec=GRID, lw=1.3, ls="--"))
    ax.text(x + 0.006, y + h - 0.012, label, ha="left", va="top", fontsize=10.5, color=MUTED, style="italic")


# ---------- Рис. 2.5 Гібридний конвеєр незалежних модулів ----------
def fig_architecture():
    fig, ax = plt.subplots(figsize=(15, 9.2)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    # Джерела
    group(ax, 0.01, 0.70, 0.17, 0.28, "Джерела даних")
    box(ax, 0.02, 0.86, 0.15, 0.08, "Telegram", "28 каналів, Telethon", C_DATA)
    box(ax, 0.02, 0.74, 0.15, 0.08, "UNLP 2025", "9 557 постів, Texty.org.ua", C_DATA)
    # Таблиці бази (контракти)
    group(ax, 0.40, 0.03, 0.20, 0.95, "Таблиці бази (контракти)")
    tabs = [("posts / images", 0.88), ("technique_scores", 0.76), ("фрагменти (spans)", 0.64), ("events / post_events", 0.52),
            ("target_scores", 0.40), ("images.pdq / ocr", 0.28), ("SQI, SQI-E, k3", 0.16), ("app_vN.sqlite · news", 0.05)]
    for t, y in tabs:
        box(ax, 0.42, y, 0.16, 0.07, t, "", C_STORE, fs=11)
    # Модулі (ліворуч — виробники)
    group(ax, 0.20, 0.03, 0.18, 0.95, "Модулі (моделі)")
    mods = [("M1 Збір", "Telethon / t.me/s", 0.88, C_DATA), ("M2 Техніки", "Gemma 2-2B + LoRA", 0.76, C_MODEL),
            ("M3 Фрагменти", "XLM-R-large", 0.64, C_MODEL), ("M4 Події", "e5 + онлайн-клас.", 0.52, C_MODEL),
            ("M5 Мішень і тон", "XLM-R, ансамбль 5", 0.40, C_POL), ("M6 Фото", "PDQ, EasyOCR", 0.28, C_MODEL),
            ("M7 Індекс", "SQI-E, k3", 0.16, C_MODEL), ("M8 Експорт / живий", "FastAPI-сервіс", 0.05, C_APP)]
    for t, s, y, c in mods:
        box(ax, 0.215, y, 0.15, 0.07, t, s, c, fs=11)
        arrow(ax, 0.365, y + 0.035, 0.42, y + 0.035)
    arrow(ax, 0.17, 0.90, 0.215, 0.915)
    arrow(ax, 0.17, 0.78, 0.215, 0.795)
    ax.text(0.19, 0.765, "навчання", ha="center", va="top", fontsize=9.5, color="#333")
    # Споживачі (праворуч)
    group(ax, 0.62, 0.03, 0.37, 0.95, "Споживачі результатів")
    box(ax, 0.64, 0.80, 0.33, 0.12, "Базовий рівень: усі маніпуляції", "техніки · підсвітка · фото · SQI-E · теми · «Наживо»", C_APP)
    box(ax, 0.64, 0.58, 0.33, 0.14, "Політичний шар (надбудова)", "лише політичні пости (relevant ≥ 0,7):\nмішень і тон · наративи · асиметрія k3", C_POL)
    box(ax, 0.64, 0.38, 0.33, 0.12, "Валідація (розділ 3)", "AUC ІМІ vs СБУ/РНБО · ефекти групи й мови", "white")
    box(ax, 0.64, 0.16, 0.33, 0.14, "Застосунок .NET 10 (Blazor)", "читає готові таблиці · не запускає моделей\nоновлення кожні 20 с", C_APP)
    for y in (0.885, 0.765, 0.645, 0.525, 0.285):
        arrow(ax, 0.58, y, 0.64, 0.86, c=MUTED)
    arrow(ax, 0.58, 0.405, 0.64, 0.65, c=MUTED)
    arrow(ax, 0.58, 0.195, 0.64, 0.44, c=MUTED)
    arrow(ax, 0.58, 0.085, 0.64, 0.23)
    ax.text(0.5, -0.01, "Модулі не викликають один одного: кожен читає вхід із таблиць бази й записує туди результат, тож будь-яку модель можна замінити незалежно",
            ha="center", va="top", fontsize=11, color="#333")
    fig.savefig(os.path.join(OUT, "fig2_5_architecture.png")); plt.close(fig)


# ---------- Рис. 4.1 Два цикли живого конвеєра ----------
def fig_live_loops():
    fig, ax = plt.subplots(figsize=(15, 6.6)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    group(ax, 0.01, 0.52, 0.98, 0.46, "Швидкий цикл · щохвилини (fast)")
    steps = [("Збір", "нові пости 28 каналів\n+ фото (Telethon, min_id)", C_DATA), ("Вибір", "ще не оцінені, ≤ 48 год,\nнайновіші першими, ≤ 600", C_STORE),
             ("Моделі", "Gemma: 10 технік\nXLM-R: фрагменти + техніка\nXLM-R×5: мішень, тон, наративи", C_MODEL),
             ("Фото", "PDQ + пошук того самого\nфото в іншому каналі", C_MODEL), ("Запис", "news + ingested_at\n(SQLite, WAL)", C_STORE)]
    for i, (t, s, c) in enumerate(steps):
        x = 0.025 + i * 0.195
        box(ax, x, 0.58, 0.17, 0.30, t, s, c, fs=12)
        if i:
            arrow(ax, x - 0.025, 0.73, x, 0.73)
    group(ax, 0.01, 0.03, 0.62, 0.44, "Повільний цикл · кожні 5 хв (slow)")
    slow = [("Фото", "дозавантаження ≤ 80,\nперевірка повторів", C_MODEL), ("Кольори", "техніка для фрагментів\nстарих постів, ≤ 1 500", C_MODEL),
            ("Теми", "e5 + онлайн-кластеризація\n72 год, ≥ 4 канали", C_MODEL)]
    for i, (t, s, c) in enumerate(slow):
        x = 0.025 + i * 0.2
        box(ax, x, 0.08, 0.18, 0.30, t, s, c, fs=12)
        if i:
            arrow(ax, x - 0.02, 0.23, x, 0.23)
    box(ax, 0.68, 0.08, 0.30, 0.30, "Застосунок", "кожні 20 с: нові рядки (rowid),\nзмінені (changed_at), теми →\n«Наживо», стрічка, теми, джерела", C_APP)
    arrow(ax, 0.965, 0.58, 0.88, 0.38, "нові пости")
    arrow(ax, 0.61, 0.23, 0.68, 0.23, "зміни")
    fig.savefig(os.path.join(OUT, "fig4_1_live_loops.png")); plt.close(fig)


# ---------- Рис. 4.2 Затримка «публікація → ПРИЗМА» ----------
FAST_SINCE = "2026-10-15T17:25"  # запуск швидкого циклу (щохвилинне опитування каналів)

def fig_latency():
    db = sorted(glob.glob(r"C:\prizma\data\app\app_v*.sqlite"), key=lambda p: int(os.path.basename(p)[5:-7]))[-1]
    con = sqlite3.connect(db)
    d = pd.read_sql("SELECT date, ingested_at FROM news WHERE ingested_at >= ?", con, params=(FAST_SINCE,))
    con.close()
    lag = (pd.to_datetime(d.ingested_at, utc=True) - pd.to_datetime(d.date, utc=True)).dt.total_seconds() / 60
    lag = lag[(lag >= 0) & (lag <= 60)]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.hist(lag, bins=np.arange(0, 61, 1), color="#2a78d6", edgecolor=K, lw=0.4)
    for q, ls in [(0.5, "-"), (0.9, "--")]:
        v = lag.quantile(q)
        ax.axvline(v, color=K, lw=1.1, ls=ls)
        ax.text(v + 0.6, ax.get_ylim()[1] * 0.9, f"{'медіана' if q == 0.5 else '90-й перцентиль'}: {v:.1f} хв".replace(".", ","), fontsize=11)
    ax.set_xlabel("хвилин від публікації в Telegram до оцінки в ПРИЗМІ"); ax.set_ylabel("постів")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(f"швидкий цикл (опитування щохвилини): n = {len(lag)} постів", fontsize=12)
    fig.savefig(os.path.join(OUT, "fig4_2_latency.png")); plt.close(fig)
    return {"n": int(len(lag)), "median": float(lag.median()), "p90": float(lag.quantile(.9))}


if __name__ == "__main__":
    fig_architecture(); fig_live_loops(); print(fig_latency())

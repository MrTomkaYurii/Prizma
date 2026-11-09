"""Рисунки до розділу 3: перенесення моделі технік на статті (донавчання на 1 000 абзацах) і стиснення int8 для VPS.
Запуск: python make_figs_transfer.py

Усі числа читаються зі звітів (нічого не вводиться вручну):
  • reports/m10_online_media/art_model_eval_v1/metrics.json — «до / після» (контроль Telegram — розмітка за правилом v1);
  • reports/m10_online_media/art_model_eval_posthoc_v1/metrics.json — та сама оцінка, контроль переразмічено за v2 (post hoc);
  • reports/m8_app/quant/quant_eval_v1/metrics.json — int8 на процесорі проти еталона (GPU, bf16).
Рисунок будується лише для звітів, що вже існують.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = os.path.dirname(os.path.abspath(__file__))
REP = os.path.join(OUT, "..", "..", "..", "reports")
plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 14, "text.color": "black",
    "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
    "axes.edgecolor": "black", "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 250, "savefig.bbox": "tight", "savefig.facecolor": "white",
})
BASE, NEW = "#9a9893", "#2a78d6"


def load(*p):
    f = os.path.join(REP, *p)
    if not os.path.exists(f):
        return None
    with open(f, encoding="utf-8") as h:
        return json.load(h)


def c(v, nd=3):
    return f"{v:.{nd}f}".replace(".", ",")


def bars(ax, labels, a, b, title, la="чинна модель", lb="+ 1 000 абзаців статей"):
    x = np.arange(len(labels)); w = 0.38
    for xs, vals, col, lab in ((x - w / 2, a, BASE, la), (x + w / 2, b, NEW, lb)):
        r = ax.bar(xs, vals, w, color=col, label=lab)
        for rect, v in zip(r, vals):
            ax.text(rect.get_x() + rect.get_width() / 2, v + 0.01, c(v, 2), ha="center", va="bottom", fontsize=12)
    ax.set_xticks(x, labels); ax.set_title(title, fontsize=14); ax.set_ylim(0, max(max(a), max(b)) * 1.25 + 0.05)


def fig_transfer():
    r = load("m10_online_media", "art_model_eval_v1", "metrics.json")
    if r is None:
        return
    ph = load("m10_online_media", "art_model_eval_posthoc_v1", "metrics.json")
    n = 3 if ph else 2
    fig, axs = plt.subplots(1, n, figsize=(5.2 * n, 4.6))
    keys = [("micro_f1", "micro-F1"), ("any_f1", "F1 «є техніка»"), ("neutral_fpr", "хибні тривоги")]
    lab = [t for _, t in keys]
    bars(axs[0], lab, [r["base"]["articles"][k] for k, _ in keys],
         [r["new"]["articles"][k] for k, _ in keys], f"Статті ({r['n_articles']} абзаців)")
    bars(axs[1], lab, [r["base"]["telegram"][k] for k, _ in keys], [r["new"]["telegram"][k] for k, _ in keys],
         f"Пости Telegram ({r['n_telegram']}), розмітка v1")
    if ph:
        bars(axs[2], lab, [ph["base"]["telegram"][k] for k, _ in keys], [ph["new"]["telegram"][k] for k, _ in keys],
             "Пости Telegram, розмітка v2 (post hoc)")
    u0, u1 = r["base"]["unlp"]["test_private_macro_f1"], r["new"]["unlp"]["test_private_macro_f1"]
    axs[0].legend(loc="upper left", frameon=False, fontsize=12)
    fig.suptitle(f"Донавчання моделі технік на абзацах статей · UNLP Private macro-F1: {c(u0)} → {c(u1)}", fontsize=15)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig3_11_article_transfer.png")); plt.close(fig)


def fig_quant():
    q = load("m8_app", "quant", "quant_eval_v1", "metrics.json")
    if q is None:
        return
    rows = []
    if "techniques" in q:
        t = q["techniques"]
        rows.append(("Техніки (Gemma 2-2B)", t["reference"]["macro_f1"], t["int8_cpu"]["macro_f1"], "macro-F1", t["sec_per_text_cpu"]))
    if "spans" in q:
        s = q["spans"]
        rows.append(("Підсвітка (XLM-R)", s["reference"]["char_f1_post"], s["int8_cpu"]["char_f1_post"], "char-F1", s["sec_per_text_cpu"]))
    if "political" in q:
        p = q["political"]
        rows.append(("Політичний шар (5 × XLM-R)", 1.0, p["agree_target_tone_on_relevant"], "збіг мішень+тон", p["sec_per_text_cpu_5folds"]))
    if "e5" in q:
        e = q["e5"]
        rows.append(("Теми (e5), int8", 1.0, e["cos_mean"], "косинус", e["sec_per_text_cpu"]))
        rows.append(("Теми (e5), fp32 на CPU", 1.0, e["fp32_cpu"]["cos_mean"], "косинус", e["fp32_cpu"]["sec_per_text_cpu"]))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 0.7 * len(rows) + 2), gridspec_kw={"width_ratios": [1.4, 1]})
    y = np.arange(len(rows))[::-1]
    a1.barh(y + 0.2, [r[1] for r in rows], 0.38, color=BASE, label="еталон (GPU, bf16)")
    a1.barh(y - 0.2, [r[2] for r in rows], 0.38, color=NEW, label="процесор (стиснено)")
    for yy, r in zip(y, rows):
        a1.text(r[2] + 0.01, yy - 0.2, f"{c(r[2])} ({r[3]})", va="center", fontsize=11)
    a1.set_yticks(y, [r[0] for r in rows]); a1.set_xlim(0, 1.35); a1.legend(frameon=False, fontsize=11, loc="lower right")
    a1.set_title("Якість: еталон і процесор", fontsize=14)
    a2.barh(y, [r[4] for r in rows], color=NEW)
    for yy, r in zip(y, rows):
        a2.text(r[4] + 0.02, yy, c(r[4], 2), va="center", fontsize=11)
    a2.set_yticks(y, [""] * len(rows)); a2.set_title(f"Секунд на текст ({q['cpu_threads']} потоків CPU)", fontsize=14)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig3_12_int8_cpu.png")); plt.close(fig)


if __name__ == "__main__":
    fig_transfer()
    fig_quant()
    print("Готово:", [f for f in os.listdir(OUT) if f.startswith(("fig3_11", "fig3_12"))])

"""Рисунок розділу 3 — криві навчання: macro-F1 на валідації за епохами, 5 фолдів (XLM-R-large і Gemma 2-2B + LoRA)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _style import *  # noqa: E402,F403

runs = {"XLM-R-large": J("m1_text/xlmr_large_v1/run.json"),          # src: reports/m1_text/xlmr_large_v1/run.json
        "Gemma 2-2B + LoRA": J("m1_text/gemma2_2b_lora_v1/run.json")}  # src: reports/m1_text/gemma2_2b_lora_v1/run.json
fig, axes = plt.subplots(1, 2, figsize=(6.5, 3.1), sharey=True)
for ax, (name, run) in zip(axes, runs.items()):
    for f, h in sorted(run["histories"].items()):
        ax.plot(h["epoch"], h["val_macro_f1"], marker="o", lw=1.4, color=INK if f == "fold0" else MUTED,
                label="фолд 0" if f == "fold0" else None)
    ax.set_title(name, fontsize=13)
    ax.set_xlabel("Епоха")
    ax.grid(color=GRID, lw=0.6)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: comma(v, 2)))
axes[0].set_ylabel("macro-F1 на валідації")
axes[1].plot([], [], color=MUTED, marker="o", label="фолди 1–4")
axes[1].legend(loc="lower right")
axes[0].yaxis.set_major_locator(plt.MultipleLocator(0.02))  # v2: крок 0,02, щоб підписи не дублювалися при округленні
save(fig, "3_learning_curves")

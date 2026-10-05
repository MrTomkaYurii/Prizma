"""Рисунки до концепції системи. Запуск: python make_figs_concept.py"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11.5, "text.color": "black", "xtick.color": "black", "ytick.color": "black", "axes.labelcolor": "black",
                     "savefig.dpi": 220, "savefig.bbox": "tight", "savefig.facecolor": "white"})
INK, INK2, MUTED, GRID = "#000000", "#000000", "#6f6e69", "#e6e5e0"
S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"
T1, T2, T3, TN = "#e8f1fc", "#fdeee7", "#e5f6ef", "#f3f2ee"


def box(ax, x, y, w, h, title, sub="", fc=TN, ec=MUTED, fs=10.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.012", fc=fc, ec=ec, lw=1.1))
    if sub:
        ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center", fontsize=fs, color=INK, fontweight="bold")
        ax.text(x + w / 2, y + h * 0.30, sub, ha="center", va="center", fontsize=fs - 1.5, color=INK2, linespacing=1.15)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=fs, color=INK, fontweight="bold")


def arrow(ax, x1, y1, x2, y2, c=MUTED):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=c, lw=1.1, shrinkA=0, shrinkB=0))


def group(ax, x, y, w, h, label, lx=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.01", fc="none", ec=GRID, lw=1.4, ls="--"))
    ax.text(lx if lx is not None else x + 0.012, y + h, " " + label + " ", ha="left", va="center", fontsize=10.5, color=INK, style="italic",
            bbox=dict(fc="white", ec="none", pad=0.5))


# ---------- Архітектура ----------
def fig_arch():
    fig, ax = plt.subplots(figsize=(11, 7.2)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    # Шар 1: збір
    group(ax, 0.01, 0.80, 0.98, 0.18, "Шар збору даних")
    box(ax, 0.03, 0.82, 0.22, 0.13, "Реєстр джерел", "список каналів/сайтів,\nметадані, еталонні мітки")
    box(ax, 0.32, 0.885, 0.30, 0.07, "Telegram-колектор", "Telethon: текст, фото, пересилання", fs=10)
    box(ax, 0.32, 0.815, 0.30, 0.06, "Веб/RSS-колектор", "feedparser + trafilatura", fs=10)
    box(ax, 0.72, 0.82, 0.25, 0.13, "Черга повідомлень", "Redis Streams\n(posts.raw → posts.ready)")
    arrow(ax, 0.25, 0.90, 0.32, 0.92); arrow(ax, 0.25, 0.86, 0.32, 0.845)
    arrow(ax, 0.62, 0.92, 0.72, 0.90); arrow(ax, 0.62, 0.845, 0.72, 0.86)
    # Шар 2: передобробка
    group(ax, 0.01, 0.63, 0.98, 0.15, "Шар передобробки")
    box(ax, 0.03, 0.65, 0.22, 0.10, "Нормалізація, мова, OCR", "дедуплікація; fastText lid;\nTesseract (текст на фото)")
    box(ax, 0.28, 0.65, 0.22, 0.10, "Медіа", "завантаження фото,\nперцептивні хеші (PDQ)")
    box(ax, 0.53, 0.65, 0.22, 0.10, "Ембедінги", "BGE-M3 (текст),\nSigLIP 2 (зображення)")
    box(ax, 0.78, 0.65, 0.19, 0.10, "Копії / форварди", "MinHash, граф\nпересилань")
    arrow(ax, 0.845, 0.82, 0.845, 0.75)
    # Шар 3: аналіз
    group(ax, 0.01, 0.36, 0.98, 0.25, "Шар аналізу (GPU-воркери)", lx=0.415)
    mods = [("M2–M3 Текст", "10 технік +\nфрагменти", T1, S1), ("M12 Політика", "релевантність,\n9 наративів", T1, S1),
            ("M13 Перевірка", "пошук у базі\nспростувань", T3, S3), ("M5 Фото–підпис", "SigLIP 2 +\nголова", T2, S2),
            ("M6–M7 Фото", "повтор,\nсинтетика", T2, S2), ("M4 Події", "кластери,\nпідтвердження", T3, S3)]
    w6, g6 = 0.148, 0.012
    xs = []
    for i, (h, sub, fc, ec) in enumerate(mods):
        x = 0.03 + i * (w6 + g6); xs.append(x + w6 / 2)
        box(ax, x, 0.47, w6, 0.11, h, sub, fc=fc, ec=ec, fs=10)
    box(ax, 0.28, 0.375, 0.47, 0.075, "M8 Калібрування сигналів", "температурне масштабування / ізотонічна регресія", fs=10.5)
    for x in (0.14, 0.39, 0.64, 0.875): arrow(ax, x, 0.65, x, 0.58)
    for x in xs: arrow(ax, x, 0.47, min(max(x, 0.30), 0.73), 0.445)
    # Шар 4: зберігання та агрегація
    group(ax, 0.01, 0.17, 0.98, 0.17, "Шар зберігання та агрегації")
    box(ax, 0.03, 0.19, 0.30, 0.11, "PostgreSQL + pgvector", "пости, сигнали, події, ембедінги;\nсховище зображень (файли)")
    box(ax, 0.37, 0.19, 0.30, 0.11, "M9 Агрегатор індексу", "SQI(s, t) з довірчим інтервалом;\nрозклад за компонентами", fc=T1, ec=S1)
    box(ax, 0.71, 0.19, 0.26, 0.11, "M10 Пояснення (LLM)", "MamayLM / Lapa 12B (4-bit),\nза запитом аналітика")
    arrow(ax, 0.51, 0.375, 0.51, 0.30); arrow(ax, 0.37, 0.245, 0.33, 0.245); arrow(ax, 0.67, 0.245, 0.71, 0.245)
    # Шар 5: представлення
    group(ax, 0.01, 0.01, 0.98, 0.14, "Шар представлення та MLOps", lx=0.53)
    box(ax, 0.03, 0.03, 0.22, 0.09, "REST API", "FastAPI")
    box(ax, 0.28, 0.03, 0.22, 0.09, "Аналітична панель", "Streamlit: події, джерела, пости")
    box(ax, 0.53, 0.03, 0.20, 0.09, "Розмітка", "Label Studio")
    box(ax, 0.76, 0.03, 0.21, 0.09, "Експерименти", "MLflow: моделі, метрики")
    arrow(ax, 0.18, 0.19, 0.14, 0.12); arrow(ax, 0.25, 0.075, 0.28, 0.075)
    fig.savefig(os.path.join(OUT, "figC_1_architecture.png")); plt.close(fig)


# ---------- Розгортання ----------
def fig_deploy():
    fig, ax = plt.subplots(figsize=(11, 5.6)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.01, 0.02), 0.98, 0.96, boxstyle="round,pad=0.004,rounding_size=0.015", fc="#fbfbfa", ec=INK2, lw=1.4))
    ax.text(0.025, 0.95, "Робоча станція: Windows 11 · RTX 5070 (12 ГБ) · 32 ГБ DDR5", fontsize=12, fontweight="bold", color=INK, va="top")
    ax.add_patch(FancyBboxPatch((0.03, 0.06), 0.62, 0.80, boxstyle="round,pad=0.004,rounding_size=0.012", fc="white", ec=MUTED, lw=1.2))
    ax.text(0.045, 0.84, "WSL2 (Ubuntu) + Docker Compose + NVIDIA Container Toolkit", fontsize=10.5, color=INK2, va="top", style="italic")
    cont = [("collector", "Telethon, RSS", TN), ("redis", "черга", TN), ("postgres", "+ pgvector", TN),
            ("worker-text", "GPU: XLM-R", T1), ("worker-image", "GPU: SigLIP 2, CLIP", T2), ("worker-events", "GPU/CPU: BGE-M3", T3),
            ("aggregator", "SQI, cron", T1), ("api", "FastAPI", TN), ("dashboard", "Streamlit", TN),
            ("llm", "llama.cpp / Ollama", TN), ("mlflow", "трекінг", TN), ("label-studio", "розмітка", TN)]
    for i, (n, d, c) in enumerate(cont):
        r, k = divmod(i, 3)
        box(ax, 0.05 + k * 0.20, 0.64 - r * 0.18, 0.18, 0.14, n, d, fc=c, ec=MUTED, fs=10)
    # бюджет GPU
    ax.text(0.68, 0.84, "Бюджет відеопам'яті", fontsize=10.5, color=INK, va="top", fontweight="bold")
    items = [("XLM-R-large (fp16)", 1.5), ("SigLIP 2 base", 1.0), ("CLIP ViT-L/14", 1.0), ("BGE-M3", 1.5), ("LLM 12B, 4-bit", 7.5)]
    y = 0.76; X0, WMAX = 0.68, 0.27
    for n, gb in items:
        ax.text(X0, y, f"{n}: ≈{gb:g} ГБ", fontsize=9.5, color=INK2, va="top")
        ax.add_patch(plt.Rectangle((X0, y - 0.075), WMAX * gb / 12, 0.03, fc=S1 if "LLM" not in n else "#7fb0ea", ec="white"))
        y -= 0.115
    ax.plot([X0 + WMAX] * 2, [y + 0.06, 0.78], color=S2, lw=1.2, ls="--")
    ax.text(X0 + WMAX, 0.785, "12 ГБ", fontsize=9.5, color=S2, ha="center", va="bottom")
    ax.text(X0, 0.135, "Оцінки орієнтовні. LLM завантажується\nза запитом; навчання й обслуговування\nне виконуються одночасно.", fontsize=9.5, color=INK, va="top")
    fig.savefig(os.path.join(OUT, "figC_2_deployment.png")); plt.close(fig)


# ---------- Дорожня карта ----------
def fig_roadmap():
    st = [("Е0 Інфраструктура, збір даних", 0, 2, TN),
          ("Е1 Текстовий модуль (UNLP 2025)", 1, 3, T1),
          ("Е2 Модуль зображень (EN-навчання)", 3, 3, T2),
          ("Е3 Події та агрегатор SQI (EN-валідація)", 5, 3, T1),
          ("Е4 Панель, API — EN/UA MVP v1", 7, 2, TN),
          ("Е5 UA-дані: OOC-тест, експертні рейтинги", 4, 5, T3),
          ("Е6 UA-валідація, LLM QLoRA, абляції", 9, 3, T1),
          ("Е7 Експерименти й написання розділів 2–4", 10, 4, TN)]
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    for i, (n, s, d, c) in enumerate(st):
        y = len(st) - 1 - i
        ax.barh(y, d, left=s, height=0.62, color=c, edgecolor=MUTED, lw=1)
        ax.text(-0.2, y, n, ha="right", va="center", fontsize=10.5, color=INK)
    ax.axvline(9, color=S2, lw=1.2, ls="--"); ax.text(9.1, len(st) - 0.45, "UA-MVP", color=S2, fontsize=10)
    ax.axvline(7, color=S1, lw=1.2, ls="--"); ax.text(7.1, len(st) - 0.45, "EN-MVP", color=S1, fontsize=10)
    ax.set_xlim(0, 14); ax.set_yticks([]); ax.set_xticks(range(0, 15, 2))
    ax.set_xlabel("Тижні від початку реалізації (орієнтовно)", color=INK2)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.tick_params(colors=INK2, length=0)
    fig.savefig(os.path.join(OUT, "figC_3_roadmap.png")); plt.close(fig)


if __name__ == "__main__":
    fig_arch(); fig_deploy(); fig_roadmap(); print("done")

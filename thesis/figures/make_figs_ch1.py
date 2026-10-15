"""Рисунки до розділу 1 (версія 2: чорний текст, великий кегль, лише верифіковані дані).\nЗапуск: python make_figs_ch1.py\nРозміри: ширина 7.2–7.6 дюйма, у документі вставляються на 16 см → масштаб ≈0.85, кегль 13 → ≈11 pt."""
import os, json, subprocess, textwrap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

OUT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(OUT)
plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 13, "text.color": "black",
    "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
    "axes.edgecolor": "black", "axes.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 250, "savefig.bbox": "tight", "savefig.facecolor": "white",
})
K = "black"
GRID = "#d9d8d3"
S1, S2, S3, S4 = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"   # категоріальні слоти 1–4
L1, L2, L3 = "#e8f1fc", "#fdeee7", "#e5f6ef"                    # світлі заливки тих самих тонів
NEUT = "#9c9b96"                                                # нейтральний для «інших»


def box(ax, x, y, w, h, text, fc="white", ec=K, fs=13, bold=False, lw=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.015", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=K,
            fontweight="bold" if bold else "normal", linespacing=1.2)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name)); plt.close(fig)


# ---------- Рис. 1.1 Рівні аналізу ----------
def fig_levels():
    fig, ax = plt.subplots(figsize=(7.6, 5.0)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    levels = [("L1  Повідомлення", "пост / стаття: техніки маніпуляції,\n«зображення — підпис», синтетика", L1, S1),
              ("L2  Подія", "кластер повідомлень про одну подію:\nкрос-джерельне підтвердження", L3, S3),
              ("L3  Джерело", "канал / видання: інтегральна\nоцінка якості в часі", L1, S1),
              ("L4  Мережа", "граф каналів: пересилання,\nскоординоване поширення", L2, S2)]
    h, gap, y0 = 0.19, 0.05, 0.03
    for i, (name, desc, fc, ec) in enumerate(levels):
        y = y0 + i * (h + gap)
        box(ax, 0.015, y, 0.31, h, name, fc=fc, ec=ec, fs=14, bold=True, lw=1.6)
        box(ax, 0.36, y, 0.62, h, desc, fs=13)
        if i < 3:
            ax.annotate("", xy=(0.165, y + h + gap - 0.003), xytext=(0.165, y + h + 0.003),
                        arrowprops=dict(arrowstyle="-|>", color=K, lw=1.4))
    ax.text(0.165, 0.995, "агрегація знизу вгору", ha="center", va="top", fontsize=12, style="italic")
    save(fig, "fig1_1_levels.png")


# ---------- Рис. 1.2 Корпус джерел ----------
YEAR = {"internews2025": 2025, "rating2025": 2025, "eeas2025": 2025, "dsa2022": 2022, "aiact2024": 2024, "lawMedia2022": 2022,
        "osavul": 2025, "cepa": 2025, "shu2017": 2017, "zhou2020": 2020, "guo2022": 2022, "alam2025": 2025,
        "dasan2019": 2019, "dasan2020": 2020, "piskorski2023": 2023, "dimitrov2024": 2024, "kyslyi2025": 2025,
        "bazdyrev2025": 2025, "akhynko2025": 2025, "bazdyrev2024": 2024, "sprenkamp2023": 2023, "jose2025": 2025,
        "vysotska2024": 2024, "nazarkevych2025": 2025, "vysotska2026": 2026, "padalko2025": 2025, "conneau2020": 2020,
        "hu2022": 2022, "dettmers2023": 2023, "mamaylm": 2026, "lapa": 2025, "radford2021": 2021, "zhai2023": 2023,
        "tschannen2025": 2025, "guo2017": 2017, "gilardi2023": 2023, "he2023": 2023, "gemma2": 2024, "chen2024": 2024,
        "mcinnes2017": 2017, "grootendorst2022": 2022, "smith2007": 2007, "pdq": 2019, "telethon": 2025,
        "nakamura2020": 2020, "luo2021": 2021, "shao2023": 2023, "qi2024": 2024, "papadopoulos2025": 2025,
        "liu2025": 2025, "yan2025": 2025, "he2025": 2025, "papadopoulos2026": 2026, "wang2020": 2020, "ojha2023": 2023,
        "pellegrini2025": 2025, "c2pa": 2024, "baly2018": 2018, "baly2020": 2020, "mujahid2025": 2025, "lin2023": 2023,
        "yang2025": 2025, "gruppi2022": 2022, "wang2026tag": 2026, "lamorgia2025": 2025, "kireev2025": 2025,
        "pacheco2021": 2021, "mannocci2026": 2026, "vistak2026": 2026,
        "terp2022": 2022, "solopova2023": 2023, "saaty1990": 1990, "imi2025": 2025, "mashkova2025": 2025, "mashkova2025b": 2025,
        "cedem2026": 2026, "shaar2020": 2020, "pikuliak2023": 2023, "peng2025": 2025, "euvsdisinfo": 2024, "stopfake": 2025,
        "voxcheck": 2025, "piskorski2025": 2025}
CAT = {"text": "Маніпуляції в тексті", "text-ua": "Маніпуляції в тексті", "llm": "Маніпуляції в тексті",
       "multimodal": "Зображення та мультимодальність", "multimodal-ua": "Зображення та мультимодальність", "image": "Зображення та мультимодальність",
       "source": "Джерело та мережа", "network": "Джерело та мережа",
       "models": "Моделі та інструменти", "models-ua": "Моделі та інструменти", "index": "Моделі та інструменти", "data": "Моделі та інструменти", "tools": "Моделі та інструменти",
       "context": "Контекст, наративи, огляди", "foundations": "Контекст, наративи, огляди", "factcheck": "Фактчекінг і перевірка тверджень"}


def fig_corpus():
    js = subprocess.run(["node", "-e", "const b=require(process.argv[1]);console.log(JSON.stringify(Object.fromEntries(Object.entries(b).map(([k,v])=>[k,v.topic]))))",
                         os.path.join(ROOT, "_build", "bib.js")], capture_output=True, text=True, encoding="utf-8").stdout
    topics = json.loads(js)
    cats = ["Маніпуляції в тексті", "Зображення та мультимодальність", "Фактчекінг і перевірка тверджень", "Джерело та мережа", "Моделі та інструменти", "Контекст, наративи, огляди"]
    cols = [S1, S2, "#e87ba4", S3, S4, NEUT]
    bins = ["до\n2019", "2019–\n2020", "2021–\n2022", "2023", "2024", "2025", "2026"]
    def b(y): return 0 if y < 2019 else 1 if y <= 2020 else 2 if y <= 2022 else {2023: 3, 2024: 4, 2025: 5, 2026: 6}[y]
    M = {c: [0] * len(bins) for c in cats}
    for k, t in topics.items():
        M[CAT[t]][b(YEAR[k])] += 1
    fig, ax = plt.subplots(figsize=(7.4, 4.3))
    bottom = [0] * len(bins)
    for c, col in zip(cats, cols):
        ax.bar(bins, M[c], bottom=bottom, color=col, edgecolor="white", linewidth=1.5, width=0.7, label=c)
        bottom = [a + v for a, v in zip(bottom, M[c])]
    for i, v in enumerate(bottom):
        ax.text(i, v + 0.4, str(v), ha="center", va="bottom", fontsize=13, fontweight="bold")
    ax.set_ylabel("Кількість джерел")
    ax.set_ylim(0, max(bottom) + 4)
    ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=11.5, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    save(fig, "fig1_2_corpus.png")
    return {c: sum(M[c]) for c in cats}, len(topics)


# ---------- Рис. 1.3 Розподіл технік UNLP ----------
def fig_unlp():
    data = [("Емоційно забарвлена лексика", 4932), ("Вибіркове подання фактів", 1280), ("Блискучі узагальнення", 1206),
            ("Кліше", 1158), ("Ейфорія", 1157), ("Страх, невизначеність, сумнів", 961), ("Апеляція до страху", 750),
            ("«А у вас...» (whataboutism)", 393), ("Ефект натовпу", 393), ("Солом'яне опудало", 345)]
    labels = [d[0] for d in data][::-1]; vals = [d[1] for d in data][::-1]
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    bars = ax.barh(labels, vals, color=S1, height=0.66)
    for bb, v in zip(bars, vals):
        ax.text(v + 60, bb.get_y() + bb.get_height() / 2, f"{v:,}".replace(",", " "), va="center", fontsize=12.5)
    ax.set_xlabel("Кількість постів, що містять техніку")
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    ax.set_xlim(0, 5800)
    save(fig, "fig1_3_unlp_techniques.png")


# ---------- Рис. 1.4 Лідерборд UNLP 2025 ----------
def fig_leaderboard():
    cls = [("GA", .49439), ("MolodiAmbitni", .46952), ("CVisBetter_SEU", .45519), ("OpenBabylon", .45265), ("KCRL", .43518),
           ("olehmell", .43460), ("CUET_DuoVation", .43388), ("Moneypulator", .41611), ("Affix", .41065), ("mediguards", .40224)]
    spn = [("GA", .64058), ("CVisBetter_SEU", .60456), ("MolodiAmbitni", .60001), ("OpenBabylon", .59096), ("KCRL", .58434),
           ("CUET_DuoVation", .58023), ("LLMInators", .56686), ("CUET_EagerBeavers", .56046), ("potato traders v2", .55578), ("Taleef Tamsal", .46652)]
    fam = {"GA": (S2, "Gemma 2-27B"), "MolodiAmbitni": (S4, "Gemma 2-2B + LoRA / XLM-R"), "CVisBetter_SEU": (S1, "XLM-R-large")}
    fig, axs = plt.subplots(1, 2, figsize=(7.6, 4.6), sharey=False)
    for ax, data, title, xl in [(axs[0], cls, "Класифікація технік", "macro-F1"), (axs[1], spn, "Локалізація фрагментів", "token-F1")]:
        names = [d[0] for d in data][::-1]; vals = [d[1] for d in data][::-1]
        colors = [fam.get(n, (NEUT, ""))[0] for n in names]
        bars = ax.barh(names, vals, color=colors, height=0.68)
        for bb, v in zip(bars, vals):
            ax.text(v + 0.005, bb.get_y() + bb.get_height() / 2, f"{v:.3f}".replace(".", ","), va="center", fontsize=11.5)
        lo = min(vals) - 0.03
        ax.set_xlim(round(lo, 2), max(vals) + 0.06)
        ax.set_title(title, fontsize=13.5, fontweight="bold"); ax.set_xlabel(xl)
        ax.tick_params(axis="y", labelsize=11.5, length=0)
        ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    from matplotlib.patches import Patch
    h = [Patch(color=c, label=l) for c, l in fam.values()] + [Patch(color=NEUT, label="інші команди")]
    fig.legend(handles=h, loc="lower center", ncol=2, frameon=False, fontsize=12, bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout()
    save(fig, "fig1_4_unlp_leaderboard.png")


# ---------- Рис. 1.5 LLM проти донавчених моделей ----------
def fig_llm_vs_ft():
    fig, axs = plt.subplots(1, 3, figsize=(7.6, 3.7))
    panels = [
        ("а) Фрагменти пропаганди\n(SemEval-2020), F1", [("GPT-4\nбез донавч.", 0.16, S2), ("RoBERTa-CRF\nдонавч.", 0.67, S1)], 0.8),
        ("б) Техніки UNLP 2025,\nmacro-F1", [("XLM-R-large\n(0,56 млрд)", 0.455, S1), ("Gemma 2\n(27 млрд)", 0.494, S2)], 0.6),
        ("в) Оцінки джерел,\nρ Спірмена", [("LLM —\nексперти", 0.50, S2), ("LLM —\nLLM", 0.79, NEUT)], 1.0),
    ]
    for ax, (t, items, ym) in zip(axs, panels):
        xs = range(len(items))
        ax.bar(xs, [v for _, v, _ in items], color=[c for *_, c in items], width=0.62)
        for x, (_, v, _) in zip(xs, items):
            ax.text(x, v + ym * 0.02, (f"{v:.3f}" if round(v, 2) != v else f"{v:.2f}").replace(".", ","), ha="center", va="bottom", fontsize=13, fontweight="bold")
        ax.set_xticks(list(xs)); ax.set_xticklabels([n for n, _, _ in items], fontsize=11.5)
        ax.set_ylim(0, ym); ax.set_title(t, fontsize=12.5)
        ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    fig.tight_layout(w_pad=1.6)
    save(fig, "fig1_5_llm_vs_ft.png")


# ---------- Рис. 1.6 OOC на NewsCLIPpings ----------
def fig_ooc():
    data = [("EANN", 58.1), ("VisualBERT", 58.6), ("CLIP", 66.0), ("Neu-Sym detector", 68.2), ("DT-Transformer", 77.1),
            ("CCN", 84.7), ("SNIFFER", 88.4)]
    fig, ax = plt.subplots(figsize=(7.4, 3.9))
    names = [d[0] for d in data]; vals = [d[1] for d in data]
    cols = [S1 if n != "SNIFFER" else S2 for n in names]
    bars = ax.barh(names, vals, color=cols, height=0.66)
    for bb, v in zip(bars, vals):
        ax.text(v + 0.6, bb.get_y() + bb.get_height() / 2, f"{v:.1f}".replace(".", ","), va="center", fontsize=12.5)
    ax.axvline(50, color=K, lw=1, ls="--"); ax.text(50.4, -0.75, "випадкове вгадування (50 %)", fontsize=11.5, va="center")
    ax.set_xlim(45, 95); ax.set_ylim(-1.2, 6.5); ax.set_xlabel("Точність (accuracy), %")
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    save(fig, "fig1_6_ooc_newsclippings.png")


# ---------- Рис. 1.7 Покриття критеріїв ----------
def fig_coverage(cov):
    # cov: список (критерій, бал), бал = частка робіт (+ = 1, ± = 0,5)
    names = [c for c, _ in cov][::-1]; vals = [v for _, v in cov][::-1]
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    cols = [S2 if v < 25 else S1 for v in vals]
    bars = ax.barh(names, vals, color=cols, height=0.62)
    for bb, v in zip(bars, vals):
        ax.text(v + 1, bb.get_y() + bb.get_height() / 2, f"{v:.0f} %", va="center", fontsize=12.5)
    ax.set_xlim(0, 105); ax.set_xlabel("Частка проаналізованих робіт, що задовольняють критерій, %")
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    save(fig, "fig1_7_coverage.png")


# ---------- Рис. 1.8 Матриця готовності ----------
def fig_readiness():
    rows = ["Техніки маніпуляції (текст)", "Локалізація фрагментів", "Політичні наративи", "Відповідність «фото — підпис»",
            "Синтетичні зображення", "Повторне використання фото", "Пошук спростованих тверджень", "Еталонні рейтинги джерел",
            "Мережа / координація", "LLM для пояснень"]
    cols = ["EN: дані", "EN: моделі", "UA: дані", "UA: моделі"]
    M = [[2, 2, 2, 2], [2, 2, 2, 2], [2, 2, 0, 1], [2, 2, 0, 1], [2, 2, 2, 2], [2, 2, 2, 2],
         [2, 2, 1, 1], [2, 2, 1, 0], [2, 2, 1, 2], [2, 2, 2, 2]]
    lab = {0: "немає", 1: "частково", 2: "є"}
    col = {0: "#f6c9b5", 1: "#b9d3f3", 2: "#ffffff"}
    fig, ax = plt.subplots(figsize=(7.4, 5.2))
    n = len(rows)
    for i in range(n):
        for j in range(4):
            v = M[i][j]
            ax.add_patch(plt.Rectangle((j, n - 1 - i), 1, 1, fc=col[v], ec=K, lw=0.8))
            ax.text(j + 0.5, n - 1 - i + 0.5, lab[v], ha="center", va="center", fontsize=12.5,
                    fontweight="bold" if v == 0 else "normal")
    ax.set_xlim(0, 4); ax.set_ylim(0, n)
    ax.set_xticks([j + 0.5 for j in range(4)]); ax.set_xticklabels(cols, fontsize=12.5, fontweight="bold"); ax.xaxis.tick_top()
    ax.set_yticks([n - 1 - i + 0.5 for i in range(n)]); ax.set_yticklabels(rows, fontsize=12.5)
    ax.tick_params(length=0)
    for s in ax.spines.values(): s.set_visible(False)
    ax.plot([2, 2], [0, n], color=K, lw=2.5)
    save(fig, "fig1_8_readiness.png")


# ---------- Рис. 1.9 Логіка переходу: прогалини → вимоги → модулі ----------
def fig_trace():
    G = ["G1 Фрагментарність\nрівнів аналізу", "G2 Ознаки веб-медіа\nнепридатні для Telegram", "G3 Англомовні синтетичні\nмультимодальні дані",
         "G4 Немає калібрування\nі невизначеності", "G5 Немає\nUA-еталонів", "G6 Закритість\nрішень", "G7 Немає потокового\nрежиму",
         "G8 LLM-детектори\nненадійні й дорогі", "G9 Немає політичного\nвиміру (наративів)", "G10 Немає UA-бази\nспростувань"]
    R = ["R1 Потоковий збір", "R2 Техніки, фрагменти", "R3 Аналіз зображень", "R4 Події, підтвердження",
         "R5 Калібровані сигнали", "R6 Індекс джерела + ДІ", "R7 Пояснення", "R8 Еталони, розмітка",
         "R9 Політ. фільтр, наративи", "R10 Пошук спростувань"]
    Mo = ["M0–M1 Збір, передобробка", "M2–M3 Текстові моделі", "M5–M7 Зображення", "M4 Події",
          "M8 Калібрування", "M9 Індекс SQI", "M10 Пояснення (LLM)", "Інструменти розмітки",
          "M12 Політ. фільтр, наративи", "M13 База спростувань"]
    GR = [(0, 4), (0, 5), (1, 5), (1, 3), (2, 2), (2, 7), (3, 4), (3, 5), (4, 7), (5, 6), (5, 0), (6, 0), (6, 3),
          (7, 1), (7, 6), (8, 8), (8, 5), (9, 9), (9, 7)]
    fig, ax = plt.subplots(figsize=(8.6, 8.0)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    def ys(n): return [0.92 - i * (0.88 / (n - 1)) for i in range(n)]
    yg, yr, ym = ys(len(G)), ys(len(R)), ys(len(Mo))
    xg, wg, xr, wr, xm, wm = 0.01, 0.28, 0.385, 0.25, 0.72, 0.26
    for a, b in GR: ax.plot([xg + wg + 0.008, xr - 0.008], [yg[a], yr[b]], color="#55544f", lw=1.0, zorder=0)
    for i in range(len(R)): ax.plot([xr + wr + 0.008, xm - 0.008], [yr[i], ym[i]], color="#55544f", lw=1.0, zorder=0)
    for y, t in zip(yg, G): box(ax, xg, y - 0.036, wg, 0.072, t, fc=L2, ec=S2, fs=10.5)
    for y, t in zip(yr, R): box(ax, xr, y - 0.025, wr, 0.05, t, fc=L1, ec=S1, fs=10.5)
    for y, t in zip(ym, Mo): box(ax, xm, y - 0.025, wm, 0.05, t, fc=L3, ec=S3, fs=10.5)
    for x, t in [(xg + wg / 2, "Прогалини"), (xr + wr / 2, "Вимоги"), (xm + wm / 2, "Компоненти")]:
        ax.text(x, 0.995, t, ha="center", va="top", fontsize=13, fontweight="bold")
    save(fig, "fig1_9_traceability.png")


# ---------- Рис. Таксономія політичних маніпуляцій у три шари ----------
def fig_taxonomy():
    fig, ax = plt.subplots(figsize=(8.6, 5.8)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    box(ax, 0.02, 0.84, 0.20, 0.12, "Пост", fc="white", fs=13, bold=True)
    box(ax, 0.32, 0.84, 0.36, 0.12, "Фільтр політичної\nрелевантності", fc=L3, ec=S3, fs=12.5, bold=True)
    box(ax, 0.78, 0.84, 0.20, 0.12, "неполітичний:\nнизька вага", fc="white", fs=11.5)
    ax.annotate("", xy=(0.32, 0.90), xytext=(0.22, 0.90), arrowprops=dict(arrowstyle="-|>", color=K, lw=1.3))
    ax.annotate("", xy=(0.78, 0.90), xytext=(0.68, 0.90), arrowprops=dict(arrowstyle="-|>", color=K, lw=1.3))
    cols = [("Шар 1. ТЕХНІКА", "як маніпулюють", "10 технік UNLP 2025:\nстрах, FUD,\n«а у вас...»,\nвибіркові факти...", L1, S1),
            ("Шар 2. НАРАТИВ", "про що", "11 наративів\nSemEval-2025\n+ внутрішні\nнаративи UA", L2, S2),
            ("Шар 3. МЕТА", "навіщо", "деморалізація,\nнедовіра, паніка,\nполяризація\n(DISARM, FIMI)", "#fdf3d6", S4)]
    W, G0 = 0.30, 0.02
    for i, (h, q, body, fc, ec) in enumerate(cols):
        x = G0 + i * (W + 0.03)
        box(ax, x, 0.57, W, 0.12, h + "\n" + q, fc=fc, ec=ec, fs=12.5, bold=True, lw=1.6)
        box(ax, x, 0.22, W, 0.31, body, fc="white", ec=ec, fs=12, lw=1.2)
        ax.annotate("", xy=(x + W / 2, 0.69), xytext=(0.5, 0.84), arrowprops=dict(arrowstyle="-|>", color=K, lw=1.1))
        ax.annotate("", xy=(x + W / 2, 0.135), xytext=(x + W / 2, 0.22), arrowprops=dict(arrowstyle="-|>", color=K, lw=1.1))
    box(ax, 0.02, 0.02, 0.96, 0.11, "Ваги шкідливості (попарні порівняння: автор + панель мовних моделей)\n→ сигнал маніпулятивності в індексі джерела", fc="#f3f2ee", ec=K, fs=12)
    save(fig, "fig1_10_taxonomy.png")


# ---------- Рис. Шар перевірки тверджень ----------
def fig_factcheck():
    fig, ax = plt.subplots(figsize=(9.0, 4.8)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    steps = [("Пост\n(текст + OCR)", "white", K), ("Виявлення\nтвердження\nдля перевірки", L1, S1),
             ("Нормалізація\nтвердження", L1, S1), ("Пошук у базі\nспростувань\n(BGE-M3 + BM25)", L1, S1),
             ("Збіг зі\nспростованим?\n→ сигнал k8", L2, S2)]
    w, gap, x0 = 0.168, 0.03, 0.015
    for i, (t, fc, ec) in enumerate(steps):
        x = x0 + i * (w + gap)
        box(ax, x, 0.58, w, 0.32, t, fc=fc, ec=ec, fs=11.5)
        if i < len(steps) - 1:
            ax.annotate("", xy=(x + w + gap, 0.74), xytext=(x + w, 0.74), arrowprops=dict(arrowstyle="-|>", color=K, lw=1.3))
    box(ax, 0.45, 0.06, 0.53, 0.32, "База спростувань (UA / RU / EN):\nStopFake, VoxCheck,\n«Детектор медіа», EUvsDisinfo,\nMultiClaim", fc="#f3f2ee", ec=K, fs=11.5)
    ax.annotate("", xy=(x0 + 3 * (w + gap) + w / 2, 0.58), xytext=(x0 + 3 * (w + gap) + w / 2, 0.38), arrowprops=dict(arrowstyle="-|>", color=K, lw=1.3))
    box(ax, 0.015, 0.06, 0.40, 0.32, "Паралельні перевірки:\nкросджерельне підтвердження;\nпоходження зображення", fc=L3, ec=S3, fs=11.5)
    save(fig, "fig1_11_factcheck.png")


# ---------- Рис. Пошук уже спростованих тверджень (SemEval-2025 T7) ----------
def fig_claim_retrieval():
    data = [("BM25 (базовий)", 0.60275, NEUT), ("E5-Large (базовий)", 0.63725, NEUT),
            ("Найкраща система,\nміжмовний трек", 0.85875, S1), ("Найкраща система,\nодномовний трек", 0.9601, S1)]
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    names = [d[0] for d in data]; vals = [d[1] for d in data]
    bars = ax.barh(names, vals, color=[d[2] for d in data], height=0.6)
    for bb, v in zip(bars, vals):
        ax.text(v + 0.01, bb.get_y() + bb.get_height() / 2, f"{v:.3f}".replace(".", ","), va="center", fontsize=12.5)
    ax.set_xlim(0, 1.1); ax.set_xlabel("success@10 (частка постів, для яких відповідне спростування є серед 10 результатів)")
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    save(fig, "fig1_12_claim_retrieval.png")


def coverage_from_matrix():
    m = json.load(open(os.path.join(OUT, "review_matrix.json"), encoding="utf-8"))
    rows = m["rows"]; sc = {"+": 1.0, "±": 0.5, "−": 0.0, "н/д": 0.0}
    res = []
    for name, ci in zip(m["coverage_names"][:9], range(2, 11)):
        vals = [sc[r[ci]] for r in rows if r[ci] != "н/з"]
        res.append((name, 100 * sum(vals) / len(vals)))
    l3 = [1.0 if "L3" in r[1] or "L1–L4" in r[1] else 0.0 for r in rows]
    res.append((m["coverage_names"][9], 100 * sum(l3) / len(l3)))
    return res


if __name__ == "__main__":
    for f in os.listdir(OUT):
        if f.startswith("fig1_") and f.endswith(".png"): os.remove(os.path.join(OUT, f))
    fig_levels(); counts, total = fig_corpus(); fig_unlp(); fig_leaderboard(); fig_llm_vs_ft(); fig_ooc(); fig_readiness(); fig_trace(); fig_taxonomy(); fig_factcheck(); fig_claim_retrieval()
    cov = coverage_from_matrix(); fig_coverage(cov); print("coverage:", [(c, round(v)) for c, v in cov])
    print("corpus:", total, counts)

"""Генерує .dot-схеми розділу 2 (спільний заголовок стилю). Запуск: python _make_dots.py (з цієї теки)."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
HDR = '''  graph [fontname="Times New Roman,", pad=0.15, dpi=300, nodesep=0.35, ranksep=0.45];
  node  [shape=box, style="rounded,filled", fontname="Times New Roman,", fontsize=15, color="#111111", penwidth=1.2,
         fontcolor="#111111", margin="0.14,0.07", fillcolor="#F2F2F0"];
  edge  [color="#111111", penwidth=1.1, arrowsize=0.8, fontname="Times New Roman,", fontsize=13];
'''

FIGS = {
"2_chapter_logic": ("Логіка розділу 2", '''
  graph [rankdir=TB, ranksep=0.3, nodesep=0.3];
  P [label="Проблема (розд. 1): середнє (1.5) успадковує похибку B(Z) з (1.2)", fillcolor="#FFE5E3"];
  S [label="2.1 Постановка: цільова θ джерела, сигнал (2.1), властивості Р1–Р4", fillcolor="#FFF7CC"];
  M [label="2.2 Модель спостереження x = θ + η + λ + ε (2.5)\\nТв. 2.1: сирий рейтинг = θ + склад подій + склад мов", fillcolor="#FFF7CC"];
  A [label="2.3 Обсяг → агрегація,\\nзгладжування, інтервал\\n(SQI, Р3)"];
  E [label="2.4 Подія → порівняння\\nз іншими джерелами,\\nмовний баланс (Р1)"];
  L [label="2.5 Мова → тест перекладу,\\n«тінь», донавчання\\nна перекладах (Р2)"];
  Q [label="2.6 Синтез: SQI-E (2.28) → вимоги до компонентів ФВ / НФВ", fillcolor="#FFD400"];
  C [label="2.7 Архітектура: гібридний конвеєр, вибір моделей, проєкт системи", fillcolor="#FFD400"];
  V [label="2.8 Перевірка: метрики, процедури, H1–H6 (Р1–Р4) → розд. 3–4", fillcolor="#E8F3FF"];
  P -> S -> M; M -> A; M -> E; M -> L; A -> Q; E -> Q; L -> Q; E -> L [style=dashed, label=" Тв. 2.4"]; Q -> C -> V;
  {rank=same; A; E; L}
'''),
"2_concept_pipeline": ("Концептуальна схема гібридного конвеєра", '''
  graph [rankdir=TB, ranksep=0.4];
  subgraph cluster_in { label="Вхідні потоки"; fontname="Times New Roman,"; fontsize=14; color="#8A8A85"; style=rounded;
    TG [label="Пости Telegram\\n(28 каналів, кожні 5 хв)", fillcolor="#E8F3FF"];
    WB [label="Статті онлайн-видань\\n(22 сайти)", fillcolor="#E8F3FF"];
    FK [label="Спростування\\nфактчекерів", fillcolor="#E8F3FF"]; }
  subgraph cluster_base { label="Базовий рівень: усі публікації"; fontname="Times New Roman,"; fontsize=14; color="#8A8A85"; style=rounded;
    T [label="Техніки (10)\\nGemma 2-2B + LoRA, Платт"];
    SP [label="Фрагменти\\nXLM-R-large"];
    IM [label="Фото: повтори\\nPDQ + OCR"];
    EV [label="Події\\ne5 + онлайн-кластеризація"];
    CM [label="Збіги зі спростуваннями\\ne5 + перехресний енкодер"]; }
  subgraph cluster_pol { label="Політична надбудова"; fontname="Times New Roman,"; fontsize=14; color="#8A8A85"; style=rounded;
    PL [label="Мішень і тон, наратив\\nXLM-R-large, 5 фолдів"]; }
  DB [label="База результатів\\n(таблиці модулів)", shape=cylinder, fillcolor="#FFF7CC"];
  Q [label="Оцінка джерела SQI-E:\\nподія + мова + інтервал", fillcolor="#FFD400"];
  APP [label="Застосунок: новина, джерело,\\nполітична аналітика", fillcolor="#FFD400"];
  TG -> T; TG -> SP; TG -> IM; TG -> EV; TG -> PL; WB -> T; WB -> EV; FK -> CM; TG -> CM;
  T -> DB; SP -> DB; IM -> DB; EV -> DB; CM -> DB; PL -> DB;
  DB -> Q -> APP; DB -> APP;
'''),
"2_sqi_e_flow": ("Обчислення SQI-E", '''
  graph [rankdir=TB, ranksep=0.32];
  A [label="Оцінки постів детектором\\nпісля корекції ярлика (k1)", fillcolor="#E8F3FF"];
  B [label="Кластеризація подій e\\n(e5, поріг 0,92, вікно 48 год)"];
  C [label="Очікуваний рівень події μ без власного джерела:\\nокремо для uk і ru, рівні ваги мов (2.21)", fillcolor="#FFF7CC"];
  D [label="Згладжування μ* до середнього корпусу m, k = 3 (2.18)", fillcolor="#FFF7CC"];
  E [label="Надлишкова маніпулятивність r = x − μ*;\\nx_adj = clip(m + r, 0, 1) (2.19)", fillcolor="#FFF7CC"];
  F [label="Ваги давності ω, τ = 30 діб (2.8)"];
  G [label="Бета-згладжування: n0 = σ²w / τ²b (2.12)"];
  H [label="SQI-E = 100 (1 − r̂) і 90 % інтервал (2.28), (2.14)", fillcolor="#FFD400"];
  A -> B -> C -> D -> E -> F -> G -> H;
'''),
"2_shadow": ("Механізм «тіні» мови: від базових частот до хибних спрацювань", '''
  graph [rankdir=LR];
  A [label=<Частки маніпулятивних<BR/>у даних UNLP 2025:<BR/>uk 61,9 %, ru 75,5 %>, fillcolor="#FFE5E3"];
  B [label=<Апріорні шанси:<BR/>uk 1,62, ru 3,09>, fillcolor="#FFE5E3"];
  C [label=<Зсув логіта для<BR/>однакового змісту:<BR/>ln(3,09/1,62) ≈ 0,64>, fillcolor="#FFF7CC"];
  D [label=<Нейтральний текст ru<BR/>частіше перетинає поріг>];
  E [label=<FPR нейтральних:<BR/>ru вищий за uk>, fillcolor="#FFD400"];
  A -> B -> C -> D -> E;
'''),
"2_augmentation": ("Корекція мовного ярлика і її перевірка", '''
  graph [rankdir=LR, ranksep=0.5];
  subgraph cluster_train { label="Навчання (лише навчальна частина фолду)"; fontname="Times New Roman,"; fontsize=14; color="#8A8A85"; style=rounded;
    D [label="Навчальні тексти D\\n(uk і ru, мітки)", fillcolor="#E8F3FF"];
    G [label="Переклад NLLB-200\\nuk→ru, ru→uk"];
    DP [label="D⁺ = D ∪ {(g(x), y)}", fillcolor="#FFF7CC"];
    M [label="Донавчання детектора\\n(ті самі гіперпараметри)", fillcolor="#FFD400"];
    D -> G -> DP; D -> DP; DP -> M; }
  subgraph cluster_test { label="Перевірка"; fontname="Times New Roman,"; fontsize=14; color="#8A8A85"; style=rounded;
    T1 [label="Закритий тест UNLP:\\nякість (оригінали)"];
    T2 [label="Тест перекладу M2M-100\\n(перекладач, якого\\nмодель не бачила)"];
    T3 [label="Природні пари uk/ru\\n(переклав редактор)"]; }
  M -> T1; M -> T2; M -> T3;
'''),
"2_hypotheses_tree": ("Від моделі через твердження до гіпотез і властивостей", '''
  graph [rankdir=LR, ranksep=0.5];
  M [label="Модель спостереження\\nx = θ + η + λ + ε (2.5)", fillcolor="#FFD400"];
  T1 [label="Тв. 2.1: сирий рейтинг\\nвключає склад подій і мов"];
  T3 [label="Тв. 2.3–2.4: поправка на подію\\nусуває η, але не власну λ"];
  T5 [label="Тв. 2.5–2.6: знак зсуву\\nпід перекладом, «тінь»"];
  T7 [label="Тв. 2.7: D⁺ прибирає\\nстимул до ярлика"];
  H1 [label="H1: тематика штрафує\\nсирий рейтинг", fillcolor="#E8F3FF"];
  H2 [label="H2: поправка на подію\\nпідвищує AUC", fillcolor="#E8F3FF"];
  H3 [label="H3: мовний ярлик\\nдетектора", fillcolor="#E8F3FF"];
  H4 [label="H4: донавчання на перекладах\\nзменшує ярлик", fillcolor="#E8F3FF"];
  H5 [label="H5: після поправок ефект мови\\n≈ 0, ефект групи > 0", fillcolor="#E8F3FF"];
  H6 [label="H6: вибірковість —\\nдодатковий сигнал", fillcolor="#E8F3FF"];
  M -> T1; M -> T3; M -> T5; M -> T7;
  T1 -> H1; T3 -> H2; T5 -> H3; T7 -> H4; T3 -> H5; T7 -> H5; T1 -> H6 [style=dashed];
  P1 [label="Р1: склад подій", fillcolor="#FFF7CC"]; P2 [label="Р2: мова", fillcolor="#FFF7CC"]; P4 [label="Р4: еталони", fillcolor="#FFF7CC"];
  H1 -> P1; H2 -> P1; H3 -> P2; H4 -> P2; H5 -> P2; H5 -> P4; H2 -> P4; H6 -> P4;
'''),
}

for name, (title, body) in FIGS.items():
    (HERE / f"{name}.dot").write_text(f"// Рисунок розділу 2 — {title}\ndigraph G {{\n{HDR}{body}}}\n", encoding="utf-8")
print("ok", len(FIGS))

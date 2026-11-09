"""Генерує .dot-схеми розділу 3 (спільний заголовок стилю). Запуск: python _make_dots.py (з цієї теки)."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
HDR = '''  graph [fontname="Times New Roman,", pad=0.15, dpi=300, nodesep=0.35, ranksep=0.45];
  node  [shape=box, style="rounded,filled", fontname="Times New Roman,", fontsize=15, color="#111111", penwidth=1.2,
         fontcolor="#111111", margin="0.14,0.07", fillcolor="#F2F2F0"];
  edge  [color="#111111", penwidth=1.1, arrowsize=0.8, fontname="Times New Roman,", fontsize=13];
'''

FIGS = {
"3_three_corpora": ("Три корпуси дослідження і зв'язки між ними", '''
  graph [rankdir=LR];
  TG [label="Telegram: 28 каналів\\n(15 ІМІ / 6 СБУ-РНБО / 7 без мітки)\\n≈ 95 тис. постів, 51 897 фото", fillcolor="#E8F3FF"];
  WB [label="Онлайн-видання: 22 сайти\\n(17 ІМІ / 3 без мітки / 2 санкційні)\\n84 456 статей", fillcolor="#E8F3FF"];
  FC [label="Фактчекери: StopFake, VoxCheck,\\nЦПД, Behind the News\\n13 251 матеріал", fillcolor="#E8F3FF"];
  UN [label="UNLP 2025: 9 557 постів\\n(навчання й тест детекторів)", fillcolor="#FFF7CC"];
  TG -> WB [label="спільні події,\\nграф поширення", dir=both];
  FC -> TG [label="збіги зі\\nспростуваннями"];
  FC -> WB [label="збіги зі\\nспростуваннями"];
  UN -> TG [label="моделі технік\\nі фрагментів", style=dashed];
'''),
"3_techniques_arch": ("Архітектура детектора технік", '''
  graph [rankdir=TB, ranksep=0.3];
  X [label="Текст поста\\n(до 512 токенів)", fillcolor="#E8F3FF"];
  G [label="Gemma 2-2B\\n(заморожені ваги W₀, bf16)"];
  L [label="Адаптери LoRA\\nW = W₀ + BA, r = 16, α = 32", fillcolor="#FFF7CC"];
  H [label="Пулінг і лінійна\\nголова на 10 технік"];
  S [label="Сигмоїда:\\n10 ймовірностей p"];
  P [label="Калібрування Платта\\nσ(a z + b) для кожної техніки", fillcolor="#FFF7CC"];
  T [label="Пороги за OOF\\nі сигнал k₁", fillcolor="#FFD400"];
  X -> G -> H -> S -> P -> T; L -> G [style=dashed, label="донавчання"];
'''),
"3_political_arch": ("Багатозадачна модель політичного шару", '''
  graph [rankdir=TB, ranksep=0.4];
  X [label="Текст поста", fillcolor="#E8F3FF"];
  E [label="XLM-R-large\\n(спільний енкодер)"];
  H1 [label="Політичність\\n(бінарна)", fillcolor="#FFF7CC"];
  H2 [label="Наративи N1–N10\\n(багатоміткова)", fillcolor="#FFF7CC"];
  H3 [label="10 акторів × {немає, T−, T0, T+}\\n(10 голів по 4 класи)", fillcolor="#FFF7CC"];
  M [label="Маска: поля, де мітки\\nненадійні, не входять у втрату"];
  A [label="Ансамбль 5 фолдів", fillcolor="#FFD400"];
  X -> E; E -> H1; E -> H2; E -> H3; M -> E [style=dashed]; H1 -> A; H2 -> A; H3 -> A;
'''),
"3_claim_matching": ("Конвеєр пошуку збігів публікацій зі спростуваннями", '''
  graph [rankdir=TB, ranksep=0.3];
  P [label="Публікація", fillcolor="#E8F3FF"];
  C [label="База тверджень\\nфактчекерів", fillcolor="#E8F3FF"];
  R [label="Пошук кандидатів:\\ne5, top-10,\\nвікно ± 60 днів"];
  F [label="Ознаки пари:\\nлексичний збіг, e5"];
  X [label="Перехресний енкодер\\nXLM-R-large", fillcolor="#FFF7CC"];
  D [label="Рішення: модель\\nабо правило", fillcolor="#FFD400"];
  S [label="Позиція: повторює /\\nспростовує (маркери)"];
  P -> R; C -> R; R -> F -> X -> D -> S;
'''),
}

for name, (title, body) in FIGS.items():
    (HERE / f"{name}.dot").write_text(f"// Рисунок розділу 3 — {title}\ndigraph G {{\n{HDR}{body}}}\n", encoding="utf-8")
print("ok", len(FIGS))

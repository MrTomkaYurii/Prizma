"""Генерує .dot-схеми розділу 1 (спільний заголовок стилю). Запуск: python _make_dots.py (з цієї теки)."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
HDR = '''  graph [fontname="Times New Roman,", pad=0.15, dpi=300, nodesep=0.35, ranksep=0.45];
  node  [shape=box, style="rounded,filled", fontname="Times New Roman,", fontsize=15, color="#111111", penwidth=1.2,
         fontcolor="#111111", margin="0.14,0.07", fillcolor="#F2F2F0"];
  edge  [color="#111111", penwidth=1.1, arrowsize=0.8, fontname="Times New Roman,", fontsize=13];
'''

FIGS = {
"1_structure": ("Структура аналізу: від проблеми до гіпотез", '''
  graph [rankdir=TB];
  A [label="1.1 Проблема: масштаб, середовище, межі ручного моніторингу", fillcolor="#FFE5E3"];
  B [label="1.2 Поняття й таксономії: що саме вимірюємо"];
  C [label="1.3 Вимірювання: валідність, рівні аналізу, вимоги В1–В8", fillcolor="#FFF7CC"];
  D [label="1.4 Детектори технік і фрагментів", fillcolor="#E8F3FF"];
  E [label="1.5 Україно- й російськомовний сегмент, Telegram", fillcolor="#E8F3FF"];
  F [label="1.6 Суміжні сигнали: зображення, спростування, поширення", fillcolor="#E8F3FF"];
  G [label="1.7 Оцінювання надійності джерел і агрегація", fillcolor="#E8F3FF"];
  H [label="1.8 Зміщення класифікаторів: ярлики, мова, калібрування", fillcolor="#E8F3FF"];
  I [label="1.9 Порівняльний аналіз і прогалина П1–П3", fillcolor="#FFF7CC"];
  J [label="1.10 Мета, задачі, гіпотези H1–H6", fillcolor="#FFD400"];
  A -> B -> C -> D -> E -> F -> G -> H -> I -> J;
'''),
"1_telegram_ecosystem": ("Екосистема новин у Telegram: типи джерел і потоки", '''
  graph [rankdir=LR];
  subgraph cluster_src { label="Першоджерела"; fontname="Times New Roman,"; fontsize=14; color="#8A8A85"; style=rounded;
    OF [label="Офіційні канали\\n(органи влади, ЗСУ)", fillcolor="#E8F3FF"];
    MD [label="Канали редакцій\\n(медіа з білого списку ІМІ)", fillcolor="#E8F3FF"];
    WS [label="Сайти онлайн-видань", fillcolor="#E8F3FF"]; }
  AG [label="Агрегатори новин\\n(без власних редакцій)"];
  AN [label="Анонімні канали\\n(авторські, «інсайдерські»)", fillcolor="#FFE5E3"];
  RU [label="Канали з переліків СБУ/РНБО\\nі ресурси РФ", fillcolor="#FFE5E3"];
  FC [label="Фактчекери\\n(StopFake, VoxCheck та ін.)", fillcolor="#FFF7CC"];
  AU [label="Аудиторія:\\nчитання, пересилання", fillcolor="#FFD400"];
  OF -> AG; MD -> AG; WS -> MD [style=dashed, label="анонс"];
  AG -> AU; AN -> AU; RU -> AU; MD -> AU;
  RU -> AN [label="передрук,\\nпереклад", color="#FF3B30", fontcolor="#FF3B30"];
  AN -> AG [label="пересилання"];
  AU -> FC [label="сигнали"]; FC -> AU [label="спростування", style=dashed];
'''),
"1_measurement_chain": ("Ланцюг вимірювання маніпулятивності джерела і джерела похибки", '''
  graph [rankdir=TB, ranksep=0.3, nodesep=0.6];
  K [label="Конструкт:\\nманіпулятивність", fillcolor="#FFD400"];
  O [label="Операціоналізація:\\nтаксономія технік"];
  A [label="Розмітка\\n(еталон / мовна модель)"];
  M [label="Модель-детектор"];
  P [label="Оцінка публікації"];
  S [label="Рейтинг джерела", fillcolor="#FFD400"];
  K -> O -> A -> M -> P -> S;
  e1 [shape=note, fillcolor="#FFE5E3", fontsize=13, label="В1: неповнота\\nтаксономії"];
  e2 [shape=note, fillcolor="#FFE5E3", fontsize=13, label="В2: незгода\\nрозмітників"];
  e3 [shape=note, fillcolor="#FFE5E3", fontsize=13, label="В3: ярлики\\n(мова, джерело)"];
  e4 [shape=note, fillcolor="#FFE5E3", fontsize=13, label="В8: непояснені\\nрішення"];
  e5 [shape=note, fillcolor="#FFE5E3", fontsize=13, label="В4–В6: склад подій,\\nобсяг, еталони"];
  e1 -> O [style=dashed, arrowhead=none]; e2 -> A [style=dashed, arrowhead=none];
  e3 -> M [style=dashed, arrowhead=none]; e4 -> P [style=dashed, arrowhead=none];
  e5 -> S [style=dashed, arrowhead=none];
  {rank=same; O; e1} {rank=same; A; e2} {rank=same; M; e3} {rank=same; P; e4} {rank=same; S; e5}
'''),
"1_rating_mixture": ("Сирий рейтинг джерела як суміш чотирьох складових", '''
  graph [rankdir=LR];
  B [label="Поведінка джерела\\n(цільова величина)", fillcolor="#FFD400"];
  E [label="Склад подій\\n(тематика висвітлення)", fillcolor="#E8F3FF"];
  L [label="Склад мов\\n(мовний ярлик детектора)", fillcolor="#FFE5E3"];
  N [label="Обсяг даних\\n(випадкова похибка)"];
  X [label="Оцінки публікацій\\nдетектором"];
  R [label="Сирий рейтинг:\\nсереднє за джерелом", fillcolor="#FFF7CC"];
  B -> X; E -> X; L -> X; N -> X; X -> R;
'''),
"1_shortcut_mechanism": ("Механізм мовного ярлика (частки — Kyslyi et al., 2025, табл. 1)", '''
  graph [rankdir=TB, nodesep=0.6, ranksep=0.4];
  D [label=<Навчальні дані UNLP 2025:<BR/>маніпулятивних uk 61,9 %, ru 75,5 %>, fillcolor="#FFE5E3"];
  C [label=<Кореляція<BR/>мова ~ мітка>, fillcolor="#FFE5E3"];
  F [label=<Детектор засвоює<BR/>мову як ознаку>];
  N [label=<Нейтральний текст<BR/>російською>, fillcolor="#E8F3FF"];
  P [label=<Завищена ймовірність<BR/>маніпуляції>, fillcolor="#FFE5E3"];
  S [label=<Нижчий рейтинг<BR/>російськомовних джерел>, fillcolor="#FFD400"];
  T [label=<Тест із тим самим розподілом<BR/>ярлика не виявляє>, shape=note, fillcolor="#FFF7CC", fontsize=13];
  D -> C -> F -> P -> S; N -> P;
  T -> F [style=dashed, arrowhead=none];
  {rank=same; F; T} {rank=same; P; N}
'''),
}

TABLES = {
"1_concepts_axes": ("Дві осі: істинність твердження і спосіб подачі", '''<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="10" COLOR="#111111">
  <TR><TD BORDER="0"></TD><TD BORDER="0"><B>Нейтральна подача</B></TD><TD BORDER="0"><B>Маніпулятивна подача</B><BR/>(техніки впливу)</TD></TR>
  <TR><TD BORDER="0"><B>Твердження</B><BR/><B>істинні</B></TD><TD BGCOLOR="#E8F3FF">Якісна журналістика</TD>
      <TD BGCOLOR="#FFF7CC">Маніпуляція правдивими фактами:<BR/>навантажена лексика, вибірковість,<BR/>апеляція до страху</TD></TR>
  <TR><TD BORDER="0"><B>Твердження</B><BR/><B>хибні</B></TD><TD BGCOLOR="#F2F2F0">Місінформація<BR/>(помилка без наміру)</TD>
      <TD BGCOLOR="#FFE5E3">Дезінформація, пропаганда,<BR/>інциденти FIMI</TD></TR>
  <TR><TD BORDER="0"></TD><TD BORDER="0" COLSPAN="2"><I>Вісь подачі вимірюють детектори технік; вісь істинності — фактчекінг</I></TD></TR>
  </TABLE>>'''),
"1_positioning": ("Позиціонування робіт: рівень аналізу і контроль конфаундерів (якісна схема за табл. 1.12)", '''<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="8" COLOR="#111111">
  <TR><TD BORDER="0"></TD><TD BORDER="0"><B>Рівень публікації</B></TD><TD BORDER="0"><B>Рівень джерела</B></TD></TR>
  <TR><TD BORDER="0"><B>Контроль події</B><BR/><B>і / або мови</B></TD>
      <TD BGCOLOR="#E8F3FF">Контрфактична аугментація (Kaushik, 2020);<BR/>парування статей на одну подію<BR/>(Mor-Lan, 2025)</TD>
      <TD BGCOLOR="#FFD400"><B>ПРИЗМА:</B> поправка на подію й мову,<BR/>тест перекладу, інтервали</TD></TR>
  <TR><TD BORDER="0"><B>Без контролю</B><BR/><B>конфаундерів</B></TD>
      <TD BGCOLOR="#F2F2F0">SemEval-2020 T11, SemEval-2023 T3,<BR/>UNLP 2025; LLM-детектори технік</TD>
      <TD BGCOLOR="#F2F2F0">Профілювання медіа (Baly, 2018, 2020);<BR/>LLM-рейтинги доменів (Yang, 2025)</TD></TR>
  </TABLE>>'''),
}

for name, (title, body) in FIGS.items():
    (HERE / f"{name}.dot").write_text(f"// Рисунок розділу 1 — {title}\ndigraph G {{\n{HDR}{body}}}\n", encoding="utf-8")
for name, (title, table) in TABLES.items():
    (HERE / f"{name}.dot").write_text(
        f'// Рисунок розділу 1 — {title}\ndigraph G {{\n  graph [fontname="Times New Roman,", pad=0.15, dpi=300];\n'
        f'  node [shape=plaintext, fontname="Times New Roman,", fontsize=14, fontcolor="#111111"];\n  T [label={table}];\n}}\n',
        encoding="utf-8")
print("ok", len(FIGS) + len(TABLES))

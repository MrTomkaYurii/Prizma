# Пояснювальна записка магістерської роботи «ПРИЗМА»

**Тема (робоча):** «Розроблення гібридного нейромережевого конвеєра для оцінювання надійності новинних джерел за
ознаками політичних маніпуляцій». Структура й оформлення — за `plan/00_INDEX.md` (вимоги закладу не враховуємо). Оформлення: ДСТУ 8302:2015, TNR 14, інтервал 1,5,
поля 30/15/20/20 мм.

**Порядок (рішення автора 02.11.2026):** спершу пишемо записку, потім на її основі розгортаємо монографію (`monograph/`).
Старі тексти записки (жовтень 2026) видалено, вони лишилися в історії git (до коміту `60e9723`).

## Що де лежить
| Тека / файл | Що всередині |
|---|---|
| [`plan/00_INDEX.md`](plan/00_INDEX.md) | ⭐ **почати звідси**: наскрізна логіка, карта розділів 1–4, стандарт подачі, правила доказовості, рубрика самоперевірки; детальні плани-ТЗ розділів — `plan/01…04_*.md` (складаються перед написанням розділу) |
| [`STATUS.md`](STATUS.md) | черга робіт і журнал |
| `text/` | текст записки в Markdown: `intro/`, `ch1/` … `ch4/`, `conclusions/`, `appendices/` (один підрозділ — один файл; порядок — за назвою; поруч — `_numbers.yaml` для звірки чисел) |
| [`build/`](build/) | збирання .docx (pandoc + python-docx), список джерел `sources.yaml` (ДСТУ 8302:2015), стилі Word, PlantUML, перевірка тексту |
| [`figures/`](figures/README.md) | рисунки: код у `src/chN/` (Graphviz / PlantUML / matplotlib), PNG+SVG у `chN/`; стиль і палітра — `src/_palette.md`; старі рисунки — `_old/` |
| [`literature/`](literature/) | протокол пошуку (`PROTOCOL.md`), реєстр перевірених джерел (`registry.md`), журнал пошуку; `pdf/` — статті (не в git) |
| [`glossary.md`](glossary.md) | терміни й скорочення (основа «Переліку умовних позначень») |
| `docx/` | зібрані документи (результат) |
| [`notes/`](notes/00_README.md) | робочі нотатки: ⭐ **ядро роботи** `05_core_contribution.md`, журнал досліджень, прогалини |
| [`reviews/`](reviews/README.md) | внутрішні рецензії та відповіді на них |
| `concept/` | концепція системи (.docx) |

## Команди (Python — `C:\prizma\.venv\Scripts\python.exe`, з кореня репозиторію)
```
python thesis/build/check_text.py            # перевірка: джерела, нумерація, рисунки, «експерти», числа зі звітами
python thesis/build/render_figures.py ch2    # перемалювати рисунки розділу 2
python thesis/build/build_docx.py ch2        # один розділ → thesis/docx/ch2.docx (номери джерел — наскрізні)
python thesis/build/build_docx.py all        # уся записка → thesis/docx/Записка.docx
python thesis/build/render_preview.py thesis/docx/ch2.docx   # PDF і сітки сторінок для перегляду
```
Потрібні: Pandoc, Graphviz, Java 21 (PlantUML), LibreOffice (перегляд). Стилі Word — `build/styles/prizma_reference.docx`
(змінили стиль у Word → зберегли → перезібрали; `make_reference.py` повертає початкові стилі).

## Скіли Claude Code для тексту (`.claude/skills/`)
`thesis-section` — написати підрозділ · `thesis-sources` — знайти й перевірити джерела · `thesis-figures` — рисунки ·
`thesis-build` — перевірити й зібрати документ.

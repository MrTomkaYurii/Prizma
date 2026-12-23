# Презентація v2 (SQI-L, спрощена, 07.12.2026)

Структура та сама, що в `../build_deck.py`, але на кожному слайді один рисунок і мінімум тексту. Угорі є посилання
на підрозділ і сторінку записки SQI-L, праворуч смужка «Індекс» (SQI → корекція мови → поправка на подію → SQI-L).
Нотатки доповідача беруться з `../DOPOVID_SQI-L.md` за старою нумерацією слайдів.

| Файл | Призначення |
|---|---|
| `figs_v2.py` | нові рисунки → `img/` (числа зі звітів `reports/m3_sqi_e/review_checks_v1`, `sqil_channels_v2`) |
| `build_deck_v2.py` | слайди → `slides/*.html`, `deck.json` (компоненти й джерела з `../build_deck.py`) |
| `check.py` | автоперевірка верстки (виходи за край, наїзд на «Результат», література) |
| `export_html.py` | → `diploma/final/2_Презентація_SQI-L_<дата>.html` |
| `export_pptx.py` | → PPTX (шлях передається аргументом; мова тексту uk-UA) |
| `DOPOVID_v2.md` | коротка доповідь по слайдах (говорити); вона ж — нотатки доповідача |
| `DOPOVID_v2_full.md` | розширена доповідь (вчити): що на слайді, пояснення, терміни, запитання |
| `build_dopovid_v2.py` | обидві доповіді → `diploma/final/2_Доповідь_SQI-L_<дата>*.docx` |

```powershell
C:\Prizma\.venv\Scripts\python.exe diploma/src/presentation/v2/figs_v2.py
C:\Prizma\.venv\Scripts\python.exe diploma/src/presentation/v2/build_deck_v2.py
C:\Prizma\.venv\Scripts\python.exe diploma/src/presentation/v2/export_html.py
C:\Prizma\.venv\Scripts\python.exe diploma/src/presentation/v2/export_pptx.py diploma/final/2_Презентація_SQI-L_2026-12-07.pptx
```

## Верстка (07.12.2026)
Каркас слайда — CSS-сітка (`slide()` у `build_deck_v2.py`): етапи+бейдж / тема+індекс / заголовок / питання / тіло (1fr) / «Результат» / література. Вміст тіла — flex/grid-комірки (`cols`, `pic`, `big`, `item`, `flow`, `board`), без абсолютних координат; перевірка — `check.py` (переповнення комірок, низ літератури, розмір рисунків).

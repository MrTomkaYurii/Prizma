# Презентація та доповідь до захисту «ПРИЗМА»

| Файл | Призначення |
|---|---|
| `DOPOVID.md` | Вихідний текст усної доповіді та пам'ятки для відповідей на запитання за слайдами |
| `build_dopovid_docx.py` | Збирає чистий Word-документ → `diploma/final/4_Доповідь.docx` (копія — `diploma/final/_history/`) |
| `slides_list.md` | Перелік 31 основного слайда (автоматично підтягується у п. 5 бланка завдання) |
| `build_deck.py` | Генератор 36 слайдів 1920×1080 (`slides/*.html`, 31 основний + 5 запасних) |
| `render_check.py` | Автоперевірка верстки слайдів у браузері |
| `export_pptx.py` | Експорт у PowerPoint → `diploma/final/3_Презентація.pptx` (копія — `diploma/final/_history/`) |
| `export_html.py` | Автономна HTML-версія в один файл → `diploma/final/_history/Презентація.html` |

## Команди (з кореня репозиторію)
```powershell
C:\Prizma\.venv\Scripts\python.exe diploma/src/presentation/build_dopovid_docx.py
C:\Prizma\.venv\Scripts\python.exe diploma/src/presentation/build_deck.py
C:\Prizma\.venv\Scripts\python.exe diploma/src/presentation/export_pptx.py
```

## v2 (07.12.2026)
Спрощена презентація SQI-L (один рисунок на слайд, посилання на сторінки записки) — `v2/README.md`.

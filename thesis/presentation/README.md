# Презентація та доповідь до захисту «ПРИЗМА»

| Файл | Призначення |
|---|---|
| `DOPOVID.md` | Вихідний текст усної доповіді та пам'ятки для відповідей на запитання за слайдами |
| `build_dopovid_docx.py` | Збирає чистий Word-документ → `thesis/docx/Доповідь.docx` та `ДИПЛОМ/4_Доповідь.docx` |
| `slides_list.md` | Перелік 31 основного слайда (автоматично підтягується у п. 5 бланка завдання) |
| `build_deck.py` | Генератор 36 слайдів 1920×1080 (`slides/*.html`, 31 основний + 5 запасних) |
| `render_check.py` | Автоперевірка верстки слайдів у браузері |
| `export_pptx.py` | Експорт у PowerPoint → `thesis/docx/Презентація.pptx` та `ДИПЛОМ/3_Презентація.pptx` |
| `export_html.py` | Автономна HTML-версія в один файл → `thesis/docx/Презентація.html` |

## Команди (з кореня репозиторію)
```powershell
C:\prizma\.venv\Scripts\python.exe thesis/presentation/build_dopovid_docx.py
C:\prizma\.venv\Scripts\python.exe thesis/presentation/build_deck.py
C:\prizma\.venv\Scripts\python.exe thesis/presentation/export_pptx.py
```

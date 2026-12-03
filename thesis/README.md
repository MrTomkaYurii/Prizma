# Дипломна робота, презентація, доповідь та публікації «ПРИЗМА»

Усі наукові й текстові матеріали зібрані в цій теці **в єдиній фінальній версії** (без дублювання старих версій). Готові вихідні файли автоматично оновлюються в `thesis/docx/` і копіюються в кореневу папку `ДИПЛОМ/`.

## Де що лежить
| Тека / файл | Що всередині |
|---|---|
| `text/` | **Текст пояснювальної записки** в Markdown (`front/`, `intro/`, `ch1/`…`ch4/`, `conclusions/`, `appendices/` + звірка чисел `_numbers.yaml`) |
| `meta.yaml`, `tools/` | Реквізити роботи (`meta.yaml`), генератор титульного аркуша й бланка завдання (`tools/title_task.py`, шаблон `tools/zrazok_kafedry.docx`) |
| [`presentation/`](presentation/README.md) | **Презентація та доповідь до захисту**: генератор слайдів `build_deck.py`, вихідний текст доповіді `DOPOVID.md`, збирач Word-доповіді `build_dopovid_docx.py`, експорт у PowerPoint `export_pptx.py` |
| [`publications/`](publications/) | **Публікації конференцій**: [`pikt2026/`](publications/pikt2026/README.md) (ПІКТ-2026, Чернівці) та [`isu2026/`](publications/isu2026/README.md) (ISU 2026, Лісабон) |
| `docx/` | **Готові зібрані файли**: `Записка.docx`, `Доповідь.docx`, `Презентація.pptx`, `Презентація.html` |
| [`build/`](build/) | Збирач `.docx` (`build_docx.py`), автоперевірка тексту й чисел зі звітами (`check_text.py`), бібліографія ДСТУ 8302:2015 (`sources.yaml`), стилі Word (`styles/`) |
| `figures/` | Рисунки записки (`acad/`), слайдів (`slides/`), скани публікацій (`publications/`) та код генерації (`src/figs.py`) |
| [`literature/`](literature/) | Протокол огляду та реєстр джерел (`registry.md`) |
| [`notes/`](notes/00_README.md) | Робочі нотатки дослідження (зокрема [`05_core_contribution.md`](notes/05_core_contribution.md)) та [`glossary.md`](glossary.md) |

*(Історичні чернетки та заготовки під майбутню монографію винесені в кореневий архів `../_archive/`).*

## Команди збирання (з кореня репозиторію)

### Пояснювальна записка
```powershell
C:\prizma\.venv\Scripts\python.exe thesis/tools/title_task.py           # оновити титул і бланк завдання з meta.yaml
C:\prizma\.venv\Scripts\python.exe thesis/build/check_text.py           # перевірити текст, джерела, нумерацію й числа зі звітами
C:\prizma\.venv\Scripts\python.exe thesis/build/build_docx.py all       # зібрати thesis/docx/Записка.docx (+ копія в ДИПЛОМ/1_Записка.docx)
```

### Доповідь та презентація
```powershell
C:\prizma\.venv\Scripts\python.exe thesis/presentation/build_dopovid_docx.py  # зібрати Доповідь.docx (+ копія в ДИПЛОМ/2_Доповідь.docx)
C:\prizma\.venv\Scripts\python.exe thesis/presentation/build_deck.py          # перегенерувати слайди
C:\prizma\.venv\Scripts\python.exe thesis/presentation/export_pptx.py         # експорт у Презентація.pptx (+ копія в ДИПЛОМ/2_Презентація.pptx)
```

### Скорочена версія записки (до норми МВ)
Текст – `text_short/` (копія `text/` з перенесенням другорядного в додатки Ж–К, план – `notes/08_plan_skorochennya.md`).
```powershell
C:\prizma\.venv\Scripts\python.exe thesis/build/check_text.py --short
C:\prizma\.venv\Scripts\python.exe thesis/build/build_docx.py all --short     # thesis/docx/Записка_скорочена.docx (+ ДИПЛОМ/1_Записка_скорочена.docx)
C:\prizma\.venv\Scripts\python.exe thesis/build/content_snapshot.py           # звірка повної й скороченої: нічого не загублено
```

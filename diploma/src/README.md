# Дипломна робота «ПРИЗМА»: записка, презентація, доповідь, публікації

**Стан на 08.12.2026.** Записку веде автор у Word: `diploma/final/1_Записка_SQI-L_<дата>.docx`. Усе, що йде на захист,
лежить у кореневій теці `diploma/final/` (опис у `diploma/final/ПРОЧИТАЙ.md`); **усі Word- і PowerPoint-файли — лише там**, скрипти пишуть одразу в `diploma/final/`, старі копії — у `diploma/final/_history/`. Ця тека містить скрипти, що збирають ці файли, а
також рисунки, джерела, публікації й нотатки. Старі тексти в Markdown (v3, SQI-L) перенесено в
`../_archive/thesis_v3_md_2026-12/`; джерела v3 є і в git (мітка `thesis-v3-2026-12-03`).

## Де що лежить
| Тека / файл | Що всередині |
|---|---|
| [`build/word_versions/`](build/word_versions/README.md) | ⭐ **збирання записки з Word автора**: версії для друку (сірі рисунки) й електронна (кольорові), зміст за PDF, обсяг, таблиці й рисунки без порожніх місць, версія для антиплагіату |
| [`presentation/v2/`](presentation/v2/README.md) | ⭐ **презентація SQI-L** (28 слайдів) і доповідь до неї (коротка й розширена) |
| `presentation/explainer/` + `presentation/build_explainer.py` | **пояснення проєкту з нуля** (36 с.): дані, моделі M1–M5, мовне зміщення, індекс, гіпотези, запитання на захисті |
| [`presentation/`](presentation/README.md) | перша презентація (v1): її компоненти (`build_deck.py`) і перелік слайдів (`slides_list.md`) використовують v2 і бланк завдання |
| `meta.yaml`, `tools/` | реквізити роботи; титул і завдання (`title_task.py`), картка для репозиторію (`repo_card.py`), шаблон кафедри |
| [`figures/`](figures/README.md) | рисунки записки: код `src/`, вихід `acad/`, для друку `acad_gray/`, для електронної версії `acad_color/` |
| [`publications/`](publications/) | код збирання публікацій (документи — у `diploma/final/4_Публікації/`): [`pikt2026/`](publications/pikt2026/README.md) (ПІКТ-2026, Чернівці), [`isu2026/`](publications/isu2026/README.md) (ISU 2026, Лісабон) |
| `build/` | перелік джерел за ДСТУ 8302:2015 (`sources.yaml`), стилі Word (`styles/`); `build_docx.py` і `check_text.py` — збирач записки v3 з Markdown (заморожено, тексти v3 в архіві; не запускати) |
| [`literature/`](literature/) | протокол огляду, реєстр джерел і журнал пошуку; самі статті (PDF і текст) — у `diploma/final/12_Література/` |
| [`notes/`](notes/00_README.md) | нотатки дослідження, зокрема [`05_core_contribution.md`](notes/05_core_contribution.md) (ядро роботи), і [`glossary.md`](glossary.md) |

## Команди (з кореня репозиторію)
```powershell
# записка: версії для друку й репозиторію з Word автора (сам Word автора не змінюється)
C:\prizma\.venv\Scripts\python.exe diploma/src/build/word_versions/make_versions.py diploma/final/1_Записка_SQI-L_2026-12-08.docx diploma/final --pptx diploma/final/3_Презентація_SQI-L_2026-12-07.pptx
# версія для антиплагіату (з електронної)
C:\prizma\.venv\Scripts\python.exe diploma/src/build/word_versions/antiplagiat.py diploma/final/1_Записка_SQI-L_2026-12-08_електронна_кольорові.docx diploma/final/2_KRM_SNmd-61_Tomka.Yu.Ya._antiplagiat.docx
# пояснення проєкту → diploma/final/4_Пояснення_ПРИЗМА_розширене_<дата>.docx
C:\prizma\.venv\Scripts\python.exe diploma/src/presentation/build_explainer.py
# презентація й доповідь SQI-L — див. presentation/v2/README.md
```

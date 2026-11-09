# ПРИЗМА — оцінювання надійності новинних джерел за ознаками політичних маніпуляцій

**Тема диплома (ТНТУ ім. І. Пулюя):** *Розроблення гібридного нейромережевого конвеєра для оцінювання надійності
новинних джерел за ознаками політичних маніпуляцій* · [концепція застосунку](docs/тема_диплому/README.md)

Україномовні й російськомовні Telegram-канали: власні моделі знаходять техніки маніпуляції в постах, а індекс
**SQI-E** оцінює надійність каналу **з поправкою на подію та мову** — ядро роботи
([коротко](research/core/README.md) · [повністю](thesis/notes/05_core_contribution.md)).

## З чого почати
| Хочу… | Куди дивитись |
|---|---|
| зрозуміти, що зроблено і в якому порядку | [`research/README.md`](research/README.md) — карта всіх кроків зі статусом |
| побачити ядро роботи і головні цифри | [`research/core/README.md`](research/core/README.md) |
| текст диплома, рисунки, стан розділів | [`thesis/README.md`](thesis/README.md) |
| що вийшло за останню ніч | [`reports/automation/LATEST.md`](reports/automation/) |
| встановити й запустити (покроково, для початківців) | [`docs/guides/`](docs/guides/README.md) |
| ноутбуки з поясненнями | [`notebooks/`](notebooks/) + [`docs/notebooks/`](docs/notebooks/README.md) |

## Структура репозиторію
| Тека | Що всередині |
|---|---|
| [`research/`](research/) | **кроки дослідження**: тека на кожен крок (скрипти + README: мета, команди, результати, висновок) і нічний конвеєр `_automation/` |
| [`src/prizma/`](src/prizma/) | бібліотека Python, спільна для всіх кроків (дані, моделі, індекс, події, переклад) |
| [`reports/`](reports/README.md) | метрики, логіти, таблиці кожного запуску (у git) |
| [`notebooks/`](notebooks/) | Jupyter-ноутбуки з поясненнями — по одному на модуль |
| [`thesis/`](thesis/README.md) | пояснювальна записка (пишеться першою): план, текст у Markdown, збирання .docx, рисунки з кодом, література, нотатки |
| [`monograph/`](monograph/README.md) | монографія — розширення записки (uk, потім en): плани-ТЗ розділів |
| [`publications/`](publications/pikt2026/README.md) | публікації й конференції: `pikt2026/` — тези ПІКТ-2026 |
| [`docs/`](docs/) | інструкції для початківців, пояснення до ноутбуків, тема й концепція застосунку |
| [`configs/`](configs/README.md) | реєстр каналів, кодова книга розмітки, мітки пілоту |
| [`app/`](app/) | застосунок .NET 10 (Blazor Server + MudBlazor), поки на чернеткових даних |

Датасети, ваги моделей і кеш **не зберігаються в репозиторії** — вони в `PRIZMA_HOME` (за замовчуванням
`C:\prizma`: `.venv`, `data/`, `models/`, `cache/`). Шлях задається у `.env` (див. `.env.example`).

## Головні результати (15.10.2026)
| Що | Результат |
|---|---|
| Детектор технік (Gemma 2-2B + LoRA) | macro-F1 Private 0,468 (≈ 3-тє місце UNLP 2025); ансамбль 0,475 |
| Підсвітка фраз (XLM-R) | char-F1 Private 0,624 |
| Корпус | 28 каналів, ≈ 95 тис. постів, 51 897 фото (PDQ, OCR) |
| Мовний ярлик детектора (H3) | той самий зміст російською оцінюється вище: uk→ru +0,096, ru→uk −0,070 |
| Донавчання на перекладах (H4) | розрив хибних спрацювань ru−uk 24,4 → 7,4 п. п. без значущої втрати якості |
| Індекс SQI-E | AUC (білий список ІМІ vs переліки СБУ/РНБО) 0,929 → 0,952; ефект мови 0,131 → 0,048 |

## Встановлення (коротко)
Детально — [`docs/guides/`](docs/guides/README.md) (01 програми → 02 проєкт).
```powershell
python -m venv C:\prizma\.venv
C:\prizma\.venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128   # RTX 50-ї серії
pip install -e ".[nn,notebook,collect,images]"
python -m ipykernel install --user --name prizma --display-name "Python (prizma)"
copy .env.example .env
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"   # True NVIDIA GeForce RTX 5070
```
Скрипти запускаються з кореня репозиторію: `python research/<крок>/<скрипт>.py` (команди — у README кожного кроку).

## Дані та ліцензії
* UNLP 2025 Shared Task — CC BY-NC-SA 4.0 (лише некомерційне використання).
* Статті з `thesis/literature/pdf` не публікуються (авторське право); перелік — у реєстрі джерел.
* Ключі Telegram і сесія — лише локально (`.env`, `C:\prizma\secrets`), у git не потрапляють.

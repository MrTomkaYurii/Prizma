# ПРИЗМА — інтегральне оцінювання якості новинних джерел

**Тема диплома:** *Розроблення гібридного нейромережевого конвеєра для оцінювання надійності новинних джерел за ознаками політичних маніпуляцій* · [концепція застосунку](docs/тема_диплому/README.md)

Дипломне дослідження (ТНТУ ім. І. Пулюя): виявлення ознак політичних маніпуляцій у новинних потоках
(Telegram-канали, онлайн-видання) на основі мультимодального аналізу та інтегральна оцінка якості джерел
з орієнтацією на україномовний сегмент.

> 📘 **Покрокові інструкції для початківців** (встановлення, навчання, збір, розмітка, Git): [`docs/guides/`](docs/guides/README.md) · пояснення до кожного ноутбука: [`docs/notebooks/`](docs/notebooks/README.md)

## Структура репозиторію

| Папка | Що всередині |
|---|---|
| `thesis/` | тексти диплома (.docx), робочі нотатки, рисунки, генератор документів |
| `src/prizma/` | код системи (пакет Python), спільний для всіх модулів |
| `notebooks/` | Jupyter-ноутбуки з поясненнями — по одному на модуль |
| `research/` | **кроки дослідження**: тека на кожен крок (скрипти + README: мета, команди, результати, висновок); карта — `research/README.md` |
| `reports/` | метрики та графіки (невеликі файли, зберігаються в git) |
| `docs/guides/` | покрокові інструкції «для чайника» |
| `docs/notebooks/` | пояснення до ноутбуків: мета, логіка кожного кроку, результати |

Датасети, ваги моделей і кеш **не зберігаються в репозиторії** — вони лежать у папці `PRIZMA_HOME`
(за замовчуванням `C:\prizma`, поза OneDrive). Шлях задається у файлі `.env` (див. `.env.example`).

## Стан модулів

| № | Модуль | Ноутбук | Результат |
|---|---|---|---|
| 1 | Техніки маніпуляції в тексті (UNLP 2025) | `notebooks/01_text_techniques.ipynb` | TF-IDF + LR: macro-F1 = 0,402 (Private); XLM-R — очікує навчання на GPU |
| 3 | Індекс якості джерела SQI | `notebooks/03_source_index.ipynb` | AUC 0,93; за однакової мови ефект групи +0,15 [0,04; 0,29]; 3 уточнення методу |
| 4 | Зображення: PDQ, OCR, SigLIP 2 | `notebooks/04_images.ipynb` | 537 зображень; 52 % з текстом; 69 міжканальних повторів; OCR → вхід моделі технік |
| 2 | Збір постів з Telegram, реєстр джерел | `notebooks/02_telegram_collection.ipynb` | 28 каналів; пробна вибірка 1 365 постів; AUC каналів 0,94 (з мовним зсувом +0,13) |
| 5 | Політична релевантність і наративи N1–N10 | `notebooks/05_narratives.ipynb` | пілот 308 постів (розмітник claude); наративи в 59 % політичних постів каналів з переліків, 0 % у ІМІ; панель LLM і перевірка автора — очікують |

## Встановлення на десктопі з RTX 5070 (покроково)

1. Встановіть **Git** (https://git-scm.com) і **Python 3.12 або 3.13** (https://python.org, поставте галочку «Add to PATH»).
2. Оновіть драйвер NVIDIA до останньої версії.
3. Скопіюйте репозиторій (або папку «Диплом») на диск.
4. Відкрийте термінал (PowerShell) у папці репозиторію і виконайте:

```powershell
python -m venv C:\prizma\.venv
C:\prizma\.venv\Scripts\activate
python -m pip install --upgrade pip
# PyTorch з підтримкою CUDA 12.8 (обов'язково для відеокарт RTX 50-ї серії):
pip install torch --index-url https://download.pytorch.org/whl/cu128
pip install -e ".[nn,notebook,collect,images]"
python -m ipykernel install --user --name prizma --display-name "Python (prizma)"
copy .env.example .env
```

5. Перевірка відеокарти:

```powershell
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

Має вивести `True NVIDIA GeForce RTX 5070`.

## Запуск модуля 1

Навчання XLM-R-large (5 фолдів, орієнтовно 1,5–2 год):

```powershell
python research/01_techniques/train_text_techniques.py --model xlm-roberta-large --run xlmr_large_v1
```

Потім відкрийте ноутбук `notebooks/01_text_techniques.ipynb` (ядро «Python (prizma)») і виконайте всі клітинки:
розділ 9 автоматично підхопить результати XLM-R.

Швидка перевірка, що все працює (на процесорі, ~1 хв): `python research/01_techniques/train_text_techniques.py --smoke`

## Запуск модуля 5 (розмітка наративів)

На ПК з GPU встановіть [Ollama](https://ollama.com), завантажте моделі та запустіть розмітку тієї ж пілотної вибірки
(повторний запуск продовжує з місця зупинки):

```powershell
ollama pull qwen3:14b
python research/06_narratives/annotate_llm.py --annotator qwen3 --model qwen3:14b
```

Аналогічно для MamayLM (`--annotator mamaylm --model <назва моделі в Ollama>`).
Сліпа перевірка автора: файл `C:\prizma\data\annotation\author_check_v1.xlsx` (200 постів без назв каналів).
У стовпці `relevant` поставте 0 або 1, у стовпцях N1–N10 — 1, якщо пост просуває наратив. Потім:

```powershell
python -m prizma.annotate.author_form import
```

Після цього перезапустіть ноутбук 05: розділ 9 обчислить α Кріппендорфа між усіма розмітниками.

## Запуск модуля 2 (збір з Telegram)

1. Ключі: https://my.telegram.org → *API development tools*. Впишіть `TG_API_ID` і `TG_API_HASH` у файл `.env`
   (він не потрапляє в git; нікому не передавайте ці значення).
2. Вхід (один раз; номер телефону й код з Telegram вводите ви):

```powershell
python research/03_collection/collect_telegram.py --login
```

3. Збір за 90 днів з фото (повторні запуски додають лише нові пости):

```powershell
python research/03_collection/collect_telegram.py --days 90 --media
```

Пробна вибірка без ключів: `python research/03_collection/collect_telegram.py --web-sample --pages 3`.
Реєстр каналів — `configs/channels_seed.csv`.

## Документи диплома

Генератор .docx — `thesis/02_chapter1/build/` (Node.js):

```powershell
cd thesis/02_chapter1/build
npm install
node build.js spec_ch1.js      # розділ 1
node build.js spec_ch2.js      # розділ 2
node build.js spec_concept.js  # концепція
```

## Дані та ліцензії

* UNLP 2025 Shared Task — CC BY-NC-SA 4.0 (лише некомерційне використання).
* Статті з `thesis/01_literature/pdf` не публікуються в репозиторії (авторське право); перелік — у реєстрі джерел.

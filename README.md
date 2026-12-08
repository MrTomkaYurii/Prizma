# ПРИЗМА — оцінювання надійності новинних джерел за ознаками маніпулятивного впливу

Програмний код до кваліфікаційної роботи магістра (ТНТУ ім. І. Пулюя, кафедра комп'ютерних наук, 2026):
**«Гібридний нейромережевий метод оцінювання надійності новинних джерел за ознаками маніпулятивного впливу
з корекцією подієвого та мовного зміщення»** (тема затверджена наказом № 4/9-688 від 13.11.2026).
Виконав Томка Ю. Я., група СНмд-61, спеціальність F3 «Комп'ютерні науки»; керівник — к.т.н., доцент кафедри КН
Фриз М. Є.

Об'єкт аналізу — україно- й російськомовні канали Telegram і онлайн-видання. Власні нейромережеві моделі знаходять
маніпулятивні техніки в публікаціях, а індекс **SQI-L** оцінює надійність джерела з корекцією мовного зміщення
детектора та з урахуванням обсягу даних. Поправку на подію перевірено експериментально й до підсумкового індексу
не включено. Опис ядра методу: [коротко](research/core/README.md), [повністю](thesis/notes/05_core_contribution.md).

## Головні результати
Числа збігаються із запискою; канонічні метрики кожного запуску лежать у [`reports/`](reports/README.md).

| Що | Результат |
|---|---|
| Детектор 10 технік M1 (Gemma 2-2B + LoRA, донавчання на перекладах) | macro-F1 0,468 на закритому тесті UNLP 2025, співмірно з лідерами змагання |
| Локалізація фрагментів M2 (XLM-R-large) | char-F1 0,624 на закритому тесті UNLP 2025 |
| Корпус | 28 каналів Telegram (близько 95 тис. постів), 22 онлайн-видання (84 456 статей), архів спростувань (13 251 публікація) |
| Мовне зміщення детектора (H3) | переклад тексту російською підвищує оцінку на +0,096, українською знижує на −0,070; на природних парах +0,083 |
| Донавчання на перекладах (H4) | розрив хибних спрацювань на ідентичних текстах зменшується з 18,4 до 0,8 в. п. |
| Індекс SQI-L (H5) | ефект мови в рейтингу каналів зменшується з 0,131 до 0,071; еталонні групи (білий список ІМІ / переліки СБУ та РНБО) розрізняються з AUC 0,952 |
| Поправка на подію (H1, H2, H6) | власний тематичний ефект малий, позірні подієві ефекти зумовлені мовою; до SQI-L не включено |

## Де в коді те, що описано в записці
| Розділ записки | Що | Код | Звіти |
|---|---|---|---|
| 2.6, 3.10 | збір постів Telegram і статей онлайн-видань | [`src/prizma/collect/`](src/prizma/collect), [`research/03_collection/`](research/03_collection/README.md), [`research/10_online_media/`](research/10_online_media/README.md) | `reports/m2_collection`, `reports/m10_online_media` |
| 2.7, 3.1 | навчання детектора технік M1 | [`research/01_techniques/train_text_techniques.py`](research/01_techniques/train_text_techniques.py), [`src/prizma/text/`](src/prizma/text) | `reports/m1_text` |
| 2.4, 3.2 | тест перекладу й природні пари (H3) | [`research/core/C3_translation_test/`](research/core/C3_translation_test/README.md) | `reports/m1_translation` |
| 2.4, 3.3 | переклад навчальної множини й донавчання (H4) | [`research/core/C4_translation_aug/`](research/core/C4_translation_aug/README.md) | `reports/m1_text`, `reports/m1_translation` |
| 2.3, 3.4–3.5 | події M3, поправка на подію, H1, H2, H6 | [`research/core/C1_events/`](research/core/C1_events/README.md), [`research/core/C2_sqi_e/`](research/core/C2_sqi_e/README.md) | `reports/m3_events`, `reports/m3_sqi_e` |
| 2.2, 2.5, 3.6 | агрегація й індекс SQI-L, рейтинг каналів (H5) | [`src/prizma/index/sqi.py`](src/prizma/index/sqi.py), [`research/04_index_sqi/`](research/04_index_sqi/README.md), [`research/core/C6_review_dec/sqil_channels.py`](research/core/C6_review_dec/sqil_channels.py) | `reports/m3_index`, `reports/m3_sqi_e` |
| 3.7 | фрагменти M2, мішень і тон M4, спростування M5 | [`research/02_spans/`](research/02_spans/README.md), [`research/07_political_layer/`](research/07_political_layer/README.md), [`research/11_factcheck/`](research/11_factcheck/README.md) | `reports/m1_spans`, `reports/m7_political`, `reports/m11_factcheck` |
| 3.8, додаток К | перевірки за рецензією, відхилення від записаних наперед правил | [`research/core/C6_review_dec/`](research/core/C6_review_dec/PREREG.md) | `reports/m3_sqi_e` |
| 3.9 | програмна система: сервіс моделей і вебзастосунок | [`src/prizma/service/`](src/prizma/service), [`research/08_app/`](research/08_app/README.md), [`app/`](app/README.md) | `reports/m8_app` |
| 3.10 | детектор статей M1′ і індекс сайтів | [`research/10_online_media/site_sqi.py`](research/10_online_media/site_sqi.py) | `reports/m10_online_media` |
| 4 | вимірювання потужності робочої станції й розрахунки охорони праці | [`research/12_op_power/`](research/12_op_power/README.md) | `reports/op_power` |
| рисунки | усі рисунки записки (числа — лише зі звітів) | [`thesis/figures/src/`](thesis/figures/README.md) | — |

## Структура репозиторію
| Тека | Що всередині |
|---|---|
| [`src/prizma/`](src/prizma/README.md) | бібліотека Python: дані, моделі, індекс, події, переклад, сервіс моделей FastAPI (`:8077`) |
| [`research/`](research/README.md) | кроки дослідження (`01`…`12`, ядро `core/C1`…`C7`, нічні черги `_automation/`), у кожній теці README з командами |
| [`reports/`](reports/README.md) | канонічні звіти запусків: метрики, логіти, таблиці |
| [`app/`](app/README.md) | вебзастосунок .NET 10 (Blazor Server + MudBlazor, Clean Architecture) |
| [`configs/`](configs/README.md) | реєстр каналів і сайтів, кодові книги розмітки |
| [`notebooks/`](notebooks/) | Jupyter-ноутбуки з поясненнями за модулями ([опис](docs/notebooks/README.md)) |
| [`docs/guides/`](docs/guides/README.md) | покрокові інструкції: встановлення, навчання, збір, запуск застосунку |
| [`thesis/`](thesis/README.md) | збирання версій записки з Word автора, рисунки, презентація, публікації, перелік джерел |

Поза репозиторієм: корпус публікацій, ваги навчених моделей і кеш (`PRIZMA_HOME`, за замовчуванням `C:\prizma`),
а також Word-файли записки й бланків (`ДИПЛОМ/`).

## Встановлення
Детально — [`docs/guides/README.md`](docs/guides/README.md). Потрібні Python ≥ 3.11 (перевірено на 3.13), GPU з CUDA (для навчання; 12 ГБ
достатньо), .NET SDK 10 (для вебзастосунку).
```powershell
python -m venv C:\prizma\.venv
C:\prizma\.venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
pip install -e ".[nn,notebook,collect,images]"
copy .env.example .env
```

## Відтворення основних результатів
Команди запускаються з кореня репозиторію; кожен запуск отримує нову назву `--run`, старі звіти не перезаписуються.
```powershell
# M1: детектор технік, донавчений на перекладах (H4)
python research/core/C4_translation_aug/translate_unlp_train.py
python research/01_techniques/train_text_techniques.py --model google/gemma-2-2b --run gemma2_2b_lora_aug_v2 --lora-r 16 --lr 1e-4 --epochs 3 --batch-size 4 --grad-accum 4 --dtype bfloat16 --attn eager --augment-translations
# H3: тест перекладу й природні пари
python research/core/C3_translation_test/translation_test.py --run translation_v3
python research/core/C3_translation_test/natural_pairs.py --run natural_pairs_v5
# SQI-L: оцінки постів і рейтинг каналів (H5)
python research/04_index_sqi/score_posts.py --model-run gemma2_2b_lora_aug_v1 --calib-from-oof
python research/core/C6_review_dec/sqil_channels.py --run sqil_channels_v3
```

## Запуск системи
`start.cmd` запускає сервіс моделей (`research/08_app/run_service.py`, порт 8077) і вебзастосунок
(http://localhost:5093). Докладно, зокрема режим без GPU, — [`docs/guides/13_застосунок_наживо.md`](docs/guides/13_застосунок_наживо.md).

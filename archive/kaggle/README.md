# Архів: навчання XLM-R на Kaggle (не підтримується)

Незакомічена робота з ноутбука автора (перенесена 13.10.2026): спроба навчати XLM-R у хмарі Kaggle, коли ще не було
доступу до десктопа з RTX 5070. Після налаштування десктопа XLM-R і Gemma навчено локально (`research/01_techniques/train_text_techniques.py`),
тож цей шлях не використовується.

| Файл | Що це |
|---|---|
| `make_kaggle_bundle.py` | пакує код у zip для завантаження на Kaggle |
| `build_notebook_kaggle.py`, `kaggle_train_xlmr.ipynb` | генератор і ноутбук навчання на Kaggle |
| `merge_xlmr_parts.py` | об'єднання результатів фолдів, навчених частинами (тепер це робить `xlmr.run_cv` сам) |
| `laptop_xlmr_changes.patch` | зміни `xlmr.py` і `train_text_techniques.py` з ноутбука, на які спираються ці скрипти |

Скрипти писались під стару версію `src/prizma/text/xlmr.py` і з поточним кодом без доопрацювання можуть не працювати.

# _automation · нічний конвеєр і монітор

**Навіщо.** Довгі експерименти (навчання, переклад, перерахунок постів) ідуть годинами. Щоб не чекати команди між
кроками, кроки описуються **чергою з критеріями рішень**: конвеєр запускає їх по черзі, після кроку сам перевіряє
результат (продовжувати / пропустити гілку / зупинитись) і наприкінці пише короткий підсумок.
Узагальнення нічного запуску H4 (15.10.2026: переклад → фолд 0 → рішення → фолди 1–4 → пости → SQI-E → OCR).

## Файли
| Файл | Що робить |
|---|---|
| `run_queue.py` | виконує чергу; журнал і підсумок — `reports/automation/<черга>_<дата>/`, останній — `reports/automation/LATEST.md` |
| `queues/*.py` | черги: список кроків `Step(name, cmd, gate, on_gate_fail, group, optional)` |
| `monitor_training.py` | живий монітор навчання в консолі (фолди, епохи, loss, macro-F1, відеокарта) |

## Як запустити
```
python research/_automation/run_queue.py research/_automation/queues/core_finish.py --dry-run   # план
python research/_automation/run_queue.py research/_automation/queues/core_finish.py             # виконати
python research/_automation/run_queue.py research/_automation/queues/core_finish.py --from 4    # продовжити з 4-го кроку
python research/_automation/monitor_training.py --run gemma2_2b_lora_aug_v1
```

## Перевірки (gate)
Функція після кроку читає звіт і повертає `(пройдено?, пояснення)`. Пояснення потрапляє в підсумок.
`on_gate_fail`: `stop` — зупинити чергу; `skip_next_group` — пропустити наступну групу кроків (напр., «якщо фолд 0
не покращився — не вчити фолди 1–4»); `continue` — лише зафіксувати.

## Черги
| Черга | Що робить |
|---|---|
| `core_finish.py` | M2M-100 як незалежний перекладач (H3/H4), H5 у межах двомовних каналів, стійкість SQI-E до детектора (TF-IDF, XLM-R) |

Правило: одночасно на GPU — одна черга (12 ГБ). Комп'ютер не повинен засинати (на ніч — утримання від сну).

## Бекап (`backup.py`, 21.10.2026)
Знімок того, що не можна (або довго) відновити: бази постів / аналізу / статей / спростувань (копія через sqlite backup —
коректна під час запису), розмітка, власні моделі (LoRA як є; підсвітка й політичний шар — у fp16, відносна похибка
ваг ≤ 0,05 %). Без `secrets`, базових моделей, баз застосунку й кешів. Ціль — тека, яку синхронізує Google Drive для
комп'ютера (не синхронізувати саму `C:\Prizma`!). ≈ 8 ГБ без фото; фото — `--with-photos`, інкрементально.
**Розкладка `C:\Prizma` з 25.12.2026:** робочі `data`, `models`, `cache` фізично лежать у `C:\Prizma\Prizma-Models` (цю теку
синхронізує Google Drive), фото — у `C:\Prizma\Prizma-Media`. На старих місцях (`C:\Prizma\data`, `models`, `cache`,
`data\telegram\media`) — посилання-junction, тому шляхи в коді не змінювалися; **не видаляти їх рекурсивно**. `.venv` і `secrets` —
окремо, у хмару не потрапляють. Під час роботи збирачів синхронізацію краще ставити на паузу (бази SQLite змінюються).
```
python research/_automation/backup.py --dest "G:\Мій диск\prizma_backup" --dry-run
python research/_automation/backup.py --dest "G:\Мій диск\prizma_backup"
python research/_automation/backup.py --restore "G:\Мій диск\prizma_backup\<YYYYMMDD>"
```

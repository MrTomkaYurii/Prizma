# 02. Отримання проєкту і налаштування Python

Потрібно один раз на кожному комп'ютері. Перед цим виконайте [01](01_install_programs.md).

## Крок 1. Завантажити проєкт з GitHub

1. Відкрийте **GitHub Desktop** → меню **File → Clone repository…**
2. Вкладка **GitHub.com**: у списку виберіть `MrTomkaYurii/Prizma`
   (якщо його немає, бо репозиторій приватний, попросіть власника додати вас: GitHub → Settings → Collaborators).
   Або вкладка **URL** і адреса `https://github.com/MrTomkaYurii/Prizma`.
3. **Local path** — виберіть папку **поза OneDrive**, наприклад `C:\Projects\Prizma`.
   Чому не в OneDrive: OneDrive постійно синхронізує файли й може блокувати їх під час роботи.
4. Натисніть **Clone**. Проєкт з'явиться в `C:\Projects\Prizma`.

> На ноутбуці автора проєкт уже лежить у `C:\OneDrive\ТНТУ ПУЛЮЯ\Диплом` — там цей крок не потрібен.

Далі в інструкціях **«папка проєкту»** означає саме цю папку (`C:\Projects\Prizma` або `Диплом`).

## Крок 2. Створити віртуальне середовище Python

Відкрийте PowerShell **у папці проєкту** (див. [01](01_install_programs.md#як-відкрити-термінал-powershell))
і виконайте команди **по одній**:

```powershell
py -3.13 -m venv C:\prizma\.venv
```

(створює папку `C:\prizma\.venv` з окремим Python; ≈ 30 с)

```powershell
C:\prizma\.venv\Scripts\activate
```

На початку рядка має з'явитися **`(.venv)`**. Це означає, що далі команди виконує Python проєкту.
Якщо замість цього з'явилася червона помилка про *running scripts is disabled*, дивіться [09](09_troubleshooting.md#помилка-running-scripts-is-disabled).

> ⚠️ **Важливо:** у кожному новому вікні PowerShell перед роботою з проєктом треба знову виконати
> `C:\prizma\.venv\Scripts\activate` (і бути в папці проєкту).

## Крок 3. Встановити бібліотеки

```powershell
python -m pip install --upgrade pip
```

**Лише якщо є відеокарта NVIDIA** — PyTorch з підтримкою CUDA 12.8 (обов'язково для RTX 50-ї серії, ≈ 3 ГБ, 5–15 хв):

```powershell
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
```

> `torchvision` ставимо разом із `torch`: інакше `easyocr` (наступна команда) підтягне `torchvision` зі звичайного
> PyPI, і той замінить `torch` на версію **без CUDA** (`torch.cuda.is_available()` → `False`).

Решта бібліотек проєкту (≈ 5–10 хв):

```powershell
pip install -e ".[nn,notebook,collect,images]"
```

Наприкінці має бути рядок `Successfully installed ...` без червоних `ERROR`.

## Крок 4. Зареєструвати ядро для ноутбуків

```powershell
python -m ipykernel install --user --name prizma --display-name "Python (prizma)"
```

Тепер у VS Code і Jupyter з'явиться ядро **«Python (prizma)»**.

## Крок 5. Створити файл налаштувань `.env`

```powershell
copy .env.example .env
```

Відкрийте `.env` у Блокноті (`notepad .env`). Там є рядок `PRIZMA_HOME=C:\prizma`, його залишаємо.
Рядки `TG_API_ID` і `TG_API_HASH` заповнюються в інструкції [04](../run/04_telegram_collection.md).

## Крок 6. Перевірка

```powershell
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

Має вивести **`True NVIDIA GeForce RTX 5070`** (або назву вашої відеокарти).
Якщо `False`, дивіться [09](09_troubleshooting.md#torchcudais_available-повертає-false).

```powershell
python -c "import prizma, prizma.config as c; print('OK', c.PRIZMA_HOME)"
```

Має вивести `OK C:\prizma`.

## Крок 7. Перенести зібрані дані з ноутбука (лише для автора)

Зібрані пости, вибірка для розмітки і форма перевірки лежать у `C:\prizma\data` на ноутбуці, а не в Git.
Щоб на десктопі працювали ноутбуки 02–05 і розмітка (крок [06](../labeling/06_ollama_annotation.md)), їх треба скопіювати:

1. На **ноутбуці** відкрийте `C:\prizma`, клацніть правою кнопкою на папці **`data`** → **Надіслати → Стиснута ZIP-папка**
   (≈ 60 МБ).
2. Перенесіть `data.zip` на десктоп флешкою (або тимчасово через OneDrive чи Google Drive; після перенесення видаліть
   копію з хмари).
3. На **десктопі** розпакуйте так, щоб вийшло `C:\prizma\data\telegram\posts.sqlite`.

**Не переносьте** папку `C:\prizma\secrets` (сесія Telegram): на десктопі простіше увійти заново ([04](../run/04_telegram_collection.md)).

> Надалі **працюйте з даними на одному комп'ютері** (зручніше на десктопі), щоб не плутати дві різні копії бази.
> Якщо все ж працювали на обох — перед перенесенням закрийте всі ноутбуки й програми на обох комп'ютерах.

---

✅ **Готово, якщо** перевірка в кроці 6 пройшла.

Далі: [03 — Навчання XLM-R](../training/03_train_xlmr.md).

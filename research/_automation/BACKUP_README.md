# Бекап ПРИЗМИ — що тут лежить і як швидко відновитися

Цей файл копіюється в корінь бекапу (`C:\prizma_backup\README.md`) скриптом
`research/_automation/backup.py` при кожному знімку. Мета — підняти систему (локально чи на сервері) за години,
а не за 10 днів збору й навчання.

Зроблено: `python research/_automation/backup.py --dest C:\prizma_backup --all`
`--all-models` додає всі версії власних моделей. Робочі дані й моделі з 25.12.2026 лежать у `C:\Prizma\Prizma-Models`,
фото — у `C:\Prizma\Prizma-Media` (див. `README.md` цієї теки) — знімок туди не класти.
(без `--all` — лише дані й власні моделі; `--dry-run` — показати, що й скільки).

> ⚠ Бекап на тому самому диску C: рятує від випадкового видалення й зіпсованих файлів, **але не від смерті диска**.
> Раз на тиждень копіюйте всю теку `C:\prizma_backup` на зовнішній диск або в Google Drive.

## Структура

```
C:\prizma_backup\
├─ README.md                 ← цей файл
├─ 20261024\                 ← знімок (дата); зберігаються 2 останні
│  ├─ MANIFEST.json          ← кожен файл: розмір і SHA-256 (перевірка цілісності)
│  ├─ RESTORE.md             ← коротка інструкція відновлення цього знімка
│  ├─ data\                  ← зібрані дані (zip)
│  ├─ models\                ← власні навчені моделі
│  └─ app\                   ← база застосунку, кеші, налаштування
├─ media\                    ← фото постів Telegram (докопіюються інкрементально)
└─ base_models\hub\          ← базові моделі Hugging Face (докопіюються інкрементально)
```

## Дані (`<знімок>\data\`) — те, що збиралося тижнями

| Файл | Що всередині | Куди відновлювати |
|---|---|---|
| `posts.sqlite.zip` | пости 28 Telegram-каналів (≈ 108 тис., 05.02–22.10.2026) | `C:\Prizma\data\telegram\` |
| `articles.sqlite.zip` | статті 22 онлайн-видань (≈ 89 тис.), абзаци й оцінки моделлю для статей | `C:\Prizma\data\web\` |
| `refutations.sqlite.zip` | ≈ 9 тис. спростувань фактчекерів | `C:\Prizma\data\factcheck\` |
| `analysis.sqlite.zip` | усі оцінки моделей: техніки, підсвітка, політичний шар, події, ліди статей | `C:\Prizma\data\` |
| `annotation.zip` | розмітка (Claude) і сліпі перевірки автора — **не відтворюється** | `C:\Prizma\data\` |
| `bias_suite.zip` | дані перевірок зміщення | `C:\Prizma\data\` |
| `processed.zip`, `raw.zip` | проміжні дані (UNLP, переклади для донавчання) | `C:\Prizma\data\` |

Бази копіюються через SQLite backup API — коректно навіть під час запису збирачами.

## Власні моделі (`<знімок>\models\`) — те, що навчалося днями

| Модель | Для чого | Якість (звіти — `reports/`) | Формат у бекапі |
|---|---|---|---|
| `m1_text\gemma2_2b_lora_aug_v1` | **техніки в постах** (Gemma 2-2B + LoRA, донавчена на перекладах uk↔ru) | macro-F1 0,464 UNLP Private, розрив FPR ru−uk 7,4 п. п. | LoRA як є |
| `m1_text\gemma2_2b_lora_art_v1` | техніки в абзацах статей сайтів | FPR на статтях 27 → 3 % | LoRA як є |
| `m1_spans\spans_xlmr_aug_v1` | підсвітка фраз (XLM-R-large) | char-F1 0,619 | fp16 |
| `m7_political\targets_xlmr_claude_aug_v2` | політичний шар: політичність, мішень+тон, наративи (5 фолдів) | α з автором: політичність 0,81, мішень+тон 0,59 | fp16 |
| `m11_factcheck\claim_xenc_v1` | збіги «твердження фактчекера ↔ пост» (cross-encoder) | OOF 0,82 / 0,25; форма автора 0,96 / 0,76 | fp16 |
| `nllb200_600m_ct2_int8` | переклад для CPU (CTranslate2 int8; не пройшов перевірку якості, запасний) | смисл 7/10 | як є |

Інші версії моделей (`*_v1`, проби, зовнішня `x_genre`) — лише з `--all-models`, fp16; звіти — `<знімок>\reports.zip`.
Калібрування (Платт) і пороги лежать у git: `reports/m1_text/…`, `reports/m1_spans/…`, `reports/m7_political/…`.
Відновлення fp16 → fp32: `python research/_automation/backup.py --restore C:\prizma_backup\<знімок>`.

## База застосунку (`<знімок>\app\`) — щоб сайт запрацював одразу

| Файл | Що | Куди |
|---|---|---|
| `app_vN.sqlite.zip` | остання база застосунку (пости, статті, теми, джерела, SQI, спростування, збіги) | `C:\Prizma\data\app\` |
| `translations.sqlite.zip` | кеш перекладу англійською (речення) | `C:\Prizma\data\app\` |
| `localize.sqlite.zip` | кеш підсвітки за техніками | `C:\Prizma\data\app\` |
| `superadmins.txt`, `live_config.json` | пошти суперадмінів; налаштування пульта (пачка, перемикачі) | `C:\Prizma\data\app\` |
| `user.zip` | профіль, закладки, добірки (поки локальний користувач) | `C:\Prizma\data\app\` |

Без цієї теки базу застосунку можна зібрати заново (`research/08_app/export_app_db.py`, потім
`export_web_factcheck.py`) — але це години.

## Базові моделі (`base_models\hub\`) — щоб не завантажувати ≈ 20 ГБ

`google/gemma-2-2b`, `xlm-roberta-large`, `intfloat/multilingual-e5-base`, `facebook/nllb-200-distilled-600M` у форматі
кешу Hugging Face. Відновлення — скопіювати теки `models--…` у `C:\Prizma\cache\huggingface\hub\`
(або `$HF_HOME\hub\` на сервері). Gemma має ліцензію Google: на новому сервері, якщо качати заново, потрібні HF_TOKEN і згода з ліцензією.

## Фото (`media\`)

Фото постів Telegram (≈ 6,7 ГБ) — те саме дерево, що `C:\Prizma\data\telegram\media\`. Потрібні для блоку «фото вже
публікувалось» і показу фото в застосунку.

## Чого в бекапі навмисно немає

- **Секрети:** `.env` (TG_API_ID/HASH, HF_TOKEN), сесія Telegram (`C:\Prizma\secrets`), ключі Google OAuth
  (`dotnet user-secrets`). Відновлюються вручну: Telegram — вхід `--login-qr`, Google — дві команди `dotnet user-secrets set`.
- Код — у git: https://github.com/MrTomkaYurii/Prizma
- Старі версії баз застосунку `app_v1…v11` (і без `--all-models` проміжні моделі `*_v1`, проби) — потрібні лише для порівнянь «до / після»;
  їхні метрики лежать у git (`reports/`).

## Швидке відновлення на сервері (порядок)

1. Код: `git clone https://github.com/MrTomkaYurii/Prizma` → середовище Python (версії нижче) і .NET SDK 10.
2. Дані: розпакувати `data\*.zip` і `app\*.zip` за таблицями вище (на Linux — ті самі шляхи під `$PRIZMA_HOME`).
3. Моделі: `backup.py --restore <знімок>`; базові — скопіювати `base_models\hub\*` у кеш HF.
4. Фото: скопіювати `media\` у `$PRIZMA_HOME/data/telegram/media/`.
5. Секрети: `.env`, вхід у Telegram (`--login-qr`), ключі Google.
6. Запуск: сервіс моделей `research/08_app/run_service.py --interval 300`, застосунок — `docs/13`.
   На сервері без GPU — штатний режим на CPU; при старті чи завалі — «підсос» домашнього ПК з GPU через тунель.

## Версії середовища (на момент знімка 24.10.2026)

| Що | Версія |
|---|---|
| Python | 3.13.15 |
| PyTorch | 2.11.0+cu128 (CUDA 12.8; GPU — RTX 5070 12 ГБ) |
| transformers | 5.19.0 |
| peft | 0.21.2 |
| safetensors | 0.8.0 |
| fastapi | 0.115.14 |
| telethon | 1.45.0 |
| ctranslate2 / sentencepiece | 4.8.3 / 0.2.2 |
| .NET SDK | 10.0.402 (застосунок — Blazor Server + MudBlazor 9.11) |

Повний список пакетів — `pip freeze` у `.venv`; якщо версія transformers зміниться, моделі завантажуються так само
(формати safetensors / PEFT стабільні).

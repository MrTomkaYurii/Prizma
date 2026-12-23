# 10. Модуль 1б: навчання Gemma 2-2B з LoRA (третя модель ансамблю)

**Що відбувається.** Мовна модель Google Gemma 2-2B (≈ 2,6 млрд параметрів) донавчається розпізнавати ті самі 10 технік
маніпуляції на UNLP 2025, з тими самими 5 фолдами, що й XLM-R і TF-IDF. Модель велика, тому повністю її не донавчаємо:
вона **заморожена**, а навчаються лише малі «насадки» LoRA (≈ 1 % параметрів) і голова класифікатора.
Такий підхід дав 2-ге місце в UNLP 2025 (0,470). Результат піде в ансамбль разом з XLM-R і TF-IDF (ноутбук 01).

**Потрібно:** виконані [02](../setup/02_project_setup.md) і [03](03_train_xlmr.md), акаунт на HuggingFace, ≈ 15 ГБ вільного
місця, кілька годин (точний час покаже перший фолд; зручно запускати на ніч).

## Крок 1. Отримати доступ до моделі (один раз)

Gemma поширюється за ліцензією Google, тому HuggingFace видає її лише після згоди з умовами.

1. Увійдіть або зареєструйтеся на https://huggingface.co.
2. Відкрийте https://huggingface.co/google/gemma-2-2b, прочитайте умови й натисніть **Acknowledge license**
   (погодитися з ліцензією). Доступ зазвичай з'являється одразу.
3. Створіть токен: аватар угорі праворуч → **Settings → Access Tokens → Create new token** → тип **Read** →
   назва, наприклад, `prizma` → **Create**. Скопіюйте токен (починається з `hf_`).
4. Відкрийте файл `.env` у папці проєкту (`notepad .env`) і додайте рядок:

   ```
   HF_TOKEN=hf_ваш_токен
   ```

   Збережіть файл. Токен — як пароль: нікому не передавайте, у чати не надсилайте. `.env` у Git не потрапляє.

## Крок 2. Перевірка доступу

```powershell
C:\Prizma\.venv\Scripts\activate
python -c "import prizma.config; from huggingface_hub import hf_hub_download as d; d('google/gemma-2-2b','config.json'); print('доступ є')"
```

Має вивести `доступ є`. Якщо `Cannot access gated repo` — перевірте крок 1.2 (згода з ліцензією) і токен у `.env`.

## Крок 3. Пробний запуск на одному фолді (≈ 10–30 хв)

Спершу переконуємося, що модель поміщається в пам'ять, і дізнаємося час епохи:

```powershell
python research/01_techniques/train_text_techniques.py --model google/gemma-2-2b --run gemma2_2b_lora_v1 --lora-r 16 --lr 1e-4 --epochs 3 --batch-size 4 --grad-accum 4 --dtype bfloat16 --attn eager --folds 0
```

**Що ви побачите:** завантаження моделі (≈ 5 ГБ, один раз), рядок `LoRA r=16: навчається … (≈ 1 %)`, далі епохи з
`val macro-F1`. Паралельно можна відкрити монітор ([03](03_train_xlmr.md), `python research/_automation/monitor_training.py`).

* `CUDA out of memory` → зменште пакет: `--batch-size 2 --grad-accum 8`.
* Якщо F1 після 1-ї епохи помітно нижчий за 0,30 — напишіть Claude, підберемо `--lr`.

## Крок 4. Решта фолдів

Якщо пробний фолд пройшов нормально, дозапустіть інші (результати фолду 0 збережуться):

```powershell
python research/01_techniques/train_text_techniques.py --model google/gemma-2-2b --run gemma2_2b_lora_v1 --lora-r 16 --lr 1e-4 --epochs 3 --batch-size 4 --grad-accum 4 --dtype bfloat16 --attn eager --folds 1,2,3,4
```

> Результати фолдів, навчених раніше (тут — фолду 0), автоматично зберігаються й об'єднуються з новими.
> Те саме після обриву: просто дозапустіть фолди, яких бракує.

## Крок 5. Результати

Файли з'являться в `reports\m1_text\gemma2_2b_lora_v1\`. Далі ансамбль трьох моделей додається в ноутбук 01
(розділ 9б) — це зробить Claude.

---

✅ **Готово, якщо** в `reports\m1_text\gemma2_2b_lora_v1` є `logits.npz` і `run.json` з усіма 5 фолдами.

## Варіант з перекладами (основна модель з 15.10.2026)

Та сама Gemma, але кожен навчальний пост додається ще й у перекладі іншою мовою з тими самими мітками.
Так модель перестає вважати російську мову ознакою маніпуляції (детально — `research/core/C4_translation_aug/README.md`).

1. Один раз перекласти навчальні пости UNLP (GPU, ≈ 20 хв):

   ```powershell
   python research/core/C4_translation_aug/translate_unlp_train.py --batch 32
   ```

2. Навчити (≈ 40 хв на фолд — даних удвічі більше):

   ```powershell
   python research/01_techniques/train_text_techniques.py --model google/gemma-2-2b --run gemma2_2b_lora_aug_v1 --lora-r 16 --lr 1e-4 --epochs 3 --batch-size 4 --grad-accum 4 --dtype bfloat16 --attn eager --augment-translations
   ```

Зручніше — нічною чергою ([12](12_night_queues.md)).

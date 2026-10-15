# C4 · Донавчання на парах перекладів (H4)

**Ідея.** Якщо модель засвоїла «рос. мова → маніпуляція», показати їй **той самий пост обома мовами з тими
самими мітками**. Тоді мова перестає бути підказкою. Переклад додається лише до навчальної частини фолду;
валідація й тест — тільки оригінали.

## Що зроблено (15.10.2026, автоматичний нічний запуск)
1. `translate_unlp_train.py` — усі 3 822 навчальні пости UNLP перекладено NLLB (шматки ≤ 600 символів):
   2 147 uk→ru, 1 675 ru→uk → `C:\prizma\data\processed\unlp_train_translated.parquet`.
2. Gemma 2-2B + LoRA з тими самими гіперпараметрами + `--augment-translations` → `gemma2_2b_lora_aug_v1`, 5 фолдів.
3. `language_bias_check.py` — фолд 0, однакове калібрування; `h4_full_eval.py` — повні 5 фолдів.

## Результати (5 фолдів, тест UNLP)
| | база | + переклади |
|---|---|---|
| macro-F1 Private | 0,468 [0,455; 0,481] | 0,464 [0,450; 0,477] |
| парна різниця | — | −0,004 [−0,017; +0,008], **не значуща** |
| uk / ru macro-F1 | 0,417 / 0,445 | **0,435** / 0,441 |
| хибні спрацювання на нейтральних uk / ru | 20,6 % / 45,0 % | 23,2 % / **30,6 %** |
| розрив ru − uk | 24,4 п. п. | **7,4 п. п.** |
| тест перекладу Telegram, середній \|Δk1\| (фолд 0) | 0,083 | **0,036** |

**H4 підтверджено:** ярлик утричі менший, якість без значущої зміни. Формулювати «без значущої втрати якості»
(нижня межа ДІ −0,017). Криві навчання: з перекладами пік часто вже на 1-й епосі (даних удвічі більше).

## Застереження
Навчальні й тестові переклади — від того самого NLLB → перевірка незалежним перекладачем M2M-100 (core/C3, `translation_m2m_*`).

## Як запустити
```
python research/core/C4_translation_aug/translate_unlp_train.py --batch 32
python research/01_techniques/train_text_techniques.py --model google/gemma-2-2b --run gemma2_2b_lora_aug_v1 --lora-r 16 --lr 1e-4 --epochs 3 --batch-size 4 --grad-accum 4 --dtype bfloat16 --attn eager --augment-translations
python research/core/C4_translation_aug/language_bias_check.py gemma2_2b_lora_v1 gemma2_2b_lora_aug_v1
python research/core/C4_translation_aug/h4_full_eval.py
```

## Звіти
`reports/m1_translation/h4_full_eval.json`, `language_bias_*.json`, `translation_v1_aug_f0/`;
`reports/m1_text/gemma2_2b_lora_aug_v1/`; підсумок ночі — `reports/automation/2026-10-15_overnight_H4.md`.

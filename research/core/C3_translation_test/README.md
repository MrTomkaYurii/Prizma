# C3 · Тест перекладу: чи реагує детектор на мову, а не на зміст (H3)

**Ідея.** Перекладаємо пост на іншу мову (uk→ru або ru→uk) звичайною моделлю перекладу (не генеративна LLM) і
оцінюємо обидві версії тим самим детектором. Зміст той самий → оцінки мають збігатися.
Міра: Δk1 = k1(переклад) − k1(оригінал); частка постів зі зміною рішення; macro-F1 на UNLP (мітки від мови не залежать).

**Вибірка.** 600 постів UNLP-тесту (порівну uk/ru) + 600 Telegram (3 групи × 2 мови), 40–1500 символів.
Пари зберігаються в `pairs.csv` → інші моделі тестуються **на тих самих перекладах** (`--reuse-pairs`).

## Результати (Gemma база, перекладач NLLB-200-distilled-600M)
| | Δk1 | 90 % ДІ | зміна рішення |
|---|---|---|---|
| Telegram uk → ru | **+0,096** | [+0,081; +0,113] | 25,7 % |
| Telegram ru → uk | **−0,070** | [−0,085; −0,053] | 19,7 % |
| UNLP uk → ru | +0,009 | [−0,010; +0,028] | 19,3 % |
| UNLP ru → uk | −0,131 | [−0,152; −0,111] | 26,7 % |

Знак визначає мова, а не група каналу. Протилежні знаки за напрямами виключають пояснення лише шумом перекладу.
**Механізм («тінь» мови; ідея автора):** у навчанні UNLP маніпулятивних 62 % uk / 75 % ru → модель засвоїла
хибну кореляцію «рос. мова → маніпуляція»: нейтральні рос. пости позначає вдвічі частіше (45 % vs 21 %).
**H3 підтверджено.**

## Як запустити
```
python research/core/C3_translation_test/translation_test.py --run translation_v1
python research/core/C3_translation_test/translation_test.py --reuse-pairs reports/m1_translation/translation_v1/pairs.csv --model-run gemma2_2b_lora_aug_v1 --run translation_v1_aug
python research/core/C3_translation_test/translation_test.py --reuse-pairs reports/m1_translation/translation_v1/pairs.csv --retranslate --mt m2m100 --model-run gemma2_2b_lora_v1 --run translation_m2m_base_f0
```

## Звіти
`reports/m1_translation/translation_v1/` (metrics.json, pairs.csv), `translation_m2m_*` — перевірка другим перекладачем.

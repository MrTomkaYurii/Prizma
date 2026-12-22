# 04 · Індекс якості джерела SQI

**Мета.** Перетворити оцінки окремих постів на одне число для каналу (0–100, більше — надійніше) з довірчим
інтервалом. Формальна модель — `src/prizma/index/sqi.py`.

## Що зроблено
- Модель SQI (`src/prizma/index/sqi.py`): вага поста за свіжістю (τ), байєсівське згладжування (n0 = σ²_w/τ²),
  узгоджений бета-інтервал, достатність даних за W.
- Валідація (`src/prizma/index/validate.py`): AUC «білий список ІМІ vs переліки СБУ/РНБО»; OLS на рівні постів
  з кластерним бутстрепом за каналами — ефект групи **за однакової мови**.
- Пілот (ноутбук 03): AUC 0,93 (з поправкою на мову 0,83); ефект «переліки» +0,15 [0,04; 0,29], ефект рос. мови +0,16.
- Оцінка всіх постів власними моделями → `C:\prizma\data\analysis.sqlite`, таблиця `technique_scores`
  (стовпець `model` — яка модель оцінювала; кілька моделей зберігаються поруч):

| Тег моделі | Скрипт |
|---|---|
| `gemma2_2b_lora_v1_fold0` | `score_posts.py` |
| `gemma2_2b_lora_aug_v1_fold0` (**основна**) | `score_posts.py --model-run gemma2_2b_lora_aug_v1 --calib-from-oof` |
| `baseline_tfidf_fold0`, `xlmr_large_v1_fold0` | `score_posts_other.py --detector tfidf / xlmr` (перевірка стійкості) |

## Як запустити
```
python research/04_index_sqi/score_posts.py --model-run gemma2_2b_lora_aug_v1 --calib-from-oof   # ≈ 27 хв на GPU
python research/04_index_sqi/score_posts_other.py --detector tfidf
python research/04_index_sqi/build_notebook_m3.py
```

## Звіти
`reports/m3_index/` (summary.json, sqi_channels.csv); ноутбук `notebooks/03_source_index.ipynb`.

## Висновок
Індекс розрізняє еталонні групи, але **змішує поведінку джерела з мовою й тематикою** → ядро роботи (core).

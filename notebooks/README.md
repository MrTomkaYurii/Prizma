# Ноутбуки

Кожен ноутбук — «живий звіт» модуля: код, графіки й пояснення українською. Генеруються скриптами
`research/<крок>/build_notebook_m*.py`; пояснення розділ за розділом — у [`docs/notebooks/`](../docs/notebooks/README.md).

| Ноутбук | Крок | Охоплення |
|---|---|---|
| `01_text_techniques.ipynb` | [01_techniques](../research/01_techniques/) | TF-IDF → XLM-R → ансамбль з Gemma (розд. 9б) |
| `02_telegram_collection.ipynb` | [03_collection](../research/03_collection/) | реєстр, пробна вибірка, перша перевірка мовного зсуву |
| `03_source_index.ipynb` | [04_index_sqi](../research/04_index_sqi/) | ⚠ пілот (до SQI-E, на пробній вибірці) |
| `04_images.ipynb` | [05_images](../research/05_images/) | ⚠ пілот 537 фото (повний архів 51 897 фото + OCR — ще не в ноутбуці) |
| `05_narratives.ipynb` | [06_narratives](../research/06_narratives/) | пілот 308 постів |
| ⭐ `06_core_sqi_e.ipynb` | [core](../research/core/) | ядро: події, SQI-E, тест перекладу (NLLB, M2M-100), донавчання, H5, абляції; читає готові звіти (≈ 1 хв) |

**Ще не в ноутбуках:** модель підсвітки (02_spans) — результати в її README. Ноутбуки 03/04 — на пілотних даних
(повні дані — у ноутбуці 06 і README кроків).

Виконання: `jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=prizma <ноутбук>`.

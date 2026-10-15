# 01 · Детектор технік маніпуляції в тексті (UNLP 2025)

**Мета.** Навчити власну модель, яка для поста дає ймовірність кожної з 10 технік маніпуляції (емоційний тиск,
ярлики, «усі так кажуть», солом'яне опудало тощо). Це базовий сигнал k1 для індексу джерела.

**Дані.** UNLP 2025 Shared Task (Texty.org.ua): 3 822 навчальні пости (uk/ru), тест 5 735 (Public / Private).
5 фолдів — `prizma.text.baseline.make_folds` (однакові для всіх моделей).

## Що зроблено (від слабшого до сильнішого)
| Модель | Запуск | macro-F1 Private [95 % ДІ] | Примітка |
|---|---|---|---|
| TF-IDF + LR | `baseline_tfidf` | 0,402 | ≈ 10-те місце; пороги +0,08 |
| XLM-R-large, 4 епохи | `xlmr_large_v1` | 0,439 [0,427; 0,451] | ≈ 5-те місце; проба 10 епох (`xlmr_epochs_probe`) — пік на 4-й |
| Ансамбль XLM-R + TF-IDF | — | 0,453 [0,441; 0,463] | 0,7 / 0,3 за OOF |
| **Gemma 2-2B + LoRA** | `gemma2_2b_lora_v1` | **0,468** [0,455; 0,481] | ≈ 3-тє місце; r=16, lr 1e-4, 3 епохи |
| Ансамбль 3 моделей | — | 0,475 [0,462; 0,487] | над Gemma лише +0,007, не значуще |
| Gemma + переклади (H4) | `gemma2_2b_lora_aug_v1` | 0,464 [0,450; 0,477] | **основна модель постів**; мовний зсув утричі менший — див. [core/C4](../core/C4_translation_aug/) |

Калібрування — **масштабування Платта** (ECE TF-IDF 0,054 → 0,006; XLM-R 0,168 → 0,003; Gemma тест 0,012),
пороги — за OOF.

## Як запустити
```
python research/01_techniques/train_text_techniques.py --model xlm-roberta-large --run xlmr_large_v1
python research/01_techniques/train_text_techniques.py --model google/gemma-2-2b --run gemma2_2b_lora_v1 --lora-r 16 --lr 1e-4 --epochs 3 --batch-size 4 --grad-accum 4 --dtype bfloat16 --attn eager
python research/01_techniques/train_text_techniques.py --smoke            # перевірка коду на CPU
python research/01_techniques/build_notebook_m1.py                        # згенерувати ноутбук 01
```
Монітор навчання: `python research/_automation/monitor_training.py --run <запуск>`.
Покрокові інструкції: `docs/guides/03_train_xlmr.md`, `docs/guides/10_train_gemma_lora.md`.

## Звіти
`reports/m1_text/<запуск>/` (logits.npz, run.json), `reports/m1_text/summary.csv`, `postprocess_*.json`;
ноутбук `notebooks/01_text_techniques.ipynb`, пояснення — `docs/notebooks/01_text_techniques.md`.

## Висновок
Відтворено підходи 2-го і 3-го місць UNLP на доступному залізі (RTX 5070 12 ГБ). Основна якість — від Gemma;
ансамбль значущого приросту не дає → у застосунку достатньо однієї Gemma (з перекладами).

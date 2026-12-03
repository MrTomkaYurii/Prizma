# Звіти експериментів (метрики, логіти, таблиці, графіки)

Невеликі результати основних запусків зберігаються в git, щоб кожну цифру в дипломі, публікаціях і монографії можна було автоматично перевірити (`check_text.py`) та перемалювати. Великі файли (сирі дані, ваги моделей) лежать поза репозиторієм у `C:\prizma`.

**Проміжні проби та чорнові ітерації** (`*_probe*`, `*proto*`, `*_v0`, старі проміжні версії та завершені жовтневі журнали черг) винесені в архівну підтеку **`reports/_archive/`**, щоб у робочих папках залишалися лише канонічні результати («база» та «фінал»).

## Карта робочих тек
| Тека | Крок у `research/` | Що всередині |
|---|---|---|
| `m1_text/` | [01_techniques](../research/01_techniques/) | `baseline_tfidf`, `xlmr_large_v1`, `gemma2_2b_lora_v1`, `gemma2_2b_lora_aug_v1`, `gemma2_2b_lora_art_v1`; `summary.csv`; калібрування `postprocess_*.json` |
| `m1_spans/` | [02_spans](../research/02_spans/) | підсвітка фраз: `spans_xlmr_v1`, `spans_xlmr_aug_v1`, мовні тести `spans_lang_*`, `spans_metric_v1` |
| `m1_translation/` | [core/C3](../research/core/C3_translation_test/), [core/C4](../research/core/C4_translation_aug/) | тест перекладу (`translation_v1*`, `translation_m2m_*`), природні пари (`natural_pairs_v1…v4`), `language_bias_*.json`, `h4_full_eval.json` |
| `m2_collection/` | [03_collection](../research/03_collection/) | вибірка каналів і рисунки модуля збору |
| `m3_index/` | [04_index_sqi](../research/04_index_sqi/) | базовий SQI каналів і рисунки модуля 3 |
| `m3_events/` | [core/C1](../research/core/C1_events/) | кластери подій `events_v1` (базова спроба), `events_v2` (основна), `events_v3` (мовно-центрована) |
| `m3_sqi_e/` | [core/C2](../research/core/C2_sqi_e/), [core/C5](../research/core/C5_residual_ablations/) | основні прогони `sqi_e_*`, перевірки гіпотез `h1_topic_v1`, `h6_selectivity_v2/v3`, `ablations/`, `review_checks_v1` |
| `m4_images/` | [05_images](../research/05_images/) | підсумки PDQ-повторів та OCR фото |
| `m5_narratives/` | [06_narratives](../research/06_narratives/) | пілотна розмітка наративів і форма перевірки автора |
| `m7_political/` | [07_political_layer](../research/07_political_layer/) | політичний шар v2: узгодженість `agreement_v1/v3`, мітки `labels_claude_v2/v3`, `consensus_v2`, моделі `targets_xlmr_claude_aug_v1/v2`, мовні тести, асиметрія `asymmetry_aug_v2` |
| `m8_app/` | [08_app](../research/08_app/) | експорт бази застосунку `app_v1`, квантування `quant/`, швидкий переклад `translate_ct2_v1` |
| `m9_graph/` | [09_diffusion_graph](../research/09_diffusion_graph/) | події статей `article_events_v1/` та граф каскадів поширення `diffusion_graph_v2/` |
| `m10_online_media/` | [10_online_media](../research/10_online_media/) | архів сайтів `web_archive_v1`, перенесення на статті `transfer_*`, модель `art_model_eval_*`, мовні пари `site_lang_pairs_v1`, рейтинг сайтів **`sqi_sites_v1`** |
| `m11_factcheck/` | [11_factcheck](../research/11_factcheck/) | архів спростувань `factcheck_archive_v1`, правила `match_rule_v1/v2`, згода з автором `author_agreement_v1`, крос-енкодер **`claim_xenc_v1`** і збіги `claim_matches_v1/v2` |
| `example_post/` | [thesis/](../thesis/) | `example_post_v1` — наскрізний числовий розбір прикладу поста для записки й слайдів |
| `automation/` | [_automation](../research/_automation/) | **`LATEST.md`** — зведений підсумок останньої нічної черги |

*(Архів проміжних проб `*_probe*`, `*proto*` та завершених черг винесено в кореневий `../_archive/reports_probes/`).*

Тимчасові димові перевірки (`*smoke*`, `*_codecheck`) ігноруються в `.gitignore`.

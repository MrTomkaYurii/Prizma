# Звіти (метрики, логіти, таблиці, графіки)

Невеликі результати запусків — у git, щоб будь-яку цифру з диплома можна було перевірити й перемалювати.
Великі файли (дані, ваги моделей) — поза репозиторієм у `C:\prizma`. Кожна тека запуску — **незмінна**: новий
експеримент = нова назва (`_v2`, `_aug`…), старе лишається для порівняння «до / після».

| Тека | Хто пише (крок у `research/`) | Що всередині |
|---|---|---|
| `m1_text/` | [01_techniques](../research/01_techniques/) | `<запуск>/logits.npz` (OOF + тест), `run.json` (історія навчання); `summary.csv`; `postprocess_*.json` (Платт, пороги) |
| `m1_spans/` | [02_spans](../research/02_spans/) | `spans_xlmr_v1/metrics.json` |
| `m1_translation/` | [core/C3](../research/core/C3_translation_test/), [core/C4](../research/core/C4_translation_aug/) | тест перекладу (`translation_*/metrics.json`, `pairs.csv`), `language_bias_*.json`, `h4_full_eval.json` |
| `m2_collection/` | [03_collection](../research/03_collection/) | пробна вибірка каналів, рисунки ноутбука 02 |
| `m3_index/` | [04_index_sqi](../research/04_index_sqi/) | пілотний SQI каналів (ноутбук 03) |
| `m3_events/` | [core/C1](../research/core/C1_events/) | `events_v1` (перша спроба, з помилкою «ланцюжків»), `events_v2` (основна) |
| `m3_sqi_e/` | [core/C2](../research/core/C2_sqi_e/), [core/C5](../research/core/C5_residual_ablations/) | `sqi_e_*` (metrics.json, sources.csv), `ablations/`, `h5_within_channel_*` |
| `m4_images/` | [05_images](../research/05_images/) | підсумок фото (ноутбук 04) |
| `m5_narratives/` | [06_narratives](../research/06_narratives/) | вибірка пілоту, ключ форми автора, підсумок |
| `m9_graph/` | [09_diffusion_graph](../research/09_diffusion_graph/) | `diffusion_graph_v1.json` (v1, з хибними групами — лише «до / після»), `article_events_v1/` (статті → події), `diffusion_graph_v2/` (summary.json, sources.csv, edges.csv, cascades.csv) |
| `m10_online_media/` | [10_online_media](../research/10_online_media/) | архів (`web_archive_*`), перенесення моделей (`transfer_eval_*`, `art_model_eval_*`), мовні пари (`site_lang_pairs_*`), **SQI сайтів `sqi_sites_v1`** (sources.csv, sources_<варіант>.csv, lang_pairs_by_site.csv, metrics.json) |
| `automation/` | [_automation](../research/_automation/) | підсумки нічних черг; **`LATEST.md` — останній запуск** |

Тимчасові перевірки коду (`*smoke*`, `*_codecheck`) у git не потрапляють (`.gitignore`).
Назви тек `m1…m5` — історичні (за модулями); відповідність крокам — у таблиці вище.

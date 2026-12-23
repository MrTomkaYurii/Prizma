# Налаштування й довідники

Файли, від яких залежать дані й розмітка. Змінювати обережно: зміна реєстру чи кодової книги = нова версія
(`_v2`), старі результати лишаються прив'язаними до старої версії.

| Файл | Що це | Хто використовує |
|---|---|---|
| `sources/channels_seed.csv` | реєстр 28 каналів: `handle`, назва, група (`imi_white` / `official_list` / `unlabeled`), еталонна мітка (`high` / `low`), джерело мітки | збір (`research/03_collection`), валідація SQI (AUC за еталоном) |
| `sources/sites_seed.csv` | реєстр сайтів онлайн-видань: група, стрічка RSS, sitemap | збір і живий режим сайтів |
| `sources/factcheck_seed.csv` | реєстр фактчекерів | збір спростувань |
| `codebooks/codebook_v1.md` | кодова книга розмітки: політична релевантність і наративи N0–N10; одночасно промпт для мовних моделей-розмітників і інструкція для сліпої перевірки автором | `research/06_narratives`, далі `research/07_political_layer` |
| `codebooks/codebook_v2.md` | v2 для політичного шару (затверджено 15.10.2026): + мішень-актор (A1–A10) і тон (T−/T0/T+) | `research/07_political_layer` |
| `labels/labels_claude_political_v2.tsv`, `labels/labels_claude_political_articles_v1.tsv` | мітки розмітника claude для політичного шару: пости й статті | `research/07_political_layer`, `research/10_online_media` |
| `labels/labels_claude_pilot_v1.py` | мітки пілоту (308 постів) розмітника claude (claude-opus-5-5, 06.10.2026); ключ — `idx` у `reports/m5_narratives/sample_ids.csv` | `research/06_narratives/load_claude_labels.py` |

Еталонні мітки джерел — **зовнішні** (білий список ІМІ, переліки СБУ/РНБО), не наші оцінки.

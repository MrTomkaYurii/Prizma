#!/usr/bin/env bash
# Черга кроку 10 після оцінювання статей (articles_scores_v1): чекає, доки оцінювання завершиться,
# далі — перевірка перенесення (етап 5–6), мовні пари сайтів (етап 7), нова база застосунку з повними оцінками.
# Запуск із кореня репозиторію:  bash research/10_online_media/after_scoring.sh
set -u
PY=C:/prizma/.venv/Scripts/python.exe
LOG=C:/prizma/data/web/after_scoring.log
SUM=reports/m10_online_media/articles_scores_v1/summary.json
start=$(date +%s)
echo "$(date '+%F %T') чекаю завершення оцінювання…" >> "$LOG"
# summary.json пишеться наприкінці score_articles.py — чекаємо, доки він стане новішим за момент старту черги
until [ -f "$SUM" ] && [ "$(stat -c %Y "$SUM")" -gt "$start" ]; do sleep 120; done
echo "$(date '+%F %T') оцінювання завершено" >> "$LOG"
$PY research/10_online_media/transfer_eval.py --run transfer_eval_v1 --scores articles_scores_v1 --score-missing >> "$LOG" 2>&1
$PY research/10_online_media/site_lang_pairs.py --run site_lang_pairs_v1 --scores articles_scores_v1 >> "$LOG" 2>&1
$PY research/08_app/export_web_factcheck.py --scores articles_scores_v1 --threshold 0.88 --min-overlap 0.6 >> "$LOG" 2>&1
echo "$(date '+%F %T') черга кроку 10 завершена" >> "$LOG"
# крок 11: кандидатні пари «твердження ↔ пост» для розмітки (e5 на GPU)
$PY research/11_factcheck/make_pairs.py --run claim_pairs_v1 --n 300 >> "$LOG" 2>&1
echo "$(date '+%F %T') пари для крок 11 готові" >> "$LOG"

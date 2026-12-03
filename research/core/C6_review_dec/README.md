# C6. Перевірки за рецензією (грудень 2026)

Відповідь на внутрішню рецензію (`ДИПЛОМ/5_Рецензія/Внутрішня/`) за планом `thesis/docx/План_правок_за_рецензією.docx`.
Правила рішень записано **до розрахунків** у [`PREREG.md`](PREREG.md) (коміт e3dc0dc, 03.12.2026); там само — розділ «Результати».
Нічого не навчає.

| Скрипт | Що робить | Звіт |
|---|---|---|
| `review_dec_corpus.py` | Корпус Telegram: розклад поправки на подію (R1, R2), групи в межах мови (R7), регресія Ферта (R8), негативний контроль (R9), склад подій H1′/H2′ (R14, R15), стійкість до складу бази (R16), мовне зміщення групування подій (R17), шкала логітів (R18), events_v3 | `reports/m3_sqi_e/review_dec_corpus_v2/` (v1 — без розширеного R9 і R14b) |
| `review_dec_gpu.py` | NLLB-переклади й сирі логіти обох детекторів фолду 0: зворотний переклад, нейтральні пости тесту, природні пари, M2M, вибірка 20 каналів, двомовні канали | `reports/m1_translation/review_dec_gpu_v1/` (тексти корпусу — у `PRIZMA_HOME/cache/review_dec/`) |
| `review_dec_analysis.py` | Детектор: базові лінії А/Б (R5), калібрування за мовами (R6), H4 на OOF / Public / фолдах, ансамбль і M1′ на OOF / Public; з `--gpu-run` — R3, R4, R10–R13 | `reports/m1_translation/review_dec_analysis_v1/` (`…_cpu_v1` — лише частина без GPU) |

Також: `research/core/C2_sqi_e/h6_selectivity.py --events-run events_v3` → `reports/m3_sqi_e/h6_selectivity_v3_events_v3/`.

```powershell
C:\prizma\.venv\Scripts\python.exe research/core/C6_review_dec/review_dec_corpus.py --run review_dec_corpus_v2
C:\prizma\.venv\Scripts\python.exe research/core/C6_review_dec/review_dec_gpu.py --run review_dec_gpu_v1
C:\prizma\.venv\Scripts\python.exe research/core/C6_review_dec/review_dec_analysis.py --run review_dec_analysis_v1 --gpu-run review_dec_gpu_v1
```

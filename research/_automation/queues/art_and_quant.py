"""Черга після навчання gemma2_2b_lora_art_v1: оцінка «до / після» на статтях → перевірка int8 для VPS →
(лише якщо нова модель пройшла правило) переоцінювання всіх статей новою моделлю і нова база застосунку.

    python research/_automation/run_queue.py research/_automation/queues/art_and_quant.py
"""
import json

from run_queue import ROOT, Step  # noqa: F401


def adopted():
    f = ROOT / "reports" / "m10_online_media" / "art_model_eval_v1" / "metrics.json"
    if not f.exists():
        return False, "немає звіту art_model_eval_v1"
    d = json.loads(f.read_text(encoding="utf-8"))["decision"]
    return d["adopt_new"], f"рішення: {d}"


STEPS = [
    Step(name="Оцінка донавчання на статтях (art_model_eval_v1)",
         cmd=["research/10_online_media/art_model_eval.py", "--run", "art_model_eval_v1"]),
    Step(name="Перевірка int8 на процесорі (quant_eval_v1)",
         cmd=["research/08_app/quant_eval.py", "--run", "quant_eval_v1", "--tech-run", "auto"],
         gate=adopted, on_gate_fail="skip_next_group", optional=True),
    Step(name="Переоцінювання статей новою моделлю (articles_scores_art_v1, спершу найсвіжіші)",
         cmd=["research/10_online_media/score_articles.py", "--run", "articles_scores_art_v1", "--newest",
              "--tech-model", "gemma2_2b_lora_art_v1"], group="rescore"),
    Step(name="Нова база застосунку зі статтями нової моделі",
         cmd=["research/08_app/export_web_factcheck.py", "--scores", "articles_scores_art_v1",
              "--diffusion", "diffusion_graph_v2"], group="rescore"),
]

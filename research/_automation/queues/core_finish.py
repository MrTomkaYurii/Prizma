"""Черга «Завершити ядро»: незалежний перекладач (H3/H4), залишок мови в межах каналу (H5), стійкість до детектора.

    python research/_automation/run_queue.py research/_automation/queues/core_finish.py
"""
import json
from pathlib import Path

from run_queue import ROOT, Step  # noqa: F401  (run_queue підвантажує цей файл)

TITLE = "Завершення ядра: перекладач M2M-100, H5 у межах каналу, стійкість до детектора"
TR = ROOT / "reports" / "m1_translation"
C3 = "research/core/C3_translation_test/translation_test.py"
C5 = "research/core/C5_residual_ablations"


def _mean_abs_delta(run):
    m = json.loads((TR / run / "metrics.json").read_text(encoding="utf-8"))
    return (abs(m["telegram_uk_to_ru"]["mean_delta_k1"]) + abs(m["telegram_ru_to_uk"]["mean_delta_k1"])) / 2


def gate_m2m():
    """H4 має відтворитись з незалежним перекладачем: |Δk1| моделі з перекладами помітно менший, ніж у бази."""
    b, a = _mean_abs_delta("translation_m2m_base"), _mean_abs_delta("translation_m2m_aug")
    return a <= 0.7 * b, f"M2M-100: середній |Δk1| Telegram база {b:.3f} → + переклади {a:.3f}"


def gate_h5():
    p = ROOT / "reports" / "m3_sqi_e" / "h5_within_channel_gemma2_2b_lora_aug_v1_nllb.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    o, c, l = m["gap_orig"], m["gap_content"], m["gap_language"]
    return True, (f"у межах каналу: розрив {o['mean']:+.3f} = зміст {c['mean']:+.3f} {c['ci90']} + мова "
                  f"{l['mean']:+.3f} {l['ci90']}")


STEPS = [
    # --- H3/H4 з другим, незалежним перекладачем (ті самі тексти, нові переклади M2M-100) ---
    Step("Тест перекладу M2M-100: база", [C3, "--reuse-pairs", "reports/m1_translation/translation_v1/pairs.csv",
         "--retranslate", "--mt", "m2m100", "--model-run", "gemma2_2b_lora_v1", "--run", "translation_m2m_base"]),
    Step("Тест перекладу M2M-100: + переклади (ті самі пари)", [C3, "--reuse-pairs",
         "reports/m1_translation/translation_m2m_base/pairs.csv", "--model-run", "gemma2_2b_lora_aug_v1",
         "--run", "translation_m2m_aug"], gate=gate_m2m, on_gate_fail="continue"),
    Step("Тест перекладу NLLB: + переклади, калібрування з 5 фолдів", [C3, "--reuse-pairs",
         "reports/m1_translation/translation_v1/pairs.csv", "--model-run", "gemma2_2b_lora_aug_v1",
         "--run", "translation_v1_aug"]),
    # --- H5: залишковий мовний ефект у межах двомовних каналів ---
    Step("H5 у межах каналу: + переклади", [f"{C5}/h5_within_channel.py", "--model-run", "gemma2_2b_lora_aug_v1"],
         gate=gate_h5, on_gate_fail="continue"),
    Step("H5 у межах каналу: база", [f"{C5}/h5_within_channel.py", "--model-run", "gemma2_2b_lora_v1"]),
    # --- стійкість висновків до детектора ---
    Step("Оцінка постів XLM-R (стійкість)", ["research/04_index_sqi/score_posts_other.py", "--detector", "xlmr"]),
    Step("Абляції SQI-E з TF-IDF і XLM-R", [f"{C5}/sqi_e_ablations.py", "--models", "baseline_tfidf_fold0",
         "xlmr_large_v1_fold0", "--run", "ablations_detectors"]),
]

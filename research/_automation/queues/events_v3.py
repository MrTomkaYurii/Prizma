"""Черга «Мовно-нейтральні події»: events_v3 (центрування ембедінгів за мовою) → SQI-E → H6 → природні пари.

    python research/_automation/run_queue.py research/_automation/queues/events_v3.py

Поріг 0,60 підібрано перебором (15.10.2026): частка постів у багатоджерельних подіях ≈ 57 % (як у events_v2 з порогом
0,92), а двомовних серед багатоджерельних подій ≈ 43 % замість 25 %.
"""
import json

from run_queue import ROOT, Step  # noqa: F401

TITLE = "Мовно-нейтральні події events_v3 і перерахунок SQI-E та H6"
C2 = "research/core/C2_sqi_e"


def gate_sqi():
    m = json.loads((ROOT / "reports" / "m3_sqi_e" / "sqi_e_v4_events_v3" / "metrics.json").read_text(encoding="utf-8"))
    return True, (f"AUC {m['H2_auc_raw']} → {m['H2_auc_event_adjusted']}; мова {m['H5_language_effect_raw']['coef']} → "
                  f"{m['H5_language_effect_adjusted']['coef']}; група {m['H5_group_effect_adjusted']['coef']}")


def gate_h6():
    m = json.loads((ROOT / "reports" / "m3_sqi_e" / "h6_selectivity_v3" / "metrics.json").read_text(encoding="utf-8"))
    return True, (f"замовчування за мовою {m['omission_by_main_lang']}; AUC без контролю {m['auc_omission']}, "
                  f"з контролем {m['auc_omission_lang']}")


STEPS = [
    Step("Події events_v3 (мовне центрування, поріг 0,60)",
         ["research/core/C1_events/build_events.py", "--run", "events_v3", "--lang-center", "--threshold", "0.60"]),
    Step("SQI-E на events_v3 (Gemma + переклади)",
         [f"{C2}/compute_sqi_e.py", "--events-run", "events_v3", "--mode", "lang_balanced", "--k", "3",
          "--model-tag", "gemma2_2b_lora_aug_v1_fold0", "--run", "sqi_e_v4_events_v3"], gate=gate_sqi, on_gate_fail="continue"),
    Step("SQI-E на events_v3 (Gemma база, для порівняння)",
         [f"{C2}/compute_sqi_e.py", "--events-run", "events_v3", "--mode", "lang_balanced", "--k", "3",
          "--model-tag", "gemma2_2b_lora_v1_fold0", "--run", "sqi_e_v4_events_v3_base"]),
    Step("H6 на events_v3", [f"{C2}/h6_selectivity.py", "--events-run", "events_v3", "--run", "h6_selectivity_v3"],
         gate=gate_h6, on_gate_fail="continue"),
    Step("Природні пари на events_v3", ["research/core/C3_translation_test/natural_pairs.py", "--events-run", "events_v3",
                                       "--run", "natural_pairs_v3_events_v3"]),
]

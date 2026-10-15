"""Черга «H4 для моделі підсвітки»: перенесення розмітки в переклади → навчання з перекладами → тест мовного ярлика.

    python research/_automation/run_queue.py research/_automation/queues/spans_h4.py
"""
import json

from run_queue import ROOT, Step  # noqa: F401

TITLE = "H4 для моделі підсвітки: донавчання на перекладах з перенесеною розміткою"
REP = ROOT / "reports" / "m1_spans"


def gate_projection():
    m = json.loads((REP / "projection_v1.json").read_text(encoding="utf-8"))
    ok = m["spans_projected_share"] >= 0.7
    return ok, f"перенесено {m['spans_projected_share']:.0%} фрагментів; частка символів {m['char_share_src']} → {m['char_share_tgt']}"


def gate_quality():
    b = json.loads((REP / "spans_xlmr_v1" / "metrics.json").read_text(encoding="utf-8"))
    a = json.loads((REP / "spans_xlmr_aug_v1" / "metrics.json").read_text(encoding="utf-8"))
    d = a["test_private_char_f1_micro"] - b["test_private_char_f1_micro"]
    return d >= -0.01, (f"char-F1 Private {b['test_private_char_f1_micro']} → {a['test_private_char_f1_micro']} ({d:+.3f}); "
                        f"uk {b['test_uk_char_f1_micro']} → {a['test_uk_char_f1_micro']}, ru {b['test_ru_char_f1_micro']} → {a['test_ru_char_f1_micro']}")


def gate_bias():
    b = json.loads((REP / "spans_lang_v1" / "metrics.json").read_text(encoding="utf-8"))
    a = json.loads((REP / "spans_lang_aug_v1" / "metrics.json").read_text(encoding="utf-8"))
    k = "natural_pairs_0.93"
    return True, (f"природні пари: частка підсвічених ru − uk {b[k]['mean_share_ru_minus_uk']} → {a[k]['mean_share_ru_minus_uk']}; "
                  f"Telegram uk→ru {b['translation_telegram_uk_to_ru']['mean_delta_share']} → {a['translation_telegram_uk_to_ru']['mean_delta_share']}")


STEPS = [
    Step("Перенесення розмітки фрагментів у переклади", ["research/02_spans/project_translations.py"],
         gate=gate_projection, on_gate_fail="stop"),
    Step("Модель підсвітки з перекладами (5 фолдів)", ["research/02_spans/train_spans.py", "--run", "spans_xlmr_aug_v1",
                                                     "--augment-translations"], gate=gate_quality, on_gate_fail="continue"),
    Step("Тест мовного ярлика нової моделі", ["research/02_spans/spans_language_test.py", "--model-run", "spans_xlmr_aug_v1",
                                             "--run", "spans_lang_aug_v1"], gate=gate_bias, on_gate_fail="continue"),
]

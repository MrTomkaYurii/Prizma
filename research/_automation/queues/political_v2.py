"""Черга «політичний шар v2»: класифікатор мішені й тону на розширеній розмітці Claude (1 136 постів) з перекладами,
усі 5 фолдів → ансамбль фолдів на всіх постах → тест мовного ярлика → індекс асиметрії k3.

    python research/_automation/run_queue.py research/_automation/queues/political_v2.py
"""
import json

from run_queue import ROOT, Step  # noqa: F401

TITLE = "Політичний шар v2: мішень і тон на 1 136 постах, ансамбль 5 фолдів"
REP = ROOT / "reports" / "m7_political"
RUN = "targets_xlmr_claude_aug_v2"
TAG = f"{RUN}_ens"


def gate_train():
    a = json.loads((REP / "targets_xlmr_claude_aug_v1" / "metrics.json").read_text(encoding="utf-8"))
    b = json.loads((REP / RUN / "metrics.json").read_text(encoding="utf-8"))
    ka, kb = a["author_ensemble"]["scores"], b["author_ensemble"]["scores"]
    keys = [k for k in ["relevant_f1", "actor_tone_macro_f1", "narratives_macro_f1", "composite"] if k in kb]
    return True, "проти автора (ансамбль): " + "; ".join(f"{k} {ka.get(k)} → {kb[k]}" for k in keys)


def gate_lang():
    a = json.loads((REP / "targets_lang_aug_v1" / "metrics.json").read_text(encoding="utf-8"))["metrics"]
    b = json.loads((REP / "targets_lang_aug_v2" / "metrics.json").read_text(encoding="utf-8"))["metrics"]
    return True, "ru − uk на природних парах: " + "; ".join(
        f"{k} {a[k].get('mean')} → {b[k].get('mean')}" for k in ["relevant_p", "neg_sum", "neg_target_bin"] if k in b)


STEPS = [
    Step("Класифікатор мішені й тону з перекладами (5 фолдів, усі ваги)",
         ["research/07_political_layer/train_targets.py", "--run", RUN, "--labels", "labels_claude_v3",
          "--augment-translations", "--save-all-folds"], gate=gate_train, on_gate_fail="continue"),
    Step("Оцінювання всіх постів ансамблем фолдів",
         ["research/07_political_layer/score_targets.py", "--model-run", RUN, "--ensemble"]),
    Step("Тест мовного ярлика", ["research/07_political_layer/targets_language_test.py", "--run", "targets_lang_aug_v2",
                                 "--model", TAG], gate=gate_lang, on_gate_fail="continue"),
    Step("Індекс асиметрії k3", ["research/07_political_layer/asymmetry.py", "--run", "asymmetry_aug_v2", "--model", TAG]),
]

"""Усі моделі ПРИЗМИ в одному процесі: завантажуються один раз і аналізують нові тексти.

Ті самі моделі, пороги й калібрування, що й у базі застосунку (research/08_app/export_app_db.py):
  • техніки — Gemma 2-2B + LoRA з перекладами (`gemma2_2b_lora_aug_v1`, фолд 0), Платт і пороги з OOF;
  • фрагменти підсвітки — XLM-R (`spans_xlmr_aug_v1`, фолд 0), поріг з metrics.json;
  • політичний шар — XLM-R (`targets_xlmr_claude_aug_v2`), середнє 5 фолдів.
Результат `analyze()` — словники в форматі таблиці `news` бази застосунку.
"""
from __future__ import annotations

import json
import threading
import time

import numpy as np
import torch

from prizma.annotate.political import ACTORS, NARRATIVES
from prizma.config import MODELS_DIR, REPORTS_DIR
from prizma.data import unlp
from prizma.text import infer
from prizma.text import spans as S

TECH_MODEL = "gemma2_2b_lora_aug_v1"
SPAN_MODEL = "spans_xlmr_aug_v1"
TARGET_RUN = "targets_xlmr_claude_aug_v2"
REL_TH, TARGET_TH, NARR_SHOW = 0.7, 0.5, 0.6
ACTOR_NAMES = {"A1": "Президент і ОП", "A2": "Уряд і держоргани", "A3": "Рада й політики", "A4": "Сили оборони / ТЦК",
               "A5": "Правоохоронці й суди", "A6": "Суспільство", "A7": "США", "A8": "ЄС і НАТО",
               "A9": "Росія", "A10": "Інші держави"}


class Models:
    def __init__(self, log=print):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.lock = threading.Lock()  # GPU — по одному запиту за раз
        t0 = time.time()
        post = json.loads((REPORTS_DIR / "m1_text" / "postprocess_Gemma_2-2B_plus_LoRA.json").read_text(encoding="utf-8"))
        self.techniques = post["techniques"]
        z = np.load(REPORTS_DIR / "m1_text" / TECH_MODEL / "logits.npz")
        self.calib, self.th = infer.calibration_from_oof(z["oof"], unlp.load().y_train)
        log("Завантаження Gemma (техніки)…")
        self.g_tok, self.g_model = infer.load_gemma(self.device, run=TECH_MODEL)

        log("Завантаження моделі підсвітки…")
        from transformers import AutoModelForTokenClassification, AutoTokenizer
        self.span_th = json.loads((REPORTS_DIR / "m1_spans" / SPAN_MODEL / "metrics.json").read_text(encoding="utf-8"))["threshold"]
        path = MODELS_DIR / "m1_spans" / SPAN_MODEL / "model_fold0"
        self.s_tok = AutoTokenizer.from_pretrained(path)
        self.s_model = AutoModelForTokenClassification.from_pretrained(path).to(self.device).eval()
        self.s_cfg = S.SpanConfig()

        log("Завантаження політичного шару (5 фолдів)…")
        from prizma.service._targets import TargetModel, predict
        self._predict = predict
        mdir = MODELS_DIR / "m7_political" / TARGET_RUN
        cfg = json.loads((mdir / "config.json").read_text(encoding="utf-8"))
        self.t_tok = AutoTokenizer.from_pretrained(cfg["model_name"])
        self.t_max = cfg["max_len"]
        self.t_model = TargetModel(cfg["model_name"], grad_ckpt=False).to(self.device).eval()
        self.t_states = [torch.load(w, map_location="cpu") for w in sorted(mdir.glob("fold*.pt"))]
        log(f"Моделі готові за {time.time() - t0:.0f} с ({self.device}, фолдів політичного шару: {len(self.t_states)})")

    @property
    def version(self) -> dict:
        return {"techniques": f"{TECH_MODEL}_fold0", "spans": f"{SPAN_MODEL}_fold0", "targets": f"{TARGET_RUN}_ens"}

    @torch.inference_mode()
    def analyze(self, texts: list[str]) -> list[dict]:
        if not texts:
            return []
        with self.lock:
            P = infer.score(texts, self.g_tok, self.g_model, self.calib, self.device, batch=8)
            probs = S.predict_char_probs(self.s_model, self.s_tok, texts, self.s_cfg, self.device, self.device.type == "cuda")
            spans = S.probs_to_spans(texts, probs, self.span_th)
            enc = self.t_tok(texts, truncation=True, max_length=self.t_max)
            outs = []
            for st in self.t_states:
                self.t_model.load_state_dict(st)
                outs.append(self._predict(self.t_model, enc, list(range(len(texts))), 16, self.t_tok.pad_token_id,
                                          self.device, self.device.type == "cuda"))
            pr, pn, pa = (sum(o[j] for o in outs) / len(outs) for j in range(3))
        res = []
        for i, t in enumerate(texts):
            det = [x for k, x in enumerate(self.techniques) if P[i, k] >= self.th[k]]
            tg = []
            for k, ac in enumerate(ACTORS):
                none, neg, neu, pos = map(float, pa[i, k])
                if none < TARGET_TH:
                    tone = max([("neg", neg), ("neu", neu), ("pos", pos)], key=lambda x: x[1])[0]
                    tg.append({"actor": ac, "name": ACTOR_NAMES[ac], "tone": tone, "p": round(1 - none, 3)})
            narr = [{"code": n, "p": round(float(pn[i, k]), 3)} for k, n in enumerate(NARRATIVES) if pn[i, k] >= NARR_SHOW]
            res.append({
                "lang": unlp.guess_lang(t),
                "techniques": {x: round(float(P[i, k]), 4) for k, x in enumerate(self.techniques)},
                "detected": det, "k1": float(P[i].max()),
                "spans": [[int(s), int(e)] for s, e in spans[i]],
                "relevant_p": float(pr[i]), "narr_p": float(pn[i].max()),
                "narratives": narr, "targets": tg,
            })
        return res

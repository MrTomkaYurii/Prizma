"""Усі моделі ПРИЗМИ в одному процесі: завантажуються один раз і аналізують нові тексти.

Ті самі моделі, пороги й калібрування, що й у базі застосунку (research/08_app/export_app_db.py):
  • техніки — Gemma 2-2B + LoRA з перекладами (`gemma2_2b_lora_aug_v1`, фолд 0), Платт і пороги з OOF;
    для статей сайтів — другий LoRA-адаптер на тій самій базі Gemma (`gemma2_2b_lora_art_v1`, рішення автора 21.10.2026):
    обидва адаптери в пам'яті, перемикаються `set_adapter` (Gemma не завантажується двічі), калібрування — своє в кожного;
  • фрагменти підсвітки — XLM-R (`spans_xlmr_aug_v1`, фолд 0), поріг з metrics.json;
  • політичний шар — XLM-R (`targets_xlmr_claude_aug_v2`), середнє 5 фолдів.
Результат `analyze()` — словники в форматі таблиці `news` бази застосунку.
"""
from __future__ import annotations

import json
import os
import threading
import time

import numpy as np
import torch

from prizma.annotate.political import ACTORS, NARRATIVES
from prizma.config import MODELS_DIR, REPORTS_DIR
from prizma.data import unlp
from prizma.text import infer
from prizma.text import spans as S

TECH_MODEL = os.environ.get("PRIZMA_TECH_MODEL", "gemma2_2b_lora_aug_v1")  # змінна середовища — для перевірки нових моделей
ART_MODEL = os.environ.get("PRIZMA_ART_MODEL", "gemma2_2b_lora_art_v1")    # техніки в абзацах статей сайтів
SPAN_MODEL = "spans_xlmr_aug_v1"
TARGET_RUN = "targets_xlmr_claude_aug_v2"
REL_TH, TARGET_TH, NARR_SHOW = 0.7, 0.5, 0.6
ACTOR_NAMES = {"A1": "Президент і ОП", "A2": "Уряд і держоргани", "A3": "Рада й політики", "A4": "Сили оборони / ТЦК",
               "A5": "Правоохоронці й суди", "A6": "Суспільство", "A7": "США", "A8": "ЄС і НАТО",
               "A9": "Росія", "A10": "Інші держави"}


class Models:
    def __init__(self, log=print, article_model: str | None = None):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.lock = threading.Lock()  # GPU — по одному запиту за раз
        t0 = time.time()
        post = json.loads((REPORTS_DIR / "m1_text" / "postprocess_Gemma_2-2B_plus_LoRA.json").read_text(encoding="utf-8"))
        self.techniques = post["techniques"]
        y = unlp.load().y_train
        z = np.load(REPORTS_DIR / "m1_text" / TECH_MODEL / "logits.npz")
        self.calib, self.th = infer.calibration_from_oof(z["oof"], y)
        log("Завантаження Gemma (техніки)…")
        self.g_tok, self.g_model = infer.load_gemma(self.device, run=TECH_MODEL)
        # адаптер «post» — для постів Telegram і аналізу тексту; «article» — для абзаців статей (якщо задано)
        self.heads = {"post": ("default", TECH_MODEL, self.calib, self.th)}
        if article_model and article_model != TECH_MODEL:
            log(f"Другий LoRA-адаптер для статей ({article_model})…")
            self.g_model.load_adapter(str(MODELS_DIR / "m1_text" / article_model / "model_fold0"), adapter_name="article")
            self.g_model.to(self.device).eval()
            za = np.load(REPORTS_DIR / "m1_text" / article_model / "logits.npz")
            self.heads["article"] = ("article", article_model, *infer.calibration_from_oof(za["oof"], y))
        elif article_model:
            self.heads["article"] = self.heads["post"]
        self.g_model.set_adapter("default")

        log("Завантаження моделі підсвітки…")
        from transformers import AutoModelForTokenClassification, AutoTokenizer
        self.span_th = json.loads((REPORTS_DIR / "m1_spans" / SPAN_MODEL / "metrics.json").read_text(encoding="utf-8"))["threshold"]
        path = MODELS_DIR / "m1_spans" / SPAN_MODEL / "model_fold0"
        self.s_tok = AutoTokenizer.from_pretrained(path)
        self.s_model = AutoModelForTokenClassification.from_pretrained(path).to(self.device).eval()
        # XLM-R на GPU — у bf16: рахується й так в autocast bf16, а ваги вдвічі менші (≈ −1 ГБ відеопам'яті)
        if self.device.type == "cuda":
            self.s_model = self.s_model.to(torch.bfloat16)
        self.s_cfg = S.SpanConfig()

        log("Завантаження політичного шару (5 фолдів)…")
        from prizma.service._targets import TargetModel, predict
        self._predict = predict
        mdir = MODELS_DIR / "m7_political" / TARGET_RUN
        cfg = json.loads((mdir / "config.json").read_text(encoding="utf-8"))
        self.t_tok = AutoTokenizer.from_pretrained(cfg["model_name"])
        self.t_max = cfg["max_len"]
        self.t_model = TargetModel(cfg["model_name"], grad_ckpt=False).to(self.device).eval()
        if self.device.type == "cuda":  # те саме для політичного шару (ваги фолдів при завантаженні приводяться до bf16)
            self.t_model = self.t_model.to(torch.bfloat16)
        # ваги 5 фолдів тримаються в оперативній пам'яті: на GPU модель у bf16, тож і копії одразу приводимо до bf16
        # (≈ 5,5 ГБ замість 11 ГБ; результат той самий, бо load_state_dict однаково приводить до типу моделі)
        def fold(path):
            sd = torch.load(path, map_location="cpu", mmap=True)
            half = self.device.type == "cuda"
            return {k: v.to(torch.bfloat16) if half and v.is_floating_point() else v.clone() for k, v in sd.items()}

        self.t_states = [fold(w) for w in sorted(mdir.glob("fold*.pt"))]
        log(f"Моделі готові за {time.time() - t0:.0f} с ({self.device}, фолдів політичного шару: {len(self.t_states)})")

    @property
    def version(self) -> dict:
        v = {"techniques": f"{TECH_MODEL}_fold0", "spans": f"{SPAN_MODEL}_fold0", "targets": f"{TARGET_RUN}_ens"}
        if "article" in self.heads:
            v["techniques_articles"] = f"{self.heads['article'][1]}_fold0"
        return v

    def _use(self, kind: str):
        """Вмикає LoRA-адаптер технік для `kind` ('post' / 'article') і повертає його (Платт, пороги). Під self.lock."""
        name, _, calib, th = self.heads[kind]
        if self.g_model.active_adapter != name:
            self.g_model.set_adapter(name)
        return calib, th

    enable_spans = True      # пульт суперадміна: вимкнено — пости без фрагментів підсвітки
    enable_political = True  # пульт: вимкнено — без політичного шару (мішені, тон, наративи)
    ATTR_MIN = 0.3  # фрагменту приписуємо техніку, лише якщо модель оцінює її на його реченні ≥ 0,3

    @staticmethod
    def _sentence(text: str, s: int, e: int) -> str:
        """Речення (до розділового знака чи нового рядка), що містить фрагмент [s, e)."""
        stops = ".!?\n"
        a = max(text.rfind(c, 0, s) for c in stops) + 1
        ends = [i for i in (text.find(c, e) for c in stops) if i != -1]
        b = min(ends) + 1 if ends else len(text)
        return text[a:b].strip() or text[s:e]

    @torch.inference_mode()
    def attribute(self, texts: list[str], spans: list[list], detected: list[list[str]], kind: str = "post") -> list[list]:
        """Техніка для кожного фрагмента підсвітки: модель технік (Gemma) оцінює речення з фрагментом, обираємо
        найімовірнішу серед технік, виявлених у всьому пості. Повертає фрагменти як [s, e] або [s, e, код]."""
        jobs = [(i, j, self._sentence(texts[i], sp[0], sp[1]))
                for i, sps in enumerate(spans) if detected[i] for j, sp in enumerate(sps)]
        out = [[list(sp[:2]) for sp in sps] for sps in spans]
        if not jobs:
            return out
        calib, _ = self._use(kind)
        P = infer.score([t for _, _, t in jobs], self.g_tok, self.g_model, calib, self.device, batch=16, max_len=256)
        idx = {x: k for k, x in enumerate(self.techniques)}
        for (i, j, _), p in zip(jobs, P):
            best = max(detected[i], key=lambda c: p[idx[c]])
            if p[idx[best]] >= self.ATTR_MIN:
                out[i][j] = [out[i][j][0], out[i][j][1], best]
        return out

    @staticmethod
    def sentences(text: str) -> list[tuple[int, int]]:
        """Межі речень [s, e) — до розділового знака чи нового рядка (як _sentence), без порожніх і зовсім коротких."""
        out, a = [], 0
        for i, ch in enumerate(text + "\n"):
            if ch in ".!?\n":
                s, e = a, min(i + 1, len(text))
                while s < e and text[s].isspace():
                    s += 1
                if e - s >= 12:
                    out.append((s, e))
                a = i + 1
        return out

    @torch.inference_mode()
    def localize(self, text: str, detected: list[str], kind: str = "post", max_per: int = 3) -> dict:
        """Де саме в тексті кожна знайдена техніка: модель технік (Gemma) оцінює КОЖНЕ речення; техніці дістаються
        речення, де її ймовірність не нижча за поріг рішення цієї техніки (до max_per найсильніших). Техніка без таких
        речень — «у тексті загалом» (порожній список). Викликається на вимогу, коли новину відкрили (не в потоці)."""
        sents = self.sentences(text)
        if not detected or not sents:
            return {c: [] for c in detected}
        with self.lock:
            calib, th = self._use(kind)
            P = infer.score([text[s:e] for s, e in sents], self.g_tok, self.g_model, calib, self.device, batch=16, max_len=256)
        idx = {x: k for k, x in enumerate(self.techniques)}
        res = {}
        for c in detected:
            k = idx[c]
            hits = sorted(((float(P[j, k]), s, e) for j, (s, e) in enumerate(sents) if P[j, k] >= th[k]), reverse=True)[:max_per]
            res[c] = [[s, e, round(p, 3)] for p, s, e in sorted(hits, key=lambda x: x[1])]
        return res

    @torch.inference_mode()
    def political(self, texts: list[str]) -> list[dict]:
        """Лише політичний шар (ансамбль 5 фолдів): relevant_p і мішені з тоном — для лідів статей (заголовок + 1 000
        символів; рішення article_targets_eval_v1: лід узгоджується з розміткою краще за max по абзацах)."""
        if not texts:
            return []
        with self.lock:
            enc = self.t_tok(texts, truncation=True, max_length=self.t_max)
            outs = []
            for st in self.t_states:
                self.t_model.load_state_dict(st)
                outs.append(self._predict(self.t_model, enc, list(range(len(texts))), 16, self.t_tok.pad_token_id,
                                          self.device, self.device.type == "cuda"))
            pr, _, pa = (sum(o[j] for o in outs) / len(outs) for j in range(3))
        res = []
        for i in range(len(texts)):
            tg = []
            for k, ac in enumerate(ACTORS):
                none, neg, neu, pos = map(float, pa[i, k])
                if none < TARGET_TH:
                    tone = max([("neg", neg), ("neu", neu), ("pos", pos)], key=lambda x: x[1])[0]
                    tg.append({"actor": ac, "name": ACTOR_NAMES[ac], "tone": tone, "p": round(1 - none, 3)})
            res.append({"relevant_p": float(pr[i]), "targets": tg})
        return res

    def analyze(self, texts: list[str], kind: str = "post", on_stage=None) -> list[dict]:
        """kind = 'post' — пости й довільний текст (модель технік для постів); 'article' — абзаци статей сайтів.
        on_stage(name) — повідомити, який етап зараз іде на GPU (techniques / spans / political) — для живого монітора."""
        if not texts:
            return []
        stage = on_stage or (lambda _: None)
        with self.lock:
            calib, th = self._use(kind)
            stage("techniques")
            P = infer.score(texts, self.g_tok, self.g_model, calib, self.device, batch=8)
            det_all = [[x for k, x in enumerate(self.techniques) if P[i, k] >= th[k]] for i in range(len(texts))]
            if self.enable_spans:
                stage("spans")
                probs = S.predict_char_probs(self.s_model, self.s_tok, texts, self.s_cfg, self.device, self.device.type == "cuda")
                spans = S.probs_to_spans(texts, probs, self.span_th)
                spans = self.attribute(texts, [[list(sp) for sp in x] for x in spans], det_all, kind)
                # у постах з техніками непоприсвоєні фрагменти позначаємо "" (уже оброблено)
                spans = [[x if len(x) == 3 or not det_all[i] else x + [""] for x in sp] for i, sp in enumerate(spans)]
            else:
                spans = [[] for _ in texts]
            if self.enable_political:
                stage("political")
                enc = self.t_tok(texts, truncation=True, max_length=self.t_max)
                outs = []
                for st in self.t_states:
                    self.t_model.load_state_dict(st)
                    outs.append(self._predict(self.t_model, enc, list(range(len(texts))), 16, self.t_tok.pad_token_id,
                                              self.device, self.device.type == "cuda"))
                pr, pn, pa = (sum(o[j] for o in outs) / len(outs) for j in range(3))
            else:  # «немає мішені» для всіх акторів, ймовірності політичності й наративів — нуль
                pr, pn = np.zeros(len(texts)), np.zeros((len(texts), len(NARRATIVES)))
                pa = np.zeros((len(texts), len(ACTORS), 4)); pa[..., 0] = 1.0
        res = []
        for i, t in enumerate(texts):
            det = det_all[i]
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
                "spans": [[int(x[0]), int(x[1])] + x[2:] for x in spans[i]],
                "relevant_p": float(pr[i]), "narr_p": float(pn[i].max()),
                "narratives": narr, "targets": tg,
            })
        return res

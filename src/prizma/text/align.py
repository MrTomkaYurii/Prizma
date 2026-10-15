"""Вирівнювання слів оригіналу й перекладу і перенесення символьної розмітки фрагментів (для аугментації моделі підсвітки).

Навіщо: модель фрагментів (spans) має мовний ярлик; щоб донавчити її на перекладах (як детектор технік, гіпотеза H4),
розмітку «які символи маніпулятивні» треба перенести з оригіналу в переклад. Маркери навколо фрагментів система перекладу
не зберігає, тому розмітку переносимо через вирівнювання слів.

Метод (на кшталт SimAlign): контекстні ембедінги слів із середнього шару багатомовного енкодера (XLM-R; вектор слова —
середнє його підтокенів), косинусна близькість усіх пар слів, штраф за віддаленість відносних позицій (uk і ru мають
майже однаковий порядок слів), **взаємно найкращий збіг** (intersection). Фрагмент оригіналу переноситься як суцільний
відрізок перекладу від першого до останнього слова, вирівняного зі словами фрагмента.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import torch

WORD = re.compile(r"\w+", re.UNICODE)


@dataclass
class AlignConfig:
    model_name: str = "xlm-roberta-large"
    layer: int = 16              # середні шари найкращі для вирівнювання (SimAlign)
    distortion: float = 0.3      # вага штрафу |i/n − j/m|
    window: int = 400            # токенів у вікні для довгих текстів
    stride: int = 200
    min_cover: float = 0.5       # частка слів фрагмента, що мають відповідник, — інакше фрагмент не переносимо
    max_stretch: float = 1.6     # перенесений відрізок не довший за 1,6 × слів оригіналу + 2


def words(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in WORD.finditer(text)]


class Aligner:
    def __init__(self, cfg: AlignConfig = AlignConfig(), device: str = "cuda"):
        from transformers import AutoModel, AutoTokenizer
        self.cfg, self.device = cfg, device
        self.tok = AutoTokenizer.from_pretrained(cfg.model_name)
        self.model = AutoModel.from_pretrained(cfg.model_name, output_hidden_states=True).to(device).eval()

    @torch.no_grad()
    def word_vectors(self, text: str) -> tuple[list[tuple[int, int]], np.ndarray]:
        ws = words(text)
        if not ws:
            return ws, np.zeros((0, 1), np.float32)
        enc = self.tok(text, return_offsets_mapping=True, add_special_tokens=False)
        ids, offs = enc["input_ids"], enc["offset_mapping"]
        H = None
        cnt = np.zeros(len(ids), np.float32)
        for st in range(0, max(1, len(ids)), self.cfg.stride):
            chunk = ids[st:st + self.cfg.window]
            x = torch.tensor([[self.tok.cls_token_id] + chunk + [self.tok.sep_token_id]], device=self.device)
            with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=self.device == "cuda"):
                h = self.model(input_ids=x).hidden_states[self.cfg.layer][0, 1:-1].float().cpu().numpy()
            if H is None:
                H = np.zeros((len(ids), h.shape[1]), np.float32)
            H[st:st + len(chunk)] += h; cnt[st:st + len(chunk)] += 1
            if st + self.cfg.window >= len(ids):
                break
        H /= np.maximum(cnt, 1)[:, None]
        # підтокени → слова (за перетином символьних позицій)
        W = np.zeros((len(ws), H.shape[1]), np.float32); n = np.zeros(len(ws))
        wi = 0
        for t, (s, e) in enumerate(offs):
            while wi < len(ws) and ws[wi][1] <= s:
                wi += 1
            if wi < len(ws) and s < ws[wi][1] and e > ws[wi][0]:
                W[wi] += H[t]; n[wi] += 1
        keep = n > 0
        W[keep] /= n[keep][:, None]
        W /= np.maximum(np.linalg.norm(W, axis=1, keepdims=True), 1e-6)
        return ws, W

    def align(self, src: str, tgt: str) -> tuple[list, list, dict[int, int]]:
        ws, A = self.word_vectors(src)
        wt, B = self.word_vectors(tgt)
        if not ws or not wt:
            return ws, wt, {}
        S = A @ B.T
        i = np.arange(len(ws))[:, None] / max(len(ws) - 1, 1); j = np.arange(len(wt))[None, :] / max(len(wt) - 1, 1)
        S = S - self.cfg.distortion * np.abs(i - j)
        fwd, bwd = S.argmax(1), S.argmax(0)
        return ws, wt, {a: int(b) for a, b in enumerate(fwd) if bwd[b] == a}

    def project(self, src: str, tgt: str, spans) -> tuple[list[tuple[int, int]], dict]:
        """Переносить символьні фрагменти src → tgt. Повертає фрагменти перекладу і статистику якості."""
        ws, wt, al = self.align(src, tgt)
        out, n_in, n_ok, cover = [], 0, 0, []
        for s, e in spans:
            s, e = int(s), int(e)
            idx = [k for k, (a, b) in enumerate(ws) if a < e and b > s]
            if not idx:
                continue
            n_in += 1
            tgt_idx = [al[k] for k in idx if k in al]
            c = len(tgt_idx) / len(idx); cover.append(c)
            if c < self.cfg.min_cover or (len(idx) <= 3 and c < 1.0):
                continue  # короткі фрагменти (1–3 слова) — лише якщо вирівняно кожне слово
            lo, hi = min(tgt_idx), max(tgt_idx)
            if hi - lo + 1 > self.cfg.max_stretch * len(idx) + 2:
                continue  # перенесений відрізок набагато довший за оригінал — хибне вирівнювання
            out.append((wt[lo][0], wt[hi][1])); n_ok += 1
        out = sorted(out)
        merged = []
        for a, b in out:  # злиття перетинів
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        return merged, {"spans_in": n_in, "spans_projected": n_ok, "mean_cover": float(np.mean(cover)) if cover else 0.0}

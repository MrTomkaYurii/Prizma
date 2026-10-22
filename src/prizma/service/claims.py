"""Пошук збігів «спростування ↔ пост/стаття» — ПРОТОТИП (крок 11, етап 7 живого конвеєра).

Одна точка входу `find_matches` — її викликають і пакетний експорт (research/08_app/export_web_factcheck.py), і живий
цикл сайтів (prizma.service.web_live). Метод прототипу: косинусна схожість ембедінгів multilingual-e5 твердження
й тексту (≥ threshold, поріг НЕ відкалібровано) + частка основ слів твердження в тексті (≥ min_overlap).
Крос-енкодер, що переробляється в research/11_factcheck, замінить тіло цієї функції — сигнатура лишається.
"""
from __future__ import annotations

import re
from typing import Callable

import numpy as np

FALSE_VERDICTS = {"фейк", "фотофейк", "відеофейк", "маніпуляція", "неправда", "манипуляция", "fake", "manipulation"}
STOP = set("який яка яке які що щоб також через після перед може можуть буде були було його свого своєї "
           "который которая которые что чтобы также после перед может могут будет были было его своего".split())
MODEL = "intfloat/multilingual-e5-base (прототип, поріг не відкалібровано)"
THRESHOLD, MIN_OVERLAP, POOL_CHARS = 0.88, 0.5, 1200


def stems(t: str) -> set[str]:
    """Основи змістових слів (перші 5 літер слів із ≥ 5 літер) — грубе зіставлення без морфології."""
    return {w[:5] for w in re.findall(r"[а-яіїєґё]{5,}", t.lower()) if w not in STOP}


def overlap(claim: str, text: str) -> float:
    """Частка основ твердження, що є в тексті: відрізняє «те саме твердження» від «та сама тема» (грубо, лише однією мовою)."""
    a = stems(claim)
    return len(a & stems(text)) / len(a) if a else 0.0


def candidates(refs: list[dict]) -> list[dict]:
    """Шукаємо лише для конкретних спростованих тверджень (вердикт «фейк» / «маніпуляція»), а не для аналітики."""
    return [r for r in refs if (r["verdict"] or "") in FALSE_VERDICTS and len(r["claim"]) >= 25]


def find_matches(refs: list[dict], pool: list[tuple], embed: Callable[[list[str]], np.ndarray],
                 threshold: float = THRESHOLD, min_overlap: float = MIN_OVERLAP, top: int = 10) -> list[dict]:
    """refs — спростування (id, claim, verdict, date); pool — [(news_id, date, text)] постів і статей;
    embed(texts) → нормовані ембедінги e5 (префікс «passage: », перші POOL_CHARS символів).
    Повертає [{ref_id, news_id, score, overlap, after}] — after: текст вийшов після спростування."""
    cand = candidates(refs)
    if not cand or not pool:
        return []
    q = embed([r["claim"] for r in cand])
    d = embed([t[:POOL_CHARS] for _, _, t in pool])
    S = q @ d.T
    out = []
    for qi, r in enumerate(cand):
        for j in np.argsort(-S[qi])[:top]:
            ov = overlap(r["claim"], pool[j][2])
            if S[qi, j] >= threshold and ov >= min_overlap:
                out.append({"ref_id": r["id"], "news_id": pool[j][0], "score": round(float(S[qi, j]), 4),
                            "overlap": round(ov, 3), "after": pool[j][1] > r["date"]})
    return out

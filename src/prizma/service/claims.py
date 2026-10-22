"""Пошук збігів «спростоване твердження ↔ пост / стаття» — правило етапу 5 кроку 11 (match_rule_v1).

Одна точка входу `find_matches` — її викликають живий цикл сайтів (prizma.service.web_live) і пакетний експорт
(research/08_app/export_web_factcheck.py). Метод той самий, що й у research/11_factcheck (nli_rerank.py → match_rule.py →
apply_matches.py), але для живого потоку:
  1) кандидати — top-k постів/статей за косинусом e5 (перші 800 символів, «passage: ») у вікні ± window_days від
     дати спростування;
  2) lex — частка IDF-ваги основ твердження, що є в тексті (рідкісні слова й числа важать більше);
  3) правило з reports/m11_factcheck/match_rule_v1/rule.json: lex ≥ 0,60 і e5 ≥ 0,90 (p_entail ≥ 0 — NLI не потрібна;
     точність на 200 розмічених парах 0,70 [0,53; 0,87]);
  4) позиція (stance): «debunk», якщо в тексті є маркери спростування, інакше «spread».
Відмінність від пакетного прогону: IDF рахується по пулу живого циклу (пости й статті бази застосунку за 60 днів),
а не по всьому корпусу Telegram і сайтів; форварди не виключаються.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime
from typing import Callable

import numpy as np

from prizma.config import REPORTS_DIR

FALSE_VERDICTS = {"фейк", "фотофейк", "відеофейк", "маніпуляція", "неправда", "манипуляция", "fake", "manipulation"}
RULE_RUN = "match_rule_v1"
DEFAULT_RULE = {"lex": 0.6, "p_entail": 0.0, "e5": 0.9}
E5_CHARS, LEX_CHARS = 800, 1200
MODEL = f"e5 + IDF-основи; правило {RULE_RUN} (lex ≥ 0,60, e5 ≥ 0,90); позиція — словник маркерів"
METHOD = "live_" + RULE_RUN

TOKEN = re.compile(r"[0-9]+|[^\W\d_]{3,}", re.U)
STOP = set("""для від про при так але або між щоб після через перед його їх цей який яка яке які було буде були може
можуть також вже ще лише тільки дуже понад того тому этот эта это эти был была были будет может также уже еще только очень
более того чтобы после через перед который которая которые фото відео видео медіа сми заявив заявил заявила україни украины
україні украине україна украина росії россии""".split())
DEBUNK = re.compile(r"фейк|fake|роспроп|пропагандист|дезінформ|дезинформ|спростува|опроверг|заперечи|опровер|брехн|неправд|"
                    r"нібито|якобы|вигада|выдума|ЦПД|маніпуляц|манипуляц", re.I)


def rule() -> dict:
    p = REPORTS_DIR / "m11_factcheck" / RULE_RUN / "rule.json"
    return json.loads(p.read_text(encoding="utf-8"))["rule"] if p.exists() else DEFAULT_RULE


def stems(text: str) -> set[str]:
    """Грубі основи: нижній регістр, слова ≥ 3 літер без стоп-слів, обрізані до 5 символів (uk/ru), числа як є."""
    out = set()
    for t in TOKEN.findall(text.lower()):
        if t.isdigit():
            out.add(t)
        elif t not in STOP:
            out.add(t[:5])
    return out


def build_idf(texts: list[str]) -> dict[str, float]:
    df = Counter()
    for t in texts:
        df.update(stems(t))
    n = len(texts)
    return {k: float(np.log((n + 1) / (v + 1))) for k, v in df.items()}


def lex(claim: str, text: str, idf: dict[str, float]) -> float:
    """Частка IDF-ваги основ твердження, що є в тексті (невідома основа — вага 12, як у nli_rerank.py)."""
    cs = stems(claim)
    w = sum(idf.get(x, 12.0) for x in cs)
    return sum(idf.get(x, 12.0) for x in cs & stems(text)) / w if w else 0.0


def candidates(refs: list[dict]) -> list[dict]:
    """Шукаємо лише для конкретних спростованих тверджень (вердикт «фейк» / «маніпуляція»), а не для аналітики."""
    return [r for r in refs if (r["verdict"] or "") in FALSE_VERDICTS and len(r["claim"]) >= 25]


def _day(d: str) -> float:
    return datetime.fromisoformat(d.replace("Z", "+00:00")).timestamp() / 86400 if d else 0.0


def find_matches(refs: list[dict], pool: list[tuple], embed: Callable[[list[str]], np.ndarray],
                 idf: dict[str, float] | None = None, rule_: dict | None = None, top: int = 10,
                 window_days: int = 60) -> list[dict]:
    """refs — спростування (id, claim, verdict, date); pool — [(news_id, date, text[, stance_text])] постів і статей
    (для статті text = назва + "\\n" + 600 символів, stance_text = назва + 1 500 символів — для маркерів спростування); embed(texts) → нормовані ембедінги e5 («passage: »);
    idf — з build_idf (за замовчуванням — по цьому ж пулу); rule_ — пороги {lex, e5} (за замовчуванням — rule.json).
    Повертає [{ref_id, news_id, score (= e5), overlap (= lex), after, stance, method}]."""
    cand = candidates(refs)
    if not cand or not pool:
        return []
    rl = {**DEFAULT_RULE, **(rule_ or rule())}
    raw = [p[2] or "" for p in pool]
    texts = [re.sub(r"\s+", " ", t) for t in raw]          # для lex — як у nli_rerank.py (e5 — по сирому тексту)
    idf = idf if idf is not None else build_idf(raw)
    q = embed([r["claim"] for r in cand])
    d = embed([t[:E5_CHARS] for t in raw])
    days = np.array([_day(p[1]) for p in pool])
    out = []
    for qi, r in enumerate(cand):
        idx = np.flatnonzero(np.abs(days - _day(r["date"])) <= window_days)
        if not len(idx):
            continue
        s = d[idx] @ q[qi]
        for j in idx[np.argsort(-s)[:top]]:
            e5 = float(d[j] @ q[qi])
            if e5 < rl["e5"]:
                continue
            lx = lex(r["claim"], texts[j][:LEX_CHARS], idf)
            if lx >= rl["lex"]:
                out.append({"ref_id": r["id"], "news_id": pool[j][0], "score": round(e5, 4), "overlap": round(lx, 4),
                            "after": pool[j][1] > r["date"], "stance": "debunk" if DEBUNK.search(pool[j][3] if len(pool[j]) > 3 else raw[j]) else "spread",
                            "method": METHOD})
    return out

"""Етап 5 кроку 11: переранжування кандидатних пар «спростоване твердження ↔ пост / стаття» NLI-моделлю.

Чому: e5 (косинус) знаходить ту саму **тему**, а не те саме **твердження** — у розмічених парах claim_pairs_v1
(pid 1–100) немає жодного збігу «те саме твердження». Тому кандидати e5 (top-K для кожного твердження) оцінюються
перехресним енкодером, навченим на задачі логічного висновування (NLI): пара «текст поста → твердження» отримує
ймовірності entailment / neutral / contradiction. Пост, що повторює спростоване твердження, — entailment; пост, що
його заперечує (наприклад, теж спростовує), — contradiction; пост про щось інше — neutral. Мірою «те саме
твердження» вважаємо related = 1 − P(neutral), а також окремо P(entailment) — «пост поширює твердження».
Модель: MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7 (відкрита, мультимовна, без донавчання) — власна
модель конвеєра, не LLM.

    python research/11_factcheck/nli_rerank.py --run claim_nli_v1 --k 10
Вихід: reports/m11_factcheck/<run>/candidates.csv (усі кандидати з оцінками e5 і NLI, без текстів) і
DATA_DIR/annotation/<run>_top_pairs.jsonl — тексти верхніх пар для розмітки (поза git).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from make_pairs import FALSE, VERDICT  # noqa: E402

NLI = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
TOKEN = re.compile(r"[0-9]+|[^\W\d_]{3,}", re.U)
STOP = set("""для від про при так але або між щоб після через перед його їх цей який яка яке які було буде були може
можуть також вже ще лише тільки дуже понад того тому этот эта это эти был была были будет может также уже еще только очень
более того чтобы после через перед который которая которые фото відео видео медіа сми заявив заявил заявила україни украины
україні украине україна украина росії россии""".split())


def stems(text: str) -> set[str]:
    """Грубі основи: нижній регістр, слова ≥ 3 літер без стоп-слів, обрізані до 5 символів (uk/ru), числа як є."""
    out = set()
    for t in TOKEN.findall(text.lower()):
        if t.isdigit():
            out.add(t)
        elif t not in STOP:
            out.add(t[:5])
    return out


def lexical_overlap(claims: list[str], texts: list[str], idf: dict[str, float]) -> np.ndarray:
    """Частка IDF-ваги основ твердження, що є в тексті: рідкісні слова й числа (номери бригад, прізвища, міста)
    важать більше, ніж загальні («військовий», «атака»)."""
    res = np.zeros(len(claims), dtype=np.float32)
    for n, (c, t) in enumerate(zip(claims, texts)):
        cs, ts = stems(c), stems(t)
        w = sum(idf.get(x, 12.0) for x in cs)
        res[n] = sum(idf.get(x, 12.0) for x in cs & ts) / w if w else 0.0
    return res


def load_claims():
    fc = sqlite3.connect(f"file:{DATA_DIR / 'factcheck' / 'refutations.sqlite'}?mode=ro", uri=True)
    refs = pd.read_sql("SELECT channel, msg_id, date, title, url, lang, verdict, source FROM posts", fc)
    refs = refs[refs.verdict.isin(FALSE)]
    refs = refs.sort_values("lang", key=lambda s: s.ne("uk")).drop_duplicates("title")
    refs = refs[refs.source != "alt"] if (refs.source != "alt").sum() > 0.6 * len(refs) else refs
    refs["claim"] = refs.title.fillna("").map(lambda t: VERDICT.sub("", t).split(" | ")[0].strip())
    refs = refs[refs.claim.str.len() >= 25].reset_index(drop=True)
    refs["day"] = pd.to_datetime(refs.date, utc=True, format="ISO8601")
    return refs


def load_pool(day_min, window):
    tg = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    posts = pd.read_sql("SELECT channel, msg_id, date, text FROM posts WHERE length(text) >= 60 AND fwd_from IS NULL", tg)
    posts["kind"] = "telegram"
    web = sqlite3.connect(f"file:{DATA_DIR / 'web' / 'articles.sqlite'}?mode=ro", uri=True)
    arts = pd.read_sql("SELECT channel, msg_id, date, COALESCE(title, '') || '\n' || substr(text, 1, 600) AS text FROM posts "
                       "WHERE source != 'alt'", web)
    arts["kind"] = "web"
    pool = pd.concat([posts, arts], ignore_index=True)
    pool["day"] = pd.to_datetime(pool.date, utc=True, format="ISO8601")
    return pool[pool.day >= day_min - pd.Timedelta(days=window)].reset_index(drop=True)


@torch.inference_mode()
def nli_scores(premises, hypotheses, device, batch=64, max_len=320):
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(NLI)
    model = AutoModelForSequenceClassification.from_pretrained(NLI).to(device).eval()
    if device.type == "cuda":
        model = model.half()
    out = []
    order = np.argsort([len(p) for p in premises])
    for i in range(0, len(order), batch):
        idx = order[i:i + batch]
        enc = tok([premises[j] for j in idx], [hypotheses[j] for j in idx], truncation="only_first", max_length=max_len,
                  padding=True, return_tensors="pt").to(device)
        p = torch.softmax(model(**enc).logits.float(), -1).cpu().numpy()
        out.append((idx, p))
        if i // batch % 100 == 0:
            print(f"  NLI {i}/{len(order)}", flush=True)
    P = np.zeros((len(premises), 3), dtype=np.float32)
    for idx, p in out:
        P[idx] = p
    return P  # entailment, neutral, contradiction


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--k", type=int, default=10, help="кандидатів e5 на твердження")
    ap.add_argument("--window", type=int, default=60)
    ap.add_argument("--top", type=int, default=200, help="скільки верхніх пар віддати на розмітку")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args()
    out = REPORTS_DIR / "m11_factcheck" / a.run
    if (out / "candidates.csv").exists():
        raise FileExistsError(f"{a.run} уже є — нова назва запуску.")
    refs = load_claims()
    if a.limit:
        refs = refs.sample(a.limit, random_state=2026).reset_index(drop=True)
    pool = load_pool(refs.day.min(), a.window)
    print(f"Тверджень: {len(refs):,}; постів і статей: {len(pool):,}", flush=True)

    from prizma.events import EventParams, embed
    ep = EventParams(max_chars=800)
    Q = embed(refs.claim.tolist(), ep, device=a.device)
    D = embed(pool.text.tolist(), ep, device=a.device)
    pdays = pool.day.values.astype("datetime64[D]").astype(np.int64)
    cand = []
    for i, r in refs.iterrows():
        d0 = np.datetime64(r.day.date(), "D").astype(np.int64)
        idx = np.flatnonzero(np.abs(pdays - d0) <= a.window)
        if len(idx) == 0:
            continue
        s = D[idx] @ Q[i]
        for rank, j in enumerate(idx[np.argsort(-s)[:a.k]]):
            cand.append((i, int(j), float(D[j] @ Q[i]), rank + 1))
    c = pd.DataFrame(cand, columns=["ref", "pool", "e5", "e5_rank"])
    print(f"Кандидатних пар: {len(c):,}", flush=True)
    prem = [re.sub(r"\s+", " ", pool.text[j])[:1200] for j in c.pool]
    hyp = [refs.claim[i] for i in c.ref]
    # IDF основ по всьому пулу постів і статей (рідкісні основи — сильніший доказ того самого твердження)
    from collections import Counter
    df = Counter()
    for t in pool.text:
        df.update(stems(t))
    N = len(pool)
    idf = {k: float(np.log((N + 1) / (v + 1))) for k, v in df.items()}
    c["lex"] = lexical_overlap(hyp, prem, idf)
    P = nli_scores(prem, hyp, torch.device(a.device))
    c["p_entail"], c["p_neutral"], c["p_contra"] = P[:, 0], P[:, 1], P[:, 2]
    c["related"] = 1 - c.p_neutral
    c["ref_channel"] = refs.channel.values[c.ref]; c["ref_msg_id"] = refs.msg_id.values[c.ref]
    c["ref_date"] = refs.date.values[c.ref]; c["verdict"] = refs.verdict.values[c.ref]
    c["kind"] = pool.kind.values[c.pool]; c["channel"] = pool.channel.values[c.pool]
    c["msg_id"] = pool.msg_id.values[c.pool]; c["date"] = pool.date.values[c.pool]
    out.mkdir(parents=True, exist_ok=True)
    c.drop(columns=["ref", "pool"]).round(4).to_csv(out / "candidates.csv", index=False)

    top = c.sort_values("lex", ascending=False).head(a.top).reset_index(drop=True)
    with open(DATA_DIR / "annotation" / f"{a.run}_top_pairs.jsonl", "w", encoding="utf-8") as f:
        for n, r in enumerate(top.itertuples(), 1):
            f.write(json.dumps({"pid": n, "claim": refs.claim[r.ref], "text": re.sub(r"\s+", " ", pool.text[r.pool])[:700],
                                "e5": round(r.e5, 4), "lex": round(r.lex, 4), "related": round(r.related, 4), "p_entail": round(r.p_entail, 4),
                                "ref_channel": refs.channel[r.ref], "ref_msg_id": int(refs.msg_id[r.ref]),
                                "channel": pool.channel[r.pool], "msg_id": int(pool.msg_id[r.pool])}, ensure_ascii=False) + "\n")
    summ = {"run": a.run, "claims": int(len(refs)), "pool": int(len(pool)), "candidates": int(len(c)),
            "related_quantiles": c.related.quantile([.5, .9, .99, .999]).round(4).to_dict(),
            "n_related_ge_0.5": int((c.related >= 0.5).sum()), "n_entail_ge_0.5": int((c.p_entail >= 0.5).sum()),
            "lex_quantiles": c.lex.quantile([.5, .9, .99, .999]).round(4).to_dict()}
    (out / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

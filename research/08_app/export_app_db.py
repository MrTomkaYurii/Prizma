"""Збирає компактну базу для застосунку ПРИЗМА з готових результатів моделей (застосунок лише читає її).

Вікно — останні --days днів зібраних постів. Для кожного поста: 10 технік (Gemma з перекладами, Платт, пороги за OOF),
фрагменти підсвітки (span-модель з перекладами), політичний шар (ансамбль 5 фолдів: політичність, мішень і тон,
імовірності наративів N1…N10), подія (events_v2) і фото-повтор (PDQ: та сама картинка раніше в іншому пості).
Джерела — SQI / SQI-E з довірчими інтервалами (sqi_e_v3_aug) та асиметрія k3 (asymmetry_aug_v2).
Теми — найбільші події вікна (найбільше джерел).

    python research/08_app/export_app_db.py --run app_v1
Результат: PRIZMA_HOME/data/app/<run>.sqlite + reports/m8_app/<run>/summary.json
"""
from __future__ import annotations

import argparse
import json
import pickle
import re
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "research" / "07_political_layer"))
from prizma.annotate.political import ACTORS, NARRATIVES  # noqa: E402
from prizma.config import MODELS_DIR, PRIZMA_HOME, REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import postprocess as pp  # noqa: E402
from prizma.text import spans as S  # noqa: E402

POSTS_DB = PRIZMA_HOME / "data" / "telegram" / "posts.sqlite"
ANALYSIS_DB = PRIZMA_HOME / "data" / "analysis.sqlite"
TECH_MODEL = "gemma2_2b_lora_aug_v1"
SPAN_MODEL = "spans_xlmr_aug_v1"
TARGET_RUN = "targets_xlmr_claude_aug_v2"
EVENTS = "events_v2"
SQI_RUN = "sqi_e_v3_aug"
ASYM_RUN = "asymmetry_aug_v2"
REL_TH = 0.7      # поріг політичності (калібрування relevance_calib_v1)
TARGET_TH = 0.5   # мішень: P(не мішень) < 0,5
NARR_TH = 0.5     # з якого narr_p рахувати окремі наративи
NARR_SHOW = 0.6   # поріг показу: на сліпій перевірці автора точність 0,75 (0,5) → 0,89 (0,6)
ACTOR_NAMES = {"A1": "Президент і ОП", "A2": "Уряд і держоргани", "A3": "Рада й політики", "A4": "Сили оборони / ТЦК",
               "A5": "Правоохоронці й суди", "A6": "Суспільство", "A7": "США", "A8": "ЄС і НАТО",
               "A9": "Росія", "A10": "Інші держави"}


def tech_thresholds():
    """Платт і пороги з OOF моделі технік (так само, як score_posts.py --calib-from-oof)."""
    post = json.loads((REPORTS_DIR / "m1_text" / "postprocess_Gemma_2-2B_plus_LoRA.json").read_text(encoding="utf-8"))
    y = unlp.load().y_train
    z = np.load(REPORTS_DIR / "m1_text" / TECH_MODEL / "logits.npz")
    ok = ~np.isnan(z["oof"]).any(1)
    calib = pp.fit_platt(z["oof"][ok], y[ok])
    return post["techniques"], pp.tune_thresholds(y[ok], pp.apply_platt(z["oof"][ok], calib))


def first_sentence(t: str, n: int = 140) -> str:
    t = re.sub(r"^[^\wА-Яа-яЇїІіЄєҐґ«\"]+", "", t.strip().split("\n")[0]).strip()
    m = re.match(r"(.{25,}?[.!?])(\s|$)", t)
    s = m.group(1) if m else t
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def span_predict(texts: list[str]) -> list[list[list[int]]]:
    th = json.loads((REPORTS_DIR / "m1_spans" / SPAN_MODEL / "metrics.json").read_text(encoding="utf-8"))["threshold"]
    from transformers import AutoModelForTokenClassification, AutoTokenizer
    path = MODELS_DIR / "m1_spans" / SPAN_MODEL / "model_fold0"
    tok = AutoTokenizer.from_pretrained(path)
    model = AutoModelForTokenClassification.from_pretrained(path).to("cuda")
    cfg = S.SpanConfig()
    out = []
    for i in range(0, len(texts), 2000):
        part = texts[i:i + 2000]
        probs = S.predict_char_probs(model, tok, part, cfg, torch.device("cuda"), True)
        out += [[[int(s), int(e)] for s, e in sp] for sp in S.probs_to_spans(part, probs, th)]
        print(f"  підсвітка: {len(out)}/{len(texts)}", flush=True)
    del model; torch.cuda.empty_cache()
    return out, th


def narrative_probs(texts: list[str]) -> np.ndarray:
    """Імовірності N1…N10 (середнє 5 фолдів) — у target_scores зберігається лише максимум."""
    from transformers import AutoTokenizer
    from train_targets import TargetModel, predict
    mdir = MODELS_DIR / "m7_political" / TARGET_RUN
    cfg = json.loads((mdir / "config.json").read_text(encoding="utf-8"))
    tok = AutoTokenizer.from_pretrained(cfg["model_name"])
    model = TargetModel(cfg["model_name"], grad_ckpt=False).to("cuda")
    enc = tok(texts, truncation=True, max_length=cfg["max_len"])
    acc = np.zeros((len(texts), len(NARRATIVES)))
    folds = sorted(mdir.glob("fold*.pt"))
    for w in folds:
        model.load_state_dict(torch.load(w, map_location="cpu"))
        acc += predict(model, enc, list(range(len(texts))), 32, tok.pad_token_id, torch.device("cuda"), True)[1]
    del model; torch.cuda.empty_cache()
    return acc / len(folds)


WORD = re.compile(r"[a-zа-яіїєґ'’]{5,}")


def topic_keywords(D: pd.DataFrame, events: list, k: int = 5) -> dict:
    """Ключові слова теми (c-TF-IDF за каналами): слово має вжити ≥ 25 % каналів події (мінімум 2),
    і воно має бути рідкісним серед інших подій вікна. «Підписи» каналів (слово в ≥ 20 % постів каналу) відкидаємо.
    """
    words = D.text.str.lower().map(lambda t: set(WORD.findall(t)))
    sig = {}
    for chn, ws in words.groupby(D.channel):
        c = pd.Series([w for x in ws for w in x]).value_counts()
        sig[chn] = set(c[c >= 0.2 * len(ws)].index)
    ev_words = {}  # подія → {слово: множина каналів}
    for e, chn, ws in zip(D.event, D.channel, words):
        if e != e or e is None:
            continue
        d = ev_words.setdefault(e, {})
        for w in ws - sig[chn]:
            d.setdefault(w, set()).add(chn)
    n_ev = len(ev_words)
    ev_df = pd.Series([w for d in ev_words.values() for w in d]).value_counts()
    out = {}
    for e in events:
        d = ev_words.get(e, {})
        n_ch = D.loc[D.event == e, "channel"].nunique()
        need = max(2, int(np.ceil(0.25 * n_ch)))
        score = {w: len(c) / n_ch * np.log(n_ev / ev_df[w]) for w, c in d.items() if len(c) >= need}
        out[e] = ", ".join(sorted(score, key=score.get, reverse=True)[:k])
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--topics", type=int, default=24, help="скільки найбільших подій вікна стають темами")
    ap.add_argument("--min-sources", type=int, default=4)
    a = ap.parse_args()
    out_db = PRIZMA_HOME / "data" / "app" / f"{a.run}.sqlite"
    rep = REPORTS_DIR / "m8_app" / a.run
    if out_db.exists() or rep.exists():
        sys.exit(f"Запуск {a.run} уже існує — дайте нову назву.")
    out_db.parent.mkdir(parents=True, exist_ok=True); rep.mkdir(parents=True)
    t0 = time.time()

    # --- пости вікна + оцінки
    pc = sqlite3.connect(POSTS_DB)
    pc.execute(f"ATTACH DATABASE '{ANALYSIS_DB.as_posix()}' AS an")
    max_date = pd.to_datetime(pc.execute("SELECT max(date) FROM posts").fetchone()[0])
    since = (max_date - pd.Timedelta(days=a.days)).isoformat()
    techs, th = tech_thresholds()
    tcols = ", ".join(f"t.p_{x}" for x in techs)
    acols = ", ".join(f"g.{ac}_{s}" for ac in ACTORS for s in ["none", "neg", "neu", "pos"])
    q = f"""SELECT p.channel, p.msg_id, p.date, p.text, p.views, p.has_photo, t.lang, {tcols}, t.k1,
                   g.relevant_p, g.narr_p, {acols}, e.event
            FROM posts p JOIN an.technique_scores t ON t.channel=p.channel AND t.msg_id=p.msg_id AND t.model=?
            LEFT JOIN an.target_scores g ON g.channel=p.channel AND g.msg_id=p.msg_id AND g.model=?
            LEFT JOIN an.post_events e ON e.channel=p.channel AND e.msg_id=p.msg_id AND e.run=?
            WHERE p.date >= ?"""
    D = pd.read_sql(q, pc, params=(f"{TECH_MODEL}_fold0", f"{TARGET_RUN}_ens", EVENTS, since))
    D = D.drop_duplicates(["channel", "msg_id"]).reset_index(drop=True)
    print(f"Постів у вікні {since[:10]} … {str(max_date)[:10]}: {len(D)}", flush=True)
    P = D[[f"p_{x}" for x in techs]].to_numpy()
    det = P >= th[None, :]

    # --- фото: та сама картинка (точний PDQ) раніше в іншому пості
    im = pd.read_sql("SELECT i.channel, i.msg_id, i.pdq, p.date FROM images i JOIN posts p USING(channel, msg_id) "
                     "WHERE i.pdq IS NOT NULL AND i.pdq_quality >= 50", pc)
    pc.close()
    im = im.sort_values("date")
    first = im.groupby("pdq").head(1).set_index("pdq")
    im = im.merge(first, left_on="pdq", right_index=True, suffixes=("", "_first"))
    im = im[im.channel != im.channel_first]  # лише інший канал: свої заставки канал перевикористовує — не маніпуляція
    im = im[pd.to_datetime(im.date) - pd.to_datetime(im.date_first) > pd.Timedelta(hours=24)]  # повтор через > добу
    photo = {(r.channel, r.msg_id): (r.date_first[:10], r.channel_first, int(r.msg_id_first)) for r in im.itertuples()}

    # --- підсвітка і наративи (GPU)
    texts = D.text.tolist()
    cache = PRIZMA_HOME / "cache" / f"app_export_{a.days}d.pkl"  # результати GPU — щоб збій запису не вимагав перерахунку
    keys = list(zip(D.channel, D.msg_id))
    if cache.exists() and pickle.loads(cache.read_bytes())["keys"] == keys:
        c = pickle.loads(cache.read_bytes()); spans, span_th, NP = c["spans"], c["span_th"], c["NP"]
        print("Підсвітка й наративи — з кешу", flush=True)
    else:
        spans, span_th = span_predict(texts)
        pol = (D.relevant_p.fillna(0) >= REL_TH) & (D.narr_p.fillna(0) >= NARR_TH)
        NP = np.zeros((len(D), len(NARRATIVES)))
        idx = np.where(pol)[0]
        if len(idx):
            NP[idx] = narrative_probs([texts[i] for i in idx])
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(pickle.dumps({"keys": keys, "spans": spans, "span_th": span_th, "NP": NP}))
    print(f"Наративи: {int((NP >= NARR_TH).any(1).sum())} постів", flush=True)

    # --- джерела
    ch = pd.read_csv(REPO / "configs" / "sources" / "channels_seed.csv")
    sq = pd.read_csv(REPORTS_DIR / "m3_sqi_e" / SQI_RUN / "sources.csv", encoding="utf-8-sig")
    asy = pd.read_csv(REPORTS_DIR / "m7_political" / ASYM_RUN / "channels.csv")[["channel", "k3_sd", "share_political"]]
    src = ch.rename(columns={"handle": "channel"}).merge(sq.drop(columns=["grp", "ref_label"]), on="channel", how="left") \
            .merge(asy, on="channel", how="left")
    cnt = D.groupby("channel").size().rename("window_posts")
    src = src.merge(cnt, left_on="channel", right_index=True, how="left").fillna({"window_posts": 0})

    # --- теми = найбільші події вікна
    ev = D.dropna(subset=["event"]).groupby("event").agg(n_posts=("msg_id", "size"), n_sources=("channel", "nunique"),
                                                         start=("date", "min"), end=("date", "max"))
    ev = ev[ev.n_sources >= a.min_sources].sort_values(["n_sources", "n_posts"], ascending=False).head(a.topics)
    kw = topic_keywords(D, list(ev.index))
    # підсумковий індекс SQI-L: корекція мови без поправки на подію; стовпці *_E бази лишено під тими самими назвами
    for col in [c for c in sq.columns if c.endswith("_E")]:
        if col[:-2] in sq.columns:
            sq[col] = sq[col[:-2]]
    sqi_e = dict(zip(sq.channel, sq.SQI_E))
    topics = []
    for e, r in ev.iterrows():
        g = D[D.event == e].copy()
        g["rel"] = g.channel.map(sqi_e).fillna(0)
        lead = g.sort_values(["rel", "date"], ascending=[False, True]).iloc[0]  # заголовок — з найнадійнішого джерела
        topics.append({"id": f"e{int(e)}", "title": first_sentence(lead.text), "keywords": kw.get(e, ""),
                       "start": r.start, "end": r.end, "n_posts": int(r.n_posts), "n_sources": int(r.n_sources)})
    topic_ids = {int(t["id"][1:]) for t in topics}

    # --- запис
    rows = []
    for i, r in enumerate(D.itertuples(index=False)):
        tg = []
        if r.relevant_p is not None and not np.isnan(r.relevant_p):
            for ac in ACTORS:
                none = getattr(r, f"{ac}_none")
                if none < TARGET_TH:
                    tone = max(["neg", "neu", "pos"], key=lambda s: getattr(r, f"{ac}_{s}"))
                    tg.append({"actor": ac, "name": ACTOR_NAMES[ac], "tone": tone, "p": round(1 - none, 3)})
        narr = [{"code": n, "p": round(float(NP[i, k]), 3)} for k, n in enumerate(NARRATIVES) if NP[i, k] >= NARR_SHOW]
        ph = photo.get((r.channel, r.msg_id))
        ev_id = int(r.event) if r.event == r.event and r.event is not None else None
        rows.append({
            "id": f"{r.channel}/{r.msg_id}", "channel": r.channel, "msg_id": int(r.msg_id), "date": r.date,
            "text": r.text, "views": 0 if r.views != r.views or r.views is None else int(r.views), "lang": r.lang,
            "techniques": json.dumps({x: round(float(P[i, k]), 4) for k, x in enumerate(techs)}),
            "detected": ",".join(x for k, x in enumerate(techs) if det[i, k]),
            "spans": json.dumps(spans[i]), "k1": float(r.k1),
            "relevant_p": None if r.relevant_p != r.relevant_p else float(r.relevant_p),
            "narr_p": None if r.narr_p != r.narr_p else float(r.narr_p),
            "narratives": json.dumps(narr, ensure_ascii=False), "targets": json.dumps(tg, ensure_ascii=False),
            "event": ev_id, "topic_id": f"e{ev_id}" if ev_id in topic_ids else None,
            "photo_first_date": ph[0] if ph else None, "photo_first_channel": ph[1] if ph else None,
            "photo_first_msg": ph[2] if ph else None})
    oc = sqlite3.connect(out_db)
    pd.DataFrame(rows).to_sql("news", oc, index=False)
    oc.execute("CREATE INDEX ix_news_channel ON news(channel)"); oc.execute("CREATE INDEX ix_news_topic ON news(topic_id)")
    pd.DataFrame(topics).to_sql("topics", oc, index=False)
    src.to_sql("sources", oc, index=False)
    meta = {"run": a.run, "window_from": since, "window_to": str(max_date), "posts": len(D), "topics": len(topics),
            "technique_model": f"{TECH_MODEL}_fold0", "technique_thresholds": dict(zip(techs, map(float, th))),
            "span_model": f"{SPAN_MODEL}_fold0", "span_threshold": span_th, "target_model": f"{TARGET_RUN}_ens",
            "relevant_threshold": REL_TH, "events": EVENTS, "sqi": SQI_RUN, "asymmetry": ASYM_RUN,
            "photo_repeats": int(sum(1 for r in rows if r["photo_first_date"])),
            "posts_with_detected": int(det.any(1).sum()), "posts_with_spans": int(sum(1 for s in spans if s)),
            "posts_with_narratives": int(sum(1 for r in rows if r["narratives"] != "[]")),
            "minutes": round((time.time() - t0) / 60, 1)}
    pd.DataFrame([{"key": k, "value": json.dumps(v, ensure_ascii=False)} for k, v in meta.items()]).to_sql("meta", oc, index=False)
    oc.commit(); oc.close()
    (rep / "summary.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

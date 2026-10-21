"""Крок 09 (09_diffusion_graph): граф поширення сюжетів і каскади в часі — версія 2 (розд. 9.2 монографії).

Каскад — подія (events_v2: пости різних джерел про ту саму подію) з ≥ 3 джерелами. Джерела — 28 Telegram-каналів і
(з --article-events) сайти онлайн-видань: стаття входить у подію, якщо схожість її ембедінга з центроїдом події ≥ порога
(research/09_diffusion_graph/article_events.py). У каскаді враховується ПЕРША поява кожного джерела.

Батько кожного джерела, що приєдналося (не першого), і тип ребра — від найсильнішого доказу до найслабшого:
  forward  — пост є пересиланням (fwd_from) поста джерела, що вже є в каскаді (прямий доказ запозичення);
  photo    — те саме фото (точний PDQ) раніше опублікувало джерело з каскаду (сильний доказ);
  temporal — найближча раніша поява іншого джерела в межах --window-h годин (лише збіг у часі — НЕ доказ запозичення);
  late     — у межах вікна нікого не було: ребро від першого джерела (найслабше).
Виправлення пасток v1 (див. README):
  • групи каналів — з реєстру (posts.sqlite: channels.grp; сайти — articles.sqlite), а не вручну вписані списки
    (у v1 частина каналів ІМІ й переліків була в «без позначки»);
  • різний час спостереження: джерело бере участь у каскаді, лише якщо його збір почався ≥ 24 год до першої появи
    сюжету й тривав ≥ 24 год після; «перше серед спостережуваних» ≠ першоджерело — частку першоджерела порівнюємо з
    очікуваною при випадковому порядку (Σ 1/m за каскадами), а не з нулем;
  • інтервали: 95 % бутстреп за каскадами (групи) і за появами (джерела), Вілсон для часток джерел;
  • маніпулятивність — прапорець «модель технік виявила хоча б одну техніку» з тими самими порогами, що в застосунку
    (для статей — пороги article_thresholds; на статтях модель ще перевіряється, тож для сайтів показник позначено);
  • статті — вибірка ≤ 20 на день на сайт (web_archive_v1): поява сайту в каскаді спостерігається не завжди,
    тож частка першоджерела сайтів — НИЖНЯ межа, а затримка — верхня; основне порівняння груп — режим «telegram».

Запуск:  python research/09_diffusion_graph/build_diffusion_graph.py --run diffusion_graph_v2 --article-events article_events_v1
Результат: reports/m9_graph/<run>/summary.json, sources.csv, edges.csv, cascades.csv.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402

POSTS_DB = DATA_DIR / "telegram" / "posts.sqlite"
WEB_DB = DATA_DIR / "web" / "articles.sqlite"
ANALYSIS_DB = DATA_DIR / "analysis.sqlite"
APP_DIR = DATA_DIR / "app"
TECH_MODEL = "gemma2_2b_lora_aug_v1_fold0"
WEB_SCORES = "articles_scores_v1"
GROUP_WEB = {"imi_white": "imi_white", "unlabeled": "unlabeled", "sanctioned": "official_list"}
GROUPS = ["imi_white", "unlabeled", "official_list"]
EDGE_TYPES = ["forward", "photo", "temporal", "late"]


def ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=30)


def ts(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, utc=True, format="ISO8601")


def app_thresholds() -> dict[str, float]:
    """Пороги технік — ті самі, що в базі застосунку (meta.technique_thresholds найновішої app_vN)."""
    db = sorted(APP_DIR.glob("app_v*.sqlite"), key=lambda p: int(p.stem[5:]))[-1]
    con = ro(db)
    th = json.loads(con.execute("SELECT value FROM meta WHERE key = 'technique_thresholds'").fetchone()[0])
    con.close()
    return th


def load_sources(with_sites: bool) -> pd.DataFrame:
    p = ro(POSTS_DB)
    s = pd.read_sql("SELECT c.handle AS source, c.title, c.grp AS grp, min(p.date) AS obs_start, max(p.date) AS obs_end, "
                    "count(p.msg_id) AS n_items FROM channels c JOIN posts p ON p.channel = c.handle GROUP BY c.handle", p)
    p.close()
    s["kind"] = "telegram"
    if with_sites:
        w = ro(WEB_DB)
        ws = pd.read_sql("SELECT c.handle AS source, c.title, c.grp AS grp, min(p.date) AS obs_start, max(p.date) AS obs_end, "
                         "count(p.msg_id) AS n_items FROM channels c JOIN posts p ON p.channel = c.handle "
                         "WHERE p.source != 'alt' GROUP BY c.handle", w)
        w.close()
        ws["grp"] = ws.grp.map(GROUP_WEB).fillna("unlabeled")
        ws["kind"] = "web"
        s = pd.concat([s, ws], ignore_index=True)
    s["obs_start"], s["obs_end"] = ts(s.obs_start), ts(s.obs_end)
    return s.set_index("source")


def load_items(events_run: str, article_run: str | None, art_threshold: float) -> pd.DataFrame:
    """Пости (і статті) подій: джерело, час, мова, прапорець маніпуляції, пересилання, PDQ фото."""
    a = ro(ANALYSIS_DB)
    pe = pd.read_sql("SELECT e.channel AS source, e.msg_id, e.event, t.lang, " +
                     ", ".join(f"t.p_{k}" for k in app_thresholds()) +
                     " FROM post_events e LEFT JOIN technique_scores t ON t.channel = e.channel AND t.msg_id = e.msg_id "
                     "AND t.model = ? WHERE e.run = ? AND e.event >= 0", a, params=(TECH_MODEL, events_run))
    th = app_thresholds()
    P = pe[[f"p_{k}" for k in th]].to_numpy(dtype=float)
    pe["manip"] = np.where(np.isnan(P).all(1), np.nan, (P >= np.array(list(th.values()))[None, :]).any(1).astype(float))
    pe = pe.drop(columns=[f"p_{k}" for k in th])
    p = ro(POSTS_DB)
    meta = pd.read_sql("SELECT channel AS source, msg_id, date, fwd_from FROM posts", p)
    img = pd.read_sql("SELECT channel AS source, msg_id, pdq FROM images WHERE pdq IS NOT NULL AND pdq_quality >= 50", p)
    p.close()
    pe = pe.merge(meta, on=["source", "msg_id"])
    pdq = img.groupby(["source", "msg_id"]).pdq.agg(lambda x: frozenset(x))
    pe["pdq"] = [pdq.get((s, m), frozenset()) for s, m in zip(pe.source, pe.msg_id)]
    pe["kind"] = "telegram"
    if article_run:
        ae = pd.read_sql("SELECT channel AS source, msg_id, event FROM article_events WHERE run = ? AND events_run = ? "
                         "AND sim >= ? AND event >= 0", a, params=(article_run, events_run, art_threshold))
        w = ro(WEB_DB)
        am = pd.read_sql("SELECT p.channel AS source, p.msg_id, p.date, p.lang, s.detected FROM posts p "
                         "LEFT JOIN article_scores s ON s.channel = p.channel AND s.msg_id = p.msg_id AND s.run = ?",
                         w, params=(WEB_SCORES,))
        w.close()
        ae = ae.merge(am, on=["source", "msg_id"])
        ae["manip"] = ae.detected.map(lambda d: np.nan if d is None else float(len(json.loads(d)) > 0))
        ae = ae.drop(columns="detected").assign(fwd_from=None, pdq=[frozenset()] * len(ae), kind="web")
        pe = pd.concat([pe, ae], ignore_index=True)
    a.close()
    pe["date"] = ts(pe.date)
    pe["lang"] = pe.lang.fillna("uk")
    return pe.sort_values(["event", "date", "msg_id"]).reset_index(drop=True)


def wiener(parents: list[int]) -> float:
    """Структурна віральність (Goel et al., 2016): середня відстань між вузлами дерева каскаду."""
    n = len(parents)
    if n < 2:
        return 0.0
    adj = defaultdict(list)
    for c, p in enumerate(parents):
        if p >= 0:
            adj[c].append(p)
            adj[p].append(c)
    tot = 0
    for s in range(n):
        dist, q = {s: 0}, [s]
        for u in q:
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    q.append(v)
        tot += sum(dist.values())
    return tot / (n * (n - 1))


def build(items: pd.DataFrame, src: pd.DataFrame, a, kinds: set[str], since=None):
    """Каскади → таблиця участей (перша поява джерела; корінь — order 0) і таблиця каскадів."""
    margin = pd.Timedelta(hours=a.risk_h)
    win = a.window_h * 60
    obs = src[["obs_start", "obs_end"]].to_dict("index")
    rows, casc = [], []
    excluded = 0
    for e, g in items[items.kind.isin(kinds)].groupby("event", sort=False):
        first = g.drop_duplicates("source")            # уже відсортовано за часом
        if first.source.nunique() < a.min_sources:
            continue
        t1 = first.date.iloc[0]
        at_risk = [s in obs and obs[s]["obs_start"] + margin <= t1 and t1 <= obs[s]["obs_end"] - margin for s in first.source]
        if not all(at_risk):
            excluded += 1
            first = first[at_risk]
            if first.source.nunique() < a.min_sources:
                continue
            t1 = first.date.iloc[0]
        if since is not None and t1 < since:
            continue
        S, T, L = first.source.tolist(), first.date.tolist(), first.lang.tolist()
        F, Q, M = first.fwd_from.tolist(), first.pdq.tolist(), first.manip.tolist()
        # фото кожного джерела в межах події (будь-який його пост до моменту приєднання наступних)
        photos = defaultdict(list)
        for s_, d_, q_ in zip(g.source, g.date, g.pdq):
            for h in q_:
                photos[h].append((d_, s_))
        m, k = len(S), len(casc)
        parents, types = [-1], [""]
        for j in range(1, m):
            par, typ = -1, ""
            if F[j] in S[:j]:
                par, typ = S.index(F[j]), "forward"
            if par < 0 and Q[j]:
                prev = [(d_, s_) for h in Q[j] for d_, s_ in photos[h] if s_ != S[j] and s_ in S[:j] and d_ < T[j]]
                if prev:
                    par, typ = S.index(min(prev)[1]), "photo"
            if par < 0:
                lag = [(T[j] - T[i]).total_seconds() / 60 for i in range(j)]
                near = [i for i in range(j) if lag[i] <= win]
                par, typ = (max(near), "temporal") if near else (0, "late")
            parents.append(par)
            types.append(typ)
        for j in range(m):
            lag_root = (T[j] - t1).total_seconds() / 60
            lag_par = (T[j] - T[parents[j]]).total_seconds() / 60 if j else np.nan
            rows.append({"cascade": k, "event": int(e), "order": j, "m": m, "source": S[j], "group": src.grp[S[j]],
                         "kind": src.kind[S[j]], "lang": L[j], "manip": M[j], "lag_root": lag_root if j else np.nan,
                         "parent": S[parents[j]] if j else None, "edge_type": types[j], "lag_parent": lag_par,
                         "cross_lang": bool(j and L[j] != L[parents[j]]),
                         "burst": bool(j and lag_par <= a.burst_min)})
        casc.append({"cascade": k, "event": int(e), "t1": t1, "m": m, "root": S[0], "root_group": src.grp[S[0]],
                     "duration_min": (T[-1] - t1).total_seconds() / 60, "virality": wiener(parents),
                     # нижня межа: лише ребра з доказом (forward / photo), решта — від першої появи («зірка»)
                     "virality_evidence": wiener([p_ if t_ in ("forward", "photo") or j_ == 0 else 0
                                                  for j_, (p_, t_) in enumerate(zip(parents, types))]),
                     "max_depth": depth(parents), "n_sites": sum(src.kind[s] == "web" for s in S),
                     **{f"n_{t}": types.count(t) for t in EDGE_TYPES}})
    return pd.DataFrame(rows), pd.DataFrame(casc), excluded


def depth(parents: list[int]) -> int:
    d = [0] * len(parents)
    for j in range(1, len(parents)):
        d[j] = d[parents[j]] + 1
    return max(d)


def wmedian(x: np.ndarray, w: np.ndarray) -> float:
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return float(x[o][np.searchsorted(c, c[-1] / 2)]) if c[-1] > 0 else np.nan


def ci(v) -> list[float]:
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    return [round(float(np.quantile(v, 0.025)), 4), round(float(np.quantile(v, 0.975)), 4)] if len(v) else [None, None]


def wilson(k: int, n: int) -> list[float]:
    if n == 0:
        return [None, None]
    p, z = k / n, 1.96
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(c - h, 4), round(c + h, 4)]


def group_stats(J: pd.DataFrame, n_casc: int, B: int, rng) -> dict:
    """Зведення за групами: частки (сума по участях), очікувана частка при випадковому порядку, медіана затримки;
    95 % бутстреп за каскадами + різниця «ІМІ − переліки»."""
    W = rng.multinomial(n_casc, np.full(n_casc, 1 / n_casc), size=B).astype(float) if n_casc else np.zeros((B, 0))
    out, boot = {}, {}
    for gname in GROUPS:
        G = J[J.group == gname]
        if G.empty:
            continue
        c = G.cascade.to_numpy()
        root = (G.order == 0).to_numpy(float)
        inv_m = 1 / G.m.to_numpy(float)
        joins = G.order > 0
        lag = G.lag_root.to_numpy(float)[joins]
        cj = c[joins.to_numpy()]
        man = G.manip.to_numpy(float)[joins.to_numpy()]
        mm = ~np.isnan(man)
        bs = {"share": [], "lift": [], "lag": [], "manip": []}
        for w in W:
            wc = w[c]
            share = (wc * root).sum() / wc.sum()
            bs["share"].append(share)
            bs["lift"].append(share / ((wc * inv_m).sum() / wc.sum()))
            wj = w[cj]
            bs["lag"].append(wmedian(lag, wj))
            bs["manip"].append((wj[mm] * man[mm]).sum() / wj[mm].sum() if wj[mm].sum() else np.nan)
        share, exp = root.mean(), inv_m.mean()
        per_src = G.groupby("source").apply(lambda x: (x.order == 0).mean(), include_groups=False)
        out[gname] = {
            "sources": int(G.source.nunique()), "participations": int(len(G)), "originator": int(root.sum()),
            "originator_share": round(float(share), 4), "originator_share_ci": ci(bs["share"]),
            "expected_share_random": round(float(exp), 4), "lift": round(float(share / exp), 3), "lift_ci": ci(bs["lift"]),
            "mean_source_share": round(float(per_src.mean()), 4),
            "median_lag_min": round(float(np.median(lag)), 1) if len(lag) else None, "median_lag_min_ci": ci(bs["lag"]),
            "manip_pickup_share": round(float(man[mm].mean()), 4) if mm.any() else None, "manip_pickup_share_ci": ci(bs["manip"]),
        }
        boot[gname] = bs
    if "imi_white" in boot and "official_list" in boot:
        a_, b_ = boot["imi_white"], boot["official_list"]
        out["diff_imi_minus_official"] = {
            "originator_share": round(out["imi_white"]["originator_share"] - out["official_list"]["originator_share"], 4),
            "originator_share_ci": ci(np.subtract(a_["share"], b_["share"])),
            "lift": round(out["imi_white"]["lift"] - out["official_list"]["lift"], 3),
            "lift_ci": ci(np.subtract(a_["lift"], b_["lift"])),
            "median_lag_min": round((out["imi_white"]["median_lag_min"] or 0) - (out["official_list"]["median_lag_min"] or 0), 1),
            "median_lag_min_ci": ci(np.subtract(a_["lag"], b_["lag"])),
        }
    return out


def source_stats(J: pd.DataFrame, src: pd.DataFrame, B: int, rng) -> list[dict]:
    res = []
    for s, G in J.groupby("source"):
        root = int((G.order == 0).sum())
        n = len(G)
        jn = G[G.order > 0]
        lag = jn.lag_root.to_numpy(float)
        bl = [np.median(rng.choice(lag, len(lag))) for _ in range(B)] if len(lag) >= 5 else []
        man = jn.manip.dropna()
        out_e, in_e = J[J.parent == s], jn
        res.append({
            "source": s, "title": src.title[s], "kind": src.kind[s], "group": src.grp[s],
            "obs_start": src.obs_start[s].isoformat(), "obs_end": src.obs_end[s].isoformat(), "n_items": int(src.n_items[s]),
            "cascades": n, "originator": root, "originator_share": round(root / n, 4), "originator_share_ci": wilson(root, n),
            "expected_share_random": round(float((1 / G.m).mean()), 4),
            "lift": round(root / n / float((1 / G.m).mean()), 3),
            "early_share": round(float((lag <= 60).sum() / n), 4),
            "median_lag_min": round(float(np.median(lag)), 1) if len(lag) else None, "median_lag_min_ci": ci(bl),
            "manip_pickup_share": round(float(man.mean()), 4) if len(man) else None,
            "manip_validated": src.kind[s] == "telegram",
            "out_edges": int(len(out_e)), "in_edges": int(len(in_e)),
            "out_neighbors": int(out_e.source.nunique()), "in_neighbors": int(in_e.parent.nunique()),
            "in_by_type": {t: int((in_e.edge_type == t).sum()) for t in EDGE_TYPES},
        })
    return sorted(res, key=lambda r: -r["originator_share"])


def edges(J: pd.DataFrame) -> pd.DataFrame:
    E = J[J.order > 0]
    g = E.groupby(["parent", "source"])
    df = pd.DataFrame({"count": g.size(), "median_lag_min": g.lag_parent.median().round(1),
                       "cross_lang": g.cross_lang.sum(), "burst": g.burst.sum(),
                       "manip": g.manip.sum(min_count=1).fillna(0).astype(int),
                       **{t: g.edge_type.apply(lambda x, t=t: int((x == t).sum())) for t in EDGE_TYPES}})
    return df.reset_index().rename(columns={"parent": "from", "source": "to"}).sort_values("count", ascending=False)


def mode_summary(J, C, excluded, src, a, rng, full: bool) -> dict:
    vir = C.virality.to_numpy()
    bvir = [rng.choice(vir, len(vir)).mean() for _ in range(a.boot)] if len(vir) else []
    E = J[J.order > 0]
    s = {
        "cascades": int(len(C)), "participations": int(len(J)), "sources": int(J.source.nunique()) if len(J) else 0,
        "excluded_partially_unobserved": int(excluded),
        "cascades_with_site": int((C.n_sites > 0).sum()) if len(C) else 0,
        "site_root_cascades": int((J[(J.order == 0)].kind == "web").sum()) if len(J) else 0,
        "edges_total": int(len(E)), "edges_by_type": {t: int((E.edge_type == t).sum()) for t in EDGE_TYPES},
        "cross_lang_edges": int(E.cross_lang.sum()), "burst_edges": int(E.burst.sum()),
        "manip_cascades_share": round(float(J.groupby("cascade").manip.max().mean()), 4) if len(J) else None,
        "mean_virality": round(float(vir.mean()), 3) if len(vir) else None, "mean_virality_ci": ci(bvir),
        "mean_virality_evidence": round(float(C.virality_evidence.mean()), 3) if len(C) else None,
        "star_cascades_share": round(float((C.max_depth <= 1).mean()), 4) if len(C) else None,
        "median_duration_min": round(float(C.duration_min.median()), 1) if len(C) else None,
        "t1_range": [C.t1.min().isoformat(), C.t1.max().isoformat()] if len(C) else None,
        "groups": group_stats(J, len(C), a.boot, rng),
    }
    if full:
        s["sources_detail"] = source_stats(J, src, a.boot, rng)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="назва запуску (diffusion_graph_v2 …) — старі не перезаписуються")
    ap.add_argument("--events", default="events_v2")
    ap.add_argument("--robust-events", default="events_v3", help="перевірка стійкості на інших подіях (режим telegram)")
    ap.add_argument("--article-events", default=None, help="запуск article_events.py (без нього — лише Telegram)")
    ap.add_argument("--art-threshold", type=float, default=0.92)
    ap.add_argument("--min-sources", type=int, default=3)
    ap.add_argument("--window-h", type=float, default=24.0, help="вікно для ребра temporal")
    ap.add_argument("--burst-min", type=float, default=15.0, help="приєднання ≤ стількох хвилин після батька — «сплеск»")
    ap.add_argument("--risk-h", type=float, default=24.0, help="запас до початку / після кінця спостереження джерела")
    ap.add_argument("--common-since", default="2026-08-21", help="спільне вікно, коли спостерігалися всі канали (стійкість)")
    ap.add_argument("--boot", type=int, default=500)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    out = REPORTS_DIR / "m9_graph" / a.run
    if out.exists():
        sys.exit(f"{out} уже існує — нова назва запуску (--run)")
    rng = np.random.default_rng(2026)

    src = load_sources(with_sites=bool(a.article_events))
    items = load_items(a.events, a.article_events, a.art_threshold)
    print(f"Подія → появ: {len(items)} (статей {int((items.kind == 'web').sum())}), джерел {items.source.nunique()}", flush=True)

    p = ro(POSTS_DB)
    chans = set(src[src.kind == "telegram"].index)
    fw = pd.read_sql("SELECT channel, fwd_from FROM posts WHERE fwd_from IS NOT NULL AND fwd_from != ''", p)
    p.close()
    fw_in = fw[fw.fwd_from.isin(chans) & (fw.fwd_from != fw.channel)]

    summary = {"run": a.run, "events": a.events, "article_events": a.article_events, "art_threshold": a.art_threshold,
               "params": {"min_sources": a.min_sources, "window_h": a.window_h, "burst_min": a.burst_min, "risk_h": a.risk_h,
                          "boot": a.boot, "technique_model": TECH_MODEL, "web_scores": WEB_SCORES},
               "forwards_total": int(len(fw)), "forwards_between_corpus_channels": int(len(fw_in)), "modes": {}}
    J_main = C_main = None
    for mode, kinds in (("telegram", {"telegram"}), ("with_sites", {"telegram", "web"})):
        if mode == "with_sites" and not a.article_events:
            continue
        J, C, exc = build(items, src, a, kinds)
        summary["modes"][mode] = mode_summary(J, C, exc, src, a, rng, full=True)
        print(f"[{mode}] каскадів {len(C)}, ребер {int((J.order > 0).sum())}", flush=True)
        J_main, C_main = J, C
    since = pd.Timestamp(a.common_since, tz="UTC")
    J, C, exc = build(items, src, a, {"telegram"}, since=since)
    summary["robustness"] = {f"telegram_since_{a.common_since}": mode_summary(J, C, exc, src, a, rng, full=False)}
    if a.robust_events:
        it2 = load_items(a.robust_events, None, a.art_threshold)
        J, C, exc = build(it2, src, a, {"telegram"})
        summary["robustness"][f"telegram_{a.robust_events}"] = mode_summary(J, C, exc, src, a, rng, full=False)
    J, C, exc = build(items, src, argparse.Namespace(**{**vars(a), "window_h": 3.0}), {"telegram"})
    summary["robustness"]["telegram_window_3h"] = {k: v for k, v in mode_summary(J, C, exc, src, a, rng, full=False).items()
                                                   if k in ("edges_by_type", "mean_virality", "mean_virality_ci", "cross_lang_edges")}

    out.mkdir(parents=True)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    last = "with_sites" if "with_sites" in summary["modes"] else "telegram"
    pd.DataFrame(summary["modes"][last]["sources_detail"]).to_csv(out / "sources.csv", index=False)
    edges(J_main).to_csv(out / "edges.csv", index=False)
    C_main.to_csv(out / "cascades.csv", index=False)
    g = summary["modes"]["telegram"]["groups"]
    for k in GROUPS:
        if k in g:
            x = g[k]
            print(f"  {k:14s} першоджерело {x['originator_share']:.3f} {x['originator_share_ci']} (випадково {x['expected_share_random']:.3f}, "
                  f"lift {x['lift']:.2f} {x['lift_ci']}) · медіана затримки {x['median_lag_min']} хв {x['median_lag_min_ci']}")
    print(f"Готово: {out}")


if __name__ == "__main__":
    main()

"""C6, етап 1 (корпус Telegram): перевірки R1, R2, R7–R9, R14–R18 і стійкість на events_v3 (PREREG.md). Без GPU.

    python research/core/C6_review_dec/review_dec_corpus.py --run review_dec_corpus_v1

Читає готові оцінки постів (technique_scores, моделі фолду 0), події (post_events), тексти й ембедінги подій.
Варіанти сигналу поста:
  1_raw   — k1 базового детектора;            3_lang  — k1 детектора з корекцією мови;
  4_both  — 3_lang + мовно-збалансована поправка на подію на всіх подіях (як у записці);
  5_valid — 3_lang + та сама поправка лише там, де серед інших джерел події є обидві мови (PREREG.md).
Звіт: reports/m3_sqi_e/<run>/metrics.json, channels.csv.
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
from scipy.special import expit, logit
from scipy.stats import chi2, kendalltau, rankdata

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "research" / "core" / "C2_sqi_e"))

from prizma.config import CACHE_DIR, DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.index import sqi  # noqa: E402
from prizma.index.sqi_e import excess_signal_lang_balanced  # noqa: E402
import review_checks as rc  # noqa: E402

R = rc.R
NB = 2000


def q90(a):
    a = np.asarray(a, float)
    a = a[~np.isnan(a)]
    return [R(np.quantile(a, 0.05)), R(np.quantile(a, 0.95))]


# ------------------------------------------------------------------ база порівняння з опціями
def event_base(d, x, pool=None, k=3.0, valid_only=False, on_logit=False, only_type=None):
    """Мовно-збалансована база μ* (як sqi_e.excess_signal_lang_balanced) з опціями:
    pool — маска постів, що можуть бути базою (R16); valid_only — лише події, де інші джерела є обома мовами (варіант 5);
    on_logit — поправка на шкалі логітів (R18); only_type — застосувати лише до постів одного типу бази (R1).
    Повертає x_adj і допоміжні колонки (n_uk_other, n_ru_other, base_type)."""
    v = d[x].to_numpy(float)
    z = logit(np.clip(v, 1e-4, 1 - 1e-4)) if on_logit else v
    m_x = float(v.mean())
    m = float(logit(m_x)) if on_logit else m_x
    pool = np.ones(len(d), bool) if pool is None else pool
    mus, ns = {}, {}
    for lg in ("ru", "uk"):
        is_l = ((d["lang"] == lg).to_numpy() & pool).astype(float)
        zs = pd.Series(z * is_l, index=d.index)
        il = pd.Series(is_l, index=d.index)
        e_sum, e_cnt = zs.groupby(d["event"]).transform("sum"), il.groupby(d["event"]).transform("sum")
        es_sum = zs.groupby([d["event"], d["channel"]]).transform("sum")
        es_cnt = il.groupby([d["event"], d["channel"]]).transform("sum")
        n = (e_cnt - es_cnt).to_numpy()
        mus[lg] = np.where(n > 0, (e_sum - es_sum).to_numpy() / np.where(n > 0, n, 1), np.nan)
        ns[lg] = n
    P = np.column_stack([mus["ru"], mus["uk"]])
    N = np.column_stack([ns["ru"], ns["uk"]])
    has = ~np.isnan(P)
    nl = has.sum(1)
    mu_bal = np.where(nl > 0, np.nanmean(np.where(has, P, np.nan), axis=1), m) if True else None
    n_eff = np.where(nl > 0, np.where(has, N, np.inf).min(1), 0) * nl
    if valid_only:
        n_eff = np.where(nl == 2, n_eff, 0)
    own = d["lang"].to_numpy()
    n_own = np.where(own == "ru", ns["ru"], ns["uk"])
    n_oth = np.where(own == "ru", ns["uk"], ns["ru"])
    btype = np.select([nl == 2, (n_own > 0) & (n_oth == 0), (n_own == 0) & (n_oth > 0)], ["both", "same", "other"], "none")
    if only_type is not None:
        n_eff = np.where(btype == only_type, n_eff, 0)
    mu = (n_eff * np.nan_to_num(mu_bal, nan=m) + k * m) / (n_eff + k)
    adj = m + z - mu
    xa = expit(adj) if on_logit else np.clip(adj, 0, 1)
    xa = np.where(n_eff > 0, xa, v)  # без бази — сигнал без змін
    return xa, btype, ns


# ------------------------------------------------------------------ ефекти групи й мови (регресія A3), кластерний бутстреп
class Effects:
    def __init__(self, d, rng):
        self.chans = sorted(d.channel.unique())
        self.code = pd.Categorical(d.channel, categories=self.chans).codes
        self.X = np.column_stack([np.ones(len(d)), (d.grp == "official_list").to_numpy(float),
                                  (d.grp == "unlabeled").to_numpy(float), (d.lang == "ru").to_numpy(float)])
        C = len(self.chans)
        self.XtX = np.stack([self.X[self.code == c].T @ self.X[self.code == c] for c in range(C)])
        self.idx = [rng.integers(0, C, C) for _ in range(NB)]

    def fit(self, y, sel=None):
        y = np.asarray(y, float)
        Xty = np.stack([self.X[self.code == c].T @ y[self.code == c] for c in range(len(self.chans))])
        XtX = self.XtX if sel is None else np.stack([self.X[(self.code == c) & sel].T @ self.X[(self.code == c) & sel] for c in range(len(self.chans))])
        if sel is not None:
            Xty = np.stack([self.X[(self.code == c) & sel].T @ y[(self.code == c) & sel] for c in range(len(self.chans))])
        full = np.linalg.solve(XtX.sum(0), Xty.sum(0))
        B = []
        for i in self.idx:
            A = XtX[i].sum(0)
            if np.linalg.matrix_rank(A) < 4:
                continue
            B.append(np.linalg.solve(A, Xty[i].sum(0)))
        return full, np.array(B)


def eff_summary(full, B):
    return {"group": {"coef": R(full[1]), "ci90": q90(B[:, 1])}, "language": {"coef": R(full[3]), "ci90": q90(B[:, 3])}}


def eff_diff(fa, Ba, fb, Bb, i):
    n = min(len(Ba), len(Bb))
    return {"diff": R(fa[i] - fb[i]), "ci90": q90(Ba[:n, i] - Bb[:n, i])}


# ------------------------------------------------------------------ логістична регресія Ферта (R8)
def firth(X, y, iters=100):
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = expit(X @ b)
        W = p * (1 - p)
        XtWX = X.T @ (X * W[:, None])
        inv = np.linalg.inv(XtWX)
        h = np.einsum("ij,jk,ik->i", X * np.sqrt(W)[:, None], inv, X * np.sqrt(W)[:, None])
        step = inv @ (X.T @ (y - p + h * (0.5 - p)))
        b += step
        if np.abs(step).max() < 1e-8:
            break
    p = expit(X @ b)
    W = p * (1 - p)
    ll = np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)) + 0.5 * np.linalg.slogdet(X.T @ (X * W[:, None]))[1]
    return b, ll


def partial_spearman(a, b, controls):
    ra, rb = rankdata(a), rankdata(b)
    C = np.column_stack([np.ones(len(a))] + [c for c in controls])
    res = lambda v: v - C @ np.linalg.lstsq(C, v, rcond=None)[0]
    x, y = res(ra), res(rb)
    return float(np.corrcoef(x, y)[0, 1])


def norm_text(t):
    t = re.sub(r"https?://\S+|@\w+|#\w+", " ", str(t).lower())
    t = re.sub(r"[^\w]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# ------------------------------------------------------------------ головна
def build(events_run):
    data, ch = rc.load(events_run)
    eb, ea = excess_signal_lang_balanced(data[rc.BASE]), excess_signal_lang_balanced(data[rc.AUG])
    d = ea.rename(columns={"k1": "k1_a", "x_adj": "xadj_a"})
    d = d.merge(eb[["channel", "msg_id", "k1", "x_adj"]].rename(columns={"k1": "k1_b", "x_adj": "xadj_b"}), on=["channel", "msg_id"])
    return d.reset_index(drop=True), ch


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    rng = np.random.default_rng(2026)
    d, ch = build("events_v2")
    M = {"run": a.run, "posts": int(len(d)), "channels": int(d.channel.nunique()), "events_run": "events_v2"}

    # перевірка власної реалізації бази на збіг з бібліотечною (варіант 4)
    x4, btype, ns = event_base(d, "k1_a")
    M["check_reimplementation_max_abs_diff"] = R(np.abs(x4 - d.xadj_a.to_numpy()).max(), 8)
    d["x5"], _, _ = event_base(d, "k1_a", valid_only=True)
    d["btype"] = btype
    M["base_type_share"] = {g: {t: R(v) for t, v in s.value_counts(normalize=True).items()} for g, s in d.groupby("grp")["btype"]}
    M["base_type_share_all"] = {t: R(v) for t, v in d.btype.value_counts(normalize=True).items()}

    VAR = {"1_raw": "k1_b", "3_lang": "k1_a", "4_both": "xadj_a", "5_valid": "x5"}
    E = Effects(d, rng)
    fits = {v: E.fit(d[c]) for v, c in VAR.items()}
    M["effects"] = {v: eff_summary(*f) for v, f in fits.items()}
    M["effects_diff"] = {f"{x}-{y}": {"language": eff_diff(*fits[x], *fits[y], 3), "group": eff_diff(*fits[x], *fits[y], 1)}
                         for x, y in (("4_both", "3_lang"), ("5_valid", "3_lang"), ("5_valid", "1_raw"), ("4_both", "1_raw"), ("3_lang", "1_raw"))}

    # ---------- R1: поправка лише для одного типу бази
    R1 = {}
    for t in ("both", "same", "other"):
        xt, _, _ = event_base(d, "k1_a", only_type=t)
        f = E.fit(xt)
        R1[t] = {"share_posts": R((d.btype == t).mean()), "language": eff_diff(*f, *fits["3_lang"], 3), "group": eff_diff(*f, *fits["3_lang"], 1)}
    one = abs(R1["same"]["language"]["diff"]) + abs(R1["other"]["language"]["diff"])
    R1["rule"] = {"sum_abs_language_same_other": R(one), "abs_language_both": R(abs(R1["both"]["language"]["diff"])),
                  "scenario": "S1 (падіння ефектів дають одномовні події)" if one > abs(R1["both"]["language"]["diff"]) else "S2 (дають двомовні події)"}
    M["R1_decomposition"] = R1

    # ---------- R2: лише пости з базою
    sel = (d.n_other > 0).to_numpy()
    f3, f4 = E.fit(d.k1_a, sel), E.fit(d.xadj_a, sel)
    M["R2_only_posts_with_base"] = {"share_posts": R(sel.mean()), "language_4_minus_3": eff_diff(*f4, *f3, 3),
                                    "language_4_minus_3_all_posts": M["effects_diff"]["4_both-3_lang"]["language"],
                                    "rule_abs_lt_0.005": bool(abs(f4[0][3] - f3[0][3]) < 0.005)}

    # ---------- індекси каналів і AUC
    T = pd.DataFrame({v: sqi.source_scores(d, signal=c, bootstrap=False)[0].set_index("channel")["SQI"] for v, c in VAR.items()})
    T = T.join(ch.set_index("channel")[["grp", "ref_label"]])
    T["share_ru"] = d.groupby("channel")["lang"].apply(lambda s: (s == "ru").mean())
    L = T[T.ref_label.isin(["high", "low"])]
    low = (L.ref_label == "low").to_numpy()
    M["auc"] = {v: R(rc.auc_pairs(L[v].to_numpy(), low)) for v in VAR}
    M["auc_share_ru"] = R(rc.auc_pairs(-L.share_ru.to_numpy(), low))
    boots = {v: [] for v in list(VAR) + ["share_ru"]}
    for _ in range(NB):
        i = rng.integers(0, len(L), len(L))
        if low[i].all() or (~low[i]).all():
            continue
        for v in VAR:
            boots[v].append(rc.auc_pairs(L[v].to_numpy()[i], low[i]))
        boots["share_ru"].append(rc.auc_pairs(-L.share_ru.to_numpy()[i], low[i]))
    M["auc_ci90"] = {v: q90(b) for v, b in boots.items()}
    M["auc_diff"] = {f"{x}-{y}": {"diff": R(M["auc"][x] - M["auc"][y]), "ci90": q90(np.array(boots[x]) - np.array(boots[y]))}
                     for x, y in (("5_valid", "3_lang"), ("5_valid", "1_raw"), ("4_both", "5_valid"))}

    # ---------- R7: групи в межах однієї мови (середнє за каналами)
    def within(sig, lang):
        z = d[d.lang == lang] if lang else d
        cm = z.groupby("channel")[sig].agg(["mean", "size"])
        cm = cm[cm["size"] >= 100].join(ch.set_index("channel")["grp"])
        A, B = cm[cm.grp == "official_list"]["mean"].to_numpy(), cm[cm.grp == "imi_white"]["mean"].to_numpy()
        if len(A) < 2 or len(B) < 2:
            return {"n_lists": int(len(A)), "n_imi": int(len(B)), "note": "менше 2 каналів у групі"}
        bs = [rng.choice(A, len(A)).mean() - rng.choice(B, len(B)).mean() for _ in range(NB)]
        return {"n_lists": int(len(A)), "n_imi": int(len(B)), "diff": R(A.mean() - B.mean()), "ci90": q90(bs),
                "imi_channels": cm[cm.grp == "imi_white"].index.tolist()}
    R7 = {}
    for sig in ("k1_a", "x5", "k1_b"):
        R7[sig] = {"all": within(sig, None), "ru": within(sig, "ru"), "uk": within(sig, "uk")}
        al, ru = R7[sig]["all"], R7[sig]["ru"]
        if "diff" in ru:
            R7[sig]["rule"] = {"ratio_ru_to_all": R(ru["diff"] / al["diff"]),
                               "passes": bool(ru["ci90"][0] > 0 and ru["diff"] >= 0.5 * al["diff"])}
    M["R7_within_language"] = R7

    # ---------- R8: логістична регресія Ферта
    def z_(v):
        return (v - v.mean()) / v.std()
    y = low.astype(float)
    X1 = np.column_stack([np.ones(len(L)), z_(L.share_ru.to_numpy())])
    X2 = np.column_stack([X1, z_(L["5_valid"].to_numpy())])
    b1, ll1 = firth(X1, y)
    b2, ll2 = firth(X2, y)
    lr = 2 * (ll2 - ll1)
    M["R8_firth"] = {"coef_share_ru": R(b2[1]), "coef_sqi_e": R(b2[2]), "lr_stat": R(lr), "p": R(chi2.sf(max(lr, 0), 1)),
                     "coef_share_ru_alone": R(b1[1]), "n": int(len(L)),
                     "note": "y = 1 для каналів з переліків; від'ємний коефіцієнт SQI-E — нижчий індекс у переліків"}

    # ---------- R9: однакові тексти в каналах різних груп
    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    tx = pd.read_sql("select channel, msg_id, text from posts", src)
    src.close()
    dd = d.merge(tx, on=["channel", "msg_id"])
    dd["nt"] = dd.text.map(norm_text)
    dd = dd[dd.nt.str.len() >= 80]
    g = dd.groupby("nt")
    multi = dd[g.grp.transform("nunique") >= 2]
    rows = []
    for _, z in multi.groupby("nt"):
        isl = z.grp == "official_list"
        if isl.any() and (~isl).any():
            rows.append({"n": len(z), "k1_diff": z.loc[isl, "k1_a"].mean() - z.loc[~isl, "k1_a"].mean(),
                         "x4_diff": z.loc[isl, "xadj_a"].mean() - z.loc[~isl, "xadj_a"].mean(),
                         "x5_diff": z.loc[isl, "x5"].mean() - z.loc[~isl, "x5"].mean(), "lang": z.lang.iloc[0]})
    G = pd.DataFrame(rows)
    R9 = {"texts": int(len(G)), "posts": int(G.n.sum()) if len(G) else 0}
    if len(G):
        for c in ("k1_diff", "x4_diff", "x5_diff"):
            v = G[c].to_numpy()
            bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(NB)]
            R9[c] = {"mean": R(v.mean()), "ci90": q90(bs), "mean_abs": R(np.abs(v).mean())}
        R9["langs"] = G.lang.value_counts().to_dict()
        for c in ("x4_diff", "x5_diff"):
            R9[c]["passes"] = bool(abs(R9[c]["mean"]) < 0.02 and R9[c]["ci90"][0] <= 0 <= R9[c]["ci90"][1])
    M["R9_identical_texts"] = R9  # точні копії (за PREREG)

    # ---------- R14/R15: експозиція каналу до подій за оцінками інших джерел
    e_sum = d.groupby("event").k1_b.transform("sum")
    e_cnt = d.groupby("event").k1_b.transform("count")
    es_sum = d.groupby(["event", "channel"]).k1_b.transform("sum")
    es_cnt = d.groupby(["event", "channel"]).k1_b.transform("count")
    n_o = e_cnt - es_cnt
    d["mu_raw_other"] = np.where(n_o > 0, (e_sum - es_sum) / n_o.replace(0, np.nan), np.nan)
    T["exposure"] = d.groupby("channel").mu_raw_other.mean()
    T["exposure_posts"] = d.groupby("channel").mu_raw_other.count()
    ctrl = lambda Z: [(Z.grp == "official_list").to_numpy(float), (Z.grp == "unlabeled").to_numpy(float), rankdata(Z.share_ru)]
    rho = {v: partial_spearman(T.exposure.to_numpy(), T[v].to_numpy(), ctrl(T)) for v in VAR}
    B = {v: [] for v in VAR}
    for _ in range(NB):
        Z = T.iloc[rng.integers(0, len(T), len(T))]
        if Z.grp.nunique() < 3:
            continue
        for v in VAR:
            try:
                B[v].append(partial_spearman(Z.exposure.to_numpy(), Z[v].to_numpy(), ctrl(Z)))
            except Exception:
                B[v].append(np.nan)
    B = {v: np.array(x) for v, x in B.items()}
    M["R14_H1prime"] = {"partial_spearman_exposure_vs_SQI": {v: {"rho": R(rho[v]), "ci90": q90(B[v])} for v in VAR},
                        "passes_raw": bool(not (q90(B["1_raw"])[0] <= 0 <= q90(B["1_raw"])[1])), "channels": int(len(T))}
    M["R15_H2prime"] = {f"|{v}|-|1_raw|": {"diff": R(abs(rho[v]) - abs(rho["1_raw"])), "ci90": q90(np.abs(B[v]) - np.abs(B["1_raw"]))}
                        for v in ("3_lang", "4_both", "5_valid")}

    # ---------- R16: стійкість варіанта 5 до складу бази
    chans = np.array(sorted(d.channel.unique()))
    taus, med, mx = [], [], []
    for _ in range(20):
        drop = rng.choice(chans, int(round(0.3 * len(chans))), replace=False)
        xs, _, _ = event_base(d, "k1_a", pool=~d.channel.isin(drop).to_numpy(), valid_only=True)
        s = sqi.source_scores(d.assign(_x=xs), signal="_x", bootstrap=False)[0].set_index("channel")["SQI"]
        taus.append(kendalltau(s[T.index], T["5_valid"]).statistic)
        dif = (s[T.index] - T["5_valid"]).abs()
        med.append(dif.median()); mx.append(dif.max())
    M["R16_pool_robustness"] = {"kendall_median": R(np.median(taus)), "kendall_min": R(min(taus)),
                                "median_abs_shift": R(np.median(med), 2), "max_abs_shift": R(max(mx), 2),
                                "passes": bool(np.median(taus) >= 0.9 and np.median(med) < 3)}

    # ---------- R18: поправка на шкалі логітів (варіант 5)
    d["x5_logit"], _, _ = event_base(d, "k1_a", valid_only=True, on_logit=True)
    d["x4_logit"], _, _ = event_base(d, "k1_a", on_logit=True)
    for v, c in (("5_logit", "x5_logit"), ("4_logit", "x4_logit")):
        fits[v] = E.fit(d[c])
        M["effects"][v] = eff_summary(*fits[v])
        s = sqi.source_scores(d, signal=c, bootstrap=False)[0].set_index("channel")["SQI"]
        T[v] = s
        M["auc"][v] = R(rc.auc_pairs(s[L.index].to_numpy(), low))
    M["R18_logit_scale"] = {"language_5_logit_minus_3": eff_diff(*fits["5_logit"], *fits["3_lang"], 3),
                            "group_5_logit_minus_3": eff_diff(*fits["5_logit"], *fits["3_lang"], 1),
                            "kendall_5_logit_vs_5": R(kendalltau(T["5_logit"], T["5_valid"]).statistic)}

    # ---------- R17: мовне зміщення групування подій
    z = np.load(CACHE_DIR / "events_e5_clean.npz")
    keys, emb = z["keys"], z["emb"]
    emb = emb / np.linalg.norm(emb, axis=1, keepdims=True)
    meta = d.assign(key=d.channel + ":" + d.msg_id.astype(str))[["key", "channel", "lang", "event", "date"]]
    an = sqlite3.connect(DATA_DIR / "analysis.sqlite")
    ev3 = pd.read_sql("select channel, msg_id, event as event3 from post_events where run = 'events_v3'", an)
    an.close()
    ev3["key"] = ev3.channel + ":" + ev3.msg_id.astype(str)
    meta = meta.merge(ev3[["key", "event3"]], on="key", how="left")
    pos = pd.Series(np.arange(len(keys)), index=keys)
    meta = meta[meta.key.isin(pos.index)].sort_values("date").reset_index(drop=True)
    Em = emb[pos[meta.key].to_numpy()]
    tt = meta.date.astype("int64").to_numpy() / 3.6e12
    chc = pd.Categorical(meta.channel).codes
    best_j, best_s = np.full(len(meta), -1), np.zeros(len(meta))
    step = 2000
    for i0 in range(0, len(meta), step):
        i1 = min(i0 + step, len(meta))
        lo_, hi_ = np.searchsorted(tt, tt[i0] - 48), np.searchsorted(tt, tt[i1 - 1] + 48, side="right")
        S = Em[i0:i1] @ Em[lo_:hi_].T
        dt = np.abs(tt[i0:i1, None] - tt[None, lo_:hi_])
        S[(dt > 48) | (chc[i0:i1, None] == chc[None, lo_:hi_])] = -1
        j = S.argmax(1)
        best_j[i0:i1], best_s[i0:i1] = j + lo_, S[np.arange(i1 - i0), j]
    idx = np.arange(len(meta))
    mutual = (best_j >= 0) & (best_j[best_j] == idx) & (idx < best_j)
    res17 = {}
    for thr in (0.93, 0.95):
        ii = idx[mutual & (best_s >= thr)]
        jj = best_j[ii]
        cross = meta.lang.to_numpy()[ii] != meta.lang.to_numpy()[jj]
        r_ = {}
        for evc in ("event", "event3"):
            same = meta[evc].to_numpy()[ii] == meta[evc].to_numpy()[jj]
            bc = [same[cross].mean(), same[~cross].mean()]
            bs = []
            for _ in range(NB):
                k_ = rng.integers(0, len(ii), len(ii))
                bs.append(same[k_][cross[k_]].mean() - same[k_][~cross[k_]].mean())
            r_[evc] = {"same_event_cross_lang": R(bc[0]), "same_event_same_lang": R(bc[1]), "diff": R(bc[0] - bc[1]), "ci90": q90(bs)}
        res17[str(thr)] = {"pairs": int(len(ii)), "cross_lang_pairs": int(cross.sum()), **r_}
    res17["passes_no_bias"] = bool(abs(res17["0.93"]["event"]["diff"]) <= 0.10)
    M["R17_event_grouping"] = res17

    # ---------- R9 (розширення, відхилення від PREREG): точних копій замало, тож беремо майже дослівні
    # однакомовні передруки (e5 ≥ 0,97, взаємно найкращі в межах 48 год) з каналу з переліків і каналу іншої групи
    key2 = d.assign(key=d.channel + ":" + d.msg_id.astype(str)).set_index("key")
    grp_m = meta.key.map(key2.grp).to_numpy()
    lang_m = meta.lang.to_numpy()
    ii = idx[mutual & (best_s >= 0.97)]
    jj = best_j[ii]
    ok = (lang_m[ii] == lang_m[jj]) & ((grp_m[ii] == "official_list") != (grp_m[jj] == "official_list"))
    ii, jj = ii[ok], jj[ok]
    li = np.where(grp_m[ii] == "official_list", ii, jj)
    oi = np.where(grp_m[ii] == "official_list", jj, ii)
    kl, ko = meta.key.to_numpy()[li], meta.key.to_numpy()[oi]
    R9n = {"pairs": int(len(li)), "langs": pd.Series(lang_m[li]).value_counts().to_dict(),
           "other_groups": pd.Series(grp_m[oi]).value_counts().to_dict()}
    for c in ("k1_a", "xadj_a", "x5"):
        v = key2.loc[kl, c].to_numpy() - key2.loc[ko, c].to_numpy()
        bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(NB)]
        R9n[c] = {"mean_lists_minus_other": R(v.mean()), "ci90": q90(bs), "mean_abs": R(np.abs(v).mean())}
    for c in ("xadj_a", "x5"):
        # поправка не повинна збільшувати розрив між копіями порівняно з самим детектором
        v = (key2.loc[kl, c].to_numpy() - key2.loc[ko, c].to_numpy()) - (key2.loc[kl, "k1_a"].to_numpy() - key2.loc[ko, "k1_a"].to_numpy())
        bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(NB)]
        R9n[f"{c}_added_by_correction"] = {"mean": R(v.mean()), "ci90": q90(bs),
                                           "passes": bool(abs(v.mean()) < 0.02 and q90(bs)[0] <= 0 <= q90(bs)[1])}
    M["R9_near_duplicates"] = R9n

    # ---------- R14b (описово): експозиція лише за постами з двомовною базою (мовно-збалансоване середнє інших)
    xb, bt_, _ = event_base(d, "k1_b", valid_only=True)
    d["mu_bal_b"] = np.where(bt_ == "both", d.k1_b - (xb - d.k1_b.mean()), np.nan)
    T["exposure_bilingual"] = d.groupby("channel").mu_bal_b.mean()
    Tb = T[T.exposure_bilingual.notna()]
    rb = {v: partial_spearman(Tb.exposure_bilingual.to_numpy(), Tb[v].to_numpy(), ctrl(Tb)) for v in VAR}
    Bb = {v: [] for v in VAR}
    for _ in range(NB):
        Z = Tb.iloc[rng.integers(0, len(Tb), len(Tb))]
        if Z.grp.nunique() < 3:
            continue
        for v in VAR:
            Bb[v].append(partial_spearman(Z.exposure_bilingual.to_numpy(), Z[v].to_numpy(), ctrl(Z)))
    M["R14b_exposure_bilingual_events"] = {v: {"rho": R(rb[v]), "ci90": q90(Bb[v])} for v in VAR}
    M["R14b_note"] = ("Описово: експозиція за двомовними подіями, де база не збігається з мовною спільнотою; "
                      "відрізняє склад подій від поведінки сусідньої спільноти")

    # ---------- стійкість на events_v3: AUC і ефекти варіантів 1–5
    d3, _ = build("events_v3")
    d3["x5"], _, _ = event_base(d3, "k1_a", valid_only=True)
    E3 = Effects(d3, rng)
    T3 = pd.DataFrame({v: sqi.source_scores(d3, signal=c, bootstrap=False)[0].set_index("channel")["SQI"]
                       for v, c in {**VAR, "2_event": "xadj_b"}.items()}).join(ch.set_index("channel")["ref_label"])
    L3 = T3[T3.ref_label.isin(["high", "low"])]
    M["events_v3"] = {"auc": {v: R(rc.auc_pairs(L3[v].to_numpy(), (L3.ref_label == "low").to_numpy())) for v in list(VAR) + ["2_event"]},
                      "effects": {v: eff_summary(*E3.fit(d3[c])) for v, c in VAR.items()}}

    rep = REPORTS_DIR / "m3_sqi_e" / a.run
    rep.mkdir(parents=True, exist_ok=False)
    (rep / "metrics.json").write_text(json.dumps(M, ensure_ascii=False, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)), encoding="utf-8")
    T.round(4).to_csv(rep / "channels.csv", encoding="utf-8-sig")
    print(json.dumps(M, ensure_ascii=False, indent=1, default=str)[:6000])
    print("Звіт:", rep)


if __name__ == "__main__":
    main()

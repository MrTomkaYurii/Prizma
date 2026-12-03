"""Додаткові перевірки індексу SQI-E за зауваженнями рецензентів (_archive/thesis_v3_review/PLAN.md, етап A).

    python research/core/C2_sqi_e/review_checks.py --run review_checks_v1

Нічого не навчає: читає готові оцінки постів (technique_scores) і події (post_events) з analysis.sqlite.
Результат: reports/m3_sqi_e/<run>/metrics.json (+ channels.csv). Пункти A1–A13 плану позначено в коментарях.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, spearmanr

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))

from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.index import sqi, validate  # noqa: E402
from prizma.index.sqi_e import excess_signal_lang_balanced  # noqa: E402

BASE, AUG = "gemma2_2b_lora_v1_fold0", "gemma2_2b_lora_aug_v1_fold0"
PCOLS = ["p_straw_man", "p_appeal_to_fear", "p_fud", "p_bandwagon", "p_whataboutism", "p_loaded_language",
         "p_glittering_generalities", "p_euphoria", "p_cherry_picking", "p_cliche"]
VARS = {"1_raw": "k1_b", "2_event": "xadj_b", "3_lang": "k1_a", "4_both": "xadj_a"}
R = lambda v, n=4: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), n)
Q = lambda a, lo=0.05, hi=0.95: [R(np.quantile(a, lo)), R(np.quantile(a, hi))]


def load(events_run):
    an = sqlite3.connect(DATA_DIR / "analysis.sqlite")
    sc = pd.read_sql(f"select channel, msg_id, model, lang, k1, {', '.join(PCOLS)} from technique_scores "
                     "where model in (?, ?)", an, params=(BASE, AUG))
    pe = pd.read_sql("select channel, msg_id, event from post_events where run = ?", an, params=(events_run,))
    an.close()
    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    po = pd.read_sql("select channel, msg_id, date from posts", src)
    ch = pd.read_sql("select handle as channel, grp, ref_label from channels", src)
    src.close()
    out = {}
    for tag in (BASE, AUG):
        d = sc[sc.model == tag].merge(pe, on=["channel", "msg_id"]).merge(po, on=["channel", "msg_id"]).merge(ch, on="channel", how="left")
        d["date"] = pd.to_datetime(d["date"], utc=True)
        out[tag] = d[d["channel"] != "frontliner_ua"].reset_index(drop=True)
    return out, ch


def auc_pairs(score, low):
    """Частка пар (низька, висока якість), у яких індекс каналу «низької» групи нижчий (нічия = 0,5)."""
    a, b = score[low], score[~low]
    if len(a) == 0 or len(b) == 0:
        return np.nan
    diff = b[None, :] - a[:, None]
    return float(((diff > 0) + 0.5 * (diff == 0)).mean())


def per_lang_shrink(df, x="k1", k=3.0):
    """A7: монотонний варіант бази порівняння — середнє інших джерел кожної мови окремо згладжується до середнього
    корпусу (сила k), потім мови усереднюються з рівними вагами. Додавання поста не може зменшити довіру до бази."""
    d = df.copy()
    m = float(d[x].mean())
    mus = []
    for lg in sorted(d["lang"].dropna().unique()):
        is_l = (d["lang"] == lg).astype(float)
        xs = d[x] * is_l
        e_sum, e_cnt = xs.groupby(d["event"]).transform("sum"), is_l.groupby(d["event"]).transform("sum")
        es_sum = xs.groupby([d["event"], d["channel"]]).transform("sum")
        es_cnt = is_l.groupby([d["event"], d["channel"]]).transform("sum")
        n = e_cnt - es_cnt
        mu = np.where(n > 0, (e_sum - es_sum) / n.replace(0, np.nan), m)
        mus.append((n * np.nan_to_num(mu, nan=m) + k * m) / (n + k))
    d["mu_other"] = np.mean(mus, axis=0)
    d["r"] = d[x] - d["mu_other"]
    d["x_adj"] = np.clip(m + d["r"], 0.0, 1.0)
    return d


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--events-run", default="events_v2")
    ap.add_argument("--n-boot", type=int, default=5000)
    a = ap.parse_args()
    rng = np.random.default_rng(2026)
    data, ch = load(a.events_run)
    eb, ea = excess_signal_lang_balanced(data[BASE]), excess_signal_lang_balanced(data[AUG])
    d = ea.rename(columns={"k1": "k1_a", "x_adj": "xadj_a"})
    d = d.merge(eb[["channel", "msg_id", "k1", "x_adj"]].rename(columns={"k1": "k1_b", "x_adj": "xadj_b"}), on=["channel", "msg_id"])
    M = {"posts": int(len(d)), "channels": int(d.channel.nunique()), "events_run": a.events_run,
         "excluded_channel": "frontliner_ua (API не віддає постів; 12 постів у events)"}

    # ---------- індекси чотирьох варіантів, параметри згладжування (A6)
    tabs, priors = {}, {}
    for v, col in VARS.items():
        t, pr = sqi.source_scores(d, signal=col, bootstrap=False)
        tabs[v], priors[v] = t.set_index("channel"), pr
    T = pd.DataFrame({v: tabs[v]["SQI"] for v in VARS})
    T["W"] = tabs["4_both"]["W"]
    T["posts"] = tabs["4_both"]["posts"]
    T = T.join(ch.set_index("channel")[["grp", "ref_label"]])
    T["share_ru"] = d.groupby("channel")["lang"].apply(lambda s: (s == "ru").mean())
    T["ci_lo"], T["ci_hi"] = tabs["4_both"]["SQI_ci_lo"], tabs["4_both"]["SQI_ci_hi"]
    M["A6_prior"] = {v: {k_: R(x_) for k_, x_ in pr.items() if k_ in ("alpha", "beta", "m", "n0", "within_var")} for v, pr in priors.items()}
    M["A6_W"] = {"min": R(T.W.min(), 1), "median": R(T.W.median(), 1), "textyorgua": R(T.W.get("textyorgua"), 1),
                 "channels_W_below_20": T.index[T.W < 20].tolist(),
                 "shrink_weight_textyorgua": R(priors["4_both"]["n0"] / (priors["4_both"]["n0"] + T.W.get("textyorgua")))}
    m_a = float(d.k1_a.mean())
    pre = m_a + d["r"]
    M["A6_clip"] = {"m": R(m_a), "share_clipped_low": R((pre < 0).mean()), "share_clipped_high": R((pre > 1).mean()),
                    "mean_x_adj_minus_unclipped": R((d.xadj_a - pre).mean())}

    # ---------- A1: AUC з інтервалами, парні різниці (бутстреп за каналами з еталонною міткою)
    L = T[T.ref_label.isin(["high", "low"])]
    low = (L.ref_label == "low").to_numpy()
    S = {v: L[v].to_numpy() for v in VARS}
    M["A1_auc"] = {v: R(auc_pairs(S[v], low)) for v in VARS}
    M["A1_pairs_correct"] = {v: f"{int(round(auc_pairs(S[v], low) * low.sum() * (~low).sum()))} з {int(low.sum() * (~low).sum())}" for v in VARS}
    B = {v: [] for v in VARS}
    n = len(L)
    for _ in range(a.n_boot):
        i = rng.integers(0, n, n)
        if low[i].all() or (~low[i]).all():
            continue
        for v in VARS:
            B[v].append(auc_pairs(S[v][i], low[i]))
    B = {v: np.array(x) for v, x in B.items()}
    M["A1_auc_ci90"] = {v: Q(B[v]) for v in VARS}
    M["A1_auc_ci95"] = {v: Q(B[v], 0.025, 0.975) for v in VARS}
    M["A1_auc_diff"] = {f"{x}-{y}": {"diff": R(M["A1_auc"][x] - M["A1_auc"][y]), "ci90": Q(B[x] - B[y]),
                                      "ci95": Q(B[x] - B[y], 0.025, 0.975), "share_boot_positive": R((B[x] - B[y] > 0).mean())}
                        for x, y in (("4_both", "1_raw"), ("3_lang", "1_raw"), ("2_event", "1_raw"), ("4_both", "3_lang"))}

    # ---------- A2: базова лінія «частка російськомовних постів» і перевірка за фіксованої мови
    M["A2_auc_share_ru"] = R(auc_pairs(-L.share_ru.to_numpy(), low))
    ru_ch = T[T.share_ru > 0.8]
    lo_ru = (ru_ch.grp == "official_list").to_numpy()
    M["A2_ru_channels"] = {"lists": ru_ch.index[lo_ru].tolist(), "others": ru_ch.index[~lo_ru].tolist(),
                           "auc_lists_vs_other_ru": {v: R(auc_pairs(ru_ch[v].to_numpy(), lo_ru)) for v in VARS},
                           "sqi_e_other_ru": {c: R(ru_ch.loc[c, "4_both"], 1) for c in ru_ch.index[~lo_ru]}}
    dr = d[d.lang == "ru"]
    cnt = dr.groupby("channel").size()
    keep = cnt.index[cnt >= 100]
    ru_idx = {}
    for v, col in VARS.items():
        t, _ = sqi.source_scores(dr[dr.channel.isin(keep)], signal=col, bootstrap=False)
        ru_idx[v] = t.set_index("channel")["SQI"]
    RT = pd.DataFrame(ru_idx).join(ch.set_index("channel")[["grp"]])
    RT["ru_posts"] = cnt
    M["A2_index_on_ru_posts_only"] = {
        "channels": {c: {"grp": r.grp, "ru_posts": int(r.ru_posts), "SQI": R(r["1_raw"], 1), "SQI_E": R(r["4_both"], 1)} for c, r in RT.iterrows()},
        "auc_lists_vs_rest": {v: R(auc_pairs(RT[v].to_numpy(), (RT.grp == "official_list").to_numpy())) for v in VARS}}

    # ---------- A3: комірки «група × мова», регресія (2.14) з достатніх статистик, leave-one-channel-out; A4: парні різниці
    cell = d.groupby(["grp", "lang"]).agg(posts=("k1_a", "size"), channels=("channel", "nunique"), mean_raw=("k1_b", "mean"),
                                          mean_both=("xadj_a", "mean")).reset_index()
    chan_cell = d.groupby(["grp", "lang", "channel"]).size().reset_index(name="n")
    cell["channels_ge50_posts"] = [int(((chan_cell.grp == g) & (chan_cell.lang == l) & (chan_cell.n >= 50)).sum()) for g, l in zip(cell.grp, cell.lang)]
    M["A3_cells"] = [{k_: (R(x_) if isinstance(x_, float) else (int(x_) if isinstance(x_, (int, np.integer)) else x_)) for k_, x_ in r.items()}
                     for r in cell.to_dict("records")]
    chans = sorted(d.channel.unique())
    X = np.column_stack([np.ones(len(d)), (d.grp == "official_list").to_numpy(float), (d.grp == "unlabeled").to_numpy(float),
                         (d.lang == "ru").to_numpy(float)])
    code = pd.Categorical(d.channel, categories=chans).codes
    XtX = np.zeros((len(chans), 4, 4))
    Xty = {v: np.zeros((len(chans), 4)) for v in VARS}
    for c in range(len(chans)):
        Xc = X[code == c]
        XtX[c] = Xc.T @ Xc
        for v, col in VARS.items():
            Xty[v][c] = Xc.T @ d[col].to_numpy(float)[code == c]

    def solve(idx):
        A = XtX[idx].sum(0)
        if np.linalg.matrix_rank(A) < 4:
            return None
        return {v: np.linalg.solve(A, Xty[v][idx].sum(0)) for v in VARS}

    full = solve(np.arange(len(chans)))
    M["A3_effects"] = {v: {"group": R(full[v][1]), "unlabeled": R(full[v][2]), "language": R(full[v][3])} for v in VARS}
    bs, skipped = {v: [] for v in VARS}, 0
    for _ in range(a.n_boot):
        s = solve(rng.integers(0, len(chans), len(chans)))
        if s is None:
            skipped += 1
            continue
        for v in VARS:
            bs[v].append(s[v])
    bs = {v: np.array(x) for v, x in bs.items()}
    M["A3_boot"] = {"n_ok": int(len(bs["1_raw"])), "skipped_degenerate": skipped,
                    "note": "у регресію входять і 7 каналів без мітки (окремий доданок), тому ефект мови оцінюється не лише з radiosvoboda"}
    M["A3_effects_ci90"] = {v: {"group": Q(bs[v][:, 1]), "language": Q(bs[v][:, 3])} for v in VARS}
    M["A4_language_effect_diff"] = {f"{x}-{y}": {"diff": R(full[x][3] - full[y][3]), "ci90": Q(bs[x][:, 3] - bs[y][:, 3]),
                                                 "ci95": Q(bs[x][:, 3] - bs[y][:, 3], 0.025, 0.975),
                                                 "share_boot_negative": R((bs[x][:, 3] - bs[y][:, 3] < 0).mean())}
                                    for x, y in (("4_both", "1_raw"), ("3_lang", "1_raw"), ("4_both", "3_lang"), ("2_event", "1_raw"))}
    M["A4_group_effect_diff"] = {f"{x}-{y}": {"diff": R(full[x][1] - full[y][1]), "ci90": Q(bs[x][:, 1] - bs[y][:, 1])}
                                 for x, y in (("4_both", "1_raw"), ("4_both", "3_lang"), ("2_event", "1_raw"))}
    loo = {}
    for c, name in enumerate(chans):
        s = solve(np.array([k for k in range(len(chans)) if k != c]))
        row = {"lang_1_raw": R(s["1_raw"][3]), "lang_4_both": R(s["4_both"][3]), "group_4_both": R(s["4_both"][1])} if s else {}
        if name in L.index:
            keep_ = L.index != name
            row["auc_1_raw"], row["auc_4_both"] = R(auc_pairs(S["1_raw"][keep_], low[keep_])), R(auc_pairs(S["4_both"][keep_], low[keep_]))
        loo[name] = row
    M["A3_leave_one_out"] = loo
    M["A3_loo_range"] = {k_: [min(r[k_] for r in loo.values() if k_ in r), max(r[k_] for r in loo.values() if k_ in r)]
                         for k_ in ("lang_1_raw", "lang_4_both", "group_4_both", "auc_1_raw", "auc_4_both")}

    # ---------- A5: частка постів без поправки на подію за групами
    d["adj"] = d["n_other"] > 0
    M["A5_share_posts_with_event_base"] = {g: R(x_) for g, x_ in d.groupby("grp")["adj"].mean().items()}
    M["A5_share_posts_with_bilingual_base"] = {g: R(x_) for g, x_ in (d["n_langs_other"] == 2).groupby(d["grp"]).mean().items()}

    # ---------- A7: монотонна база порівняння (згладжування окремо за мовами)
    alt = per_lang_shrink(data[AUG])
    t_alt, _ = sqi.source_scores(alt, signal="x_adj", bootstrap=False)
    s_alt = t_alt.set_index("channel")["SQI"]
    e_alt = validate.group_effect_language_controlled(alt, y="x_adj", n_boot=1000)
    M["A7_monotone_base"] = {"auc": R(auc_pairs(s_alt[L.index].to_numpy(), low)), "kendall_vs_main": R(kendalltau(s_alt[T.index], T["4_both"]).statistic),
                             "max_abs_diff_SQI_E": R((s_alt[T.index] - T["4_both"]).abs().max(), 2),
                             "language_effect": {k_: R(x_) for k_, x_ in e_alt["ru"].items()},
                             "group_effect": {k_: R(x_) for k_, x_ in e_alt["official_list"].items()}}

    # ---------- A8: чутливість до способу зведення 10 ймовірностей в оцінку поста (детектор з корекцією мови, без поправки на подію)
    P = data[AUG][PCOLS].to_numpy(float)
    aggs = {"max": P.max(1), "noisy_or": 1 - np.prod(1 - P, axis=1), "mean": P.mean(1),
            "max_without_loaded_language": np.delete(P, PCOLS.index("p_loaded_language"), axis=1).max(1)}
    M["A8_share_posts_argmax_loaded_language"] = R((P.argmax(1) == PCOLS.index("p_loaded_language")).mean())
    M["A8_k1_equals_max_p"] = R(float(np.abs(data[AUG]["k1"].to_numpy() - P.max(1)).max()), 6)
    ref_rank, A8 = None, {}
    for name, x in aggs.items():
        t, _ = sqi.source_scores(data[AUG].assign(_x=x), signal="_x", bootstrap=False)
        s = t.set_index("channel")["SQI"]
        if ref_rank is None:
            ref_rank = s
        A8[name] = {"auc": R(auc_pairs(s[L.index].to_numpy(), low)), "kendall_vs_max": R(kendalltau(s[ref_rank.index], ref_rank).statistic),
                    "spearman_vs_max": R(spearmanr(s[ref_rank.index], ref_rank).statistic)}
    M["A8_aggregators"] = A8

    # ---------- A9: інтервал SQI-E — бета-інтервал проти блокового бутстрепу за днями
    pr = priors["4_both"]
    t_ref = d["date"].max()
    d["_w"] = sqi.post_weights(d["date"], t_ref, 30.0)
    d["_day"] = d["date"].dt.floor("D")
    rows = {}
    for c, g in d.groupby("channel"):
        day = g.groupby("_day").apply(lambda z: pd.Series({"S": (z._w * z.xadj_a).sum(), "W": z._w.sum()}))
        Sd, Wd = day.S.to_numpy(), day.W.to_numpy()
        i = rng.integers(0, len(day), (1000, len(day)))
        rb = (pr["alpha"] + Sd[i].sum(1)) / (pr["alpha"] + pr["beta"] + Wd[i].sum(1))
        lo, hi = 100 * (1 - np.quantile(rb, 0.95)), 100 * (1 - np.quantile(rb, 0.05))
        rows[c] = {"beta_width": T.loc[c, "ci_hi"] - T.loc[c, "ci_lo"], "block_width": hi - lo, "block_lo": lo, "block_hi": hi, "days": len(day)}
    BW = pd.DataFrame(rows).T
    T = T.join(BW)
    M["A9_interval"] = {"median_ratio_block_to_beta": R((BW.block_width / BW.beta_width).median(), 2),
                        "min_ratio": R((BW.block_width / BW.beta_width).min(), 2), "max_ratio": R((BW.block_width / BW.beta_width).max(), 2),
                        "zerada1": {"beta": [R(T.loc["zerada1", "ci_lo"], 1), R(T.loc["zerada1", "ci_hi"], 1)],
                                    "block": [R(BW.loc["zerada1", "block_lo"], 1), R(BW.loc["zerada1", "block_hi"], 1)]}}

    # ---------- A10: чутливість до періоду напіврозпаду ваги
    A10 = {}
    for tau in (15.0, 30.0, 60.0, 1e6):
        t, _ = sqi.source_scores(d, signal="xadj_a", params=sqi.SQIParams(tau_days=tau), bootstrap=False)
        t = t.set_index("channel")
        A10[str(int(tau)) if tau < 1e5 else "no_decay"] = {
            "auc": R(auc_pairs(t.loc[L.index, "SQI"].to_numpy(), low)), "kendall_vs_30": R(kendalltau(t.loc[T.index, "SQI"], T["4_both"]).statistic),
            "channels_W_below_20": t.index[t.W < 20].tolist()}
    M["A10_tau"] = A10
    Lw = L[L.W >= 20]
    M["A10_auc_only_W_ge_20"] = {"channels": int(len(Lw)), "auc_4_both": R(auc_pairs(Lw["4_both"].to_numpy(), (Lw.ref_label == "low").to_numpy()))}

    # ---------- A12: що змінила корекція мови для кожного еталонного каналу (чому AUC зріс)
    flips = []
    for x, y in combinations(L.index, 2):
        if L.loc[x, "ref_label"] == L.loc[y, "ref_label"]:
            continue
        hi_c, lo_c = (x, y) if L.loc[x, "ref_label"] == "high" else (y, x)
        before, after = L.loc[hi_c, "1_raw"] > L.loc[lo_c, "1_raw"], L.loc[hi_c, "3_lang"] > L.loc[lo_c, "3_lang"]
        if before != after:
            flips.append({"high": hi_c, "low": lo_c, "before_ok": bool(before), "after_ok": bool(after),
                          "high_SQI": [R(L.loc[hi_c, "1_raw"], 1), R(L.loc[hi_c, "3_lang"], 1)],
                          "low_SQI": [R(L.loc[lo_c, "1_raw"], 1), R(L.loc[lo_c, "3_lang"], 1)]})
    M["A12_pairs_flipped_by_language_correction"] = flips
    M["A12_mean_SQI_change_3_minus_1"] = {g: R(x_, 2) for g, x_ in (T["3_lang"] - T["1_raw"]).groupby(T.grp).mean().items()}
    wrong = [(x, y) for x in L.index[~low] for y in L.index[low] if L.loc[x, "4_both"] <= L.loc[y, "4_both"]]
    M["A12_wrong_pairs_sqi_e"] = [f"{x} < {y}" for x, y in wrong]

    # ---------- A13: яка частка розкиду оцінки припадає на канал і на подію (пости багатоджерельних подій)
    multi = d[d["n_other"] > 0].copy()
    tot = multi.k1_a.var()
    r_ch = multi.k1_a - multi.groupby("channel").k1_a.transform("mean")
    r_ev = r_ch - r_ch.groupby(multi["event"]).transform("mean")
    ev_only = multi.k1_a - multi.groupby("event").k1_a.transform("mean")
    M["A13_variance_share"] = {"posts": int(len(multi)), "events": int(multi.event.nunique()),
                               "channel": R(1 - r_ch.var() / tot), "event_after_channel": R((r_ch.var() - r_ev.var()) / tot),
                               "event_alone": R(1 - ev_only.var() / tot),
                               "note": "частки дисперсії оцінки поста (детектор з корекцією мови); подія після каналу — приріст поясненої "
                                       "дисперсії від середніх подій на залишках після середніх каналів (без поправки на число параметрів)"}
    k_ev = multi.groupby("event").size()
    nbar = (len(multi) - (k_ev ** 2).sum() / len(multi)) / (len(k_ev) - 1)
    msb = (k_ev * r_ch.groupby(multi["event"]).mean() ** 2).sum() / (len(k_ev) - 1)
    msw = (r_ev ** 2).sum() / (len(multi) - len(k_ev))
    M["A13_icc_event_on_channel_residuals"] = R((msb - msw) / (msb + (nbar - 1) * msw))

    rep = REPORTS_DIR / "m3_sqi_e" / a.run
    rep.mkdir(parents=True, exist_ok=False)
    (rep / "metrics.json").write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8")
    T.sort_values("4_both").round(3).to_csv(rep / "channels.csv", encoding="utf-8-sig")
    print(json.dumps({k_: v for k_, v in M.items() if k_ not in ("A3_leave_one_out",)}, ensure_ascii=False, indent=1))
    print("Звіт:", rep)


if __name__ == "__main__":
    main()

"""Крок 10, етап 8: індекс надійності SQI і SQI-E для онлайн-видань (22 сайти) на рівні абзаців статей.

Модель агрегації — та сама, що для каналів Telegram (src/prizma/index/sqi.py, sqi_e.py; розділ 2, повна модель —
стара мат. модель SQI-E, git 60e9723: _до_видалення/2026-10-28/thesis_chapters/2_design/2_math_model_sqi_e_full.md): вага давності (τ = 30 діб), оцінка довіри r̂ = (α + S)/(α + β + W),
n0 = σ²_w / τ² методом моментів, узгоджений бета-інтервал, поправка на подію «без себе» з мовним балансуванням (k0 = 3).

Сигнал x — k1 абзацу (відкалібрована найбільша ймовірність техніки, модель для статей gemma2_2b_lora_art_v1,
запуск оцінок articles_scores_art_v1). Заголовки (idx = −1) не враховуються. Іншомовні версії статей (source = 'alt')
до індексу не входять — інакше стаття сайту з двома мовними версіями рахувалася б двічі; вони потрібні лише для
мовних пар uk/ru.

Одиниця агрегації (питання припущення А6 «умовна незалежність публікацій»): абзаци однієї статті написано тим самим
автором про ту саму подію, тож вони залежні (внутрішньокласова кореляція ICC рахується й пишеться у звіт). Порівнюємо:
  (а) paragraph_w  — абзаци як публікації з вагою 1/n_par (стаття сумарно важить 1);
  (б) article      — стаття = середнє її абзаців (одна публікація = одна стаття, як пост у Telegram);
  (в) paragraph_naive — абзаци як незалежні публікації без ваги (лише для контрасту: порушує А6).
Для (а) і (б) суми S і W збігаються тотожно (Σ_a ω_a Σ_p x_p / n_a = Σ_a ω_a x̄_a), тож різняться лише апріорі (n0)
та ширина інтервалу. Поправка на подію в усіх варіантах — на рівні статті (μ* статті переноситься на її абзаци).

Події: article_events (крок 09) — стаття належить події Telegram events_v2, якщо схожість e5 з центроїдом ≥ 0,92.
Група порівняння — лише ІНШІ САЙТИ на тій самій події (та сама модель і та сама одиниця; пости Telegram оцінено
іншою моделлю — шкали несумісні). Стаття без події — окрема «подія» (μ* = m, без поправки).

    python research/10_online_media/site_sqi.py --run sqi_sites_v1

Результат: reports/m10_online_media/<run>/ — sources.csv (основний варіант), sources_<variant>.csv, lang_pairs_by_site.csv,
metrics.json (AUC санкційні vs ІМІ, ефект групи й мови, ефект мови за парами uk/ru, ICC, порівняння варіантів).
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

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.index import sqi, validate  # noqa: E402
from prizma.index.sqi_e import event_exposure, excess_signal, excess_signal_lang_balanced  # noqa: E402

WEB_DB = DATA_DIR / "web" / "articles.sqlite"
ANALYSIS_DB = DATA_DIR / "analysis.sqlite"
TG_SQI = REPORTS_DIR / "m3_sqi_e" / "sqi_e_v3_aug" / "sources.csv"   # SQI-E каналів у застосунку — для порівняння «канал ↔ сайт»
GRP = {"imi_white": "imi_white", "sanctioned": "official_list", "unlabeled": "unlabeled"}  # назви груп, як у validate.py


def icc1(x: np.ndarray, g: np.ndarray) -> float:
    """ICC(1) однофакторного дисперсійного аналізу з нерівними групами: частка дисперсії k1 абзаців між статтями."""
    df = pd.DataFrame({"x": x, "g": g})
    s = df.groupby("g").x.agg(["mean", "size"])
    s = s[s["size"] >= 2]
    df = df[df.g.isin(s.index)]
    N, k, gm = len(df), len(s), df.x.mean()
    msb = float((s["size"] * (s["mean"] - gm) ** 2).sum() / (k - 1))
    msw = float(((df.x - df.g.map(s["mean"])) ** 2).sum() / (N - k))
    n0 = (N - float((s["size"] ** 2).sum()) / N) / (k - 1)
    return (msb - msw) / (msb + (n0 - 1) * msw)


def auc_exact_p(tab: pd.DataFrame, col: str) -> float:
    """Точне p-значення AUC за перестановками міток: частка розбиттів, у яких AUC ≥ спостереженого (2 санкційні сайти)."""
    d = tab[tab.ref_label.isin(["high", "low"])].reset_index(drop=True)
    obs = validate.auc_reference(d, col)
    n_low = int((d.ref_label == "low").sum())
    cnt = tot = 0
    for idx in combinations(range(len(d)), n_low):
        lab = np.array(["high"] * len(d), dtype=object)
        lab[list(idx)] = "low"
        cnt += validate.auc_reference(d.assign(ref_label=lab), col) >= obs - 1e-12
        tot += 1
    return cnt / tot


def scores(df: pd.DataFrame, relevance: str | None, bootstrap: bool) -> tuple[pd.DataFrame, dict]:
    """Сирий SQI і SQI-E однією моделлю агрегації; повертає таблицю сайтів і параметри апріорі обох."""
    raw, pr = sqi.source_scores(df, signal="k1", relevance=relevance, bootstrap=bootstrap)
    adj, pa = sqi.source_scores(df, signal="x_adj", relevance=relevance, bootstrap=bootstrap)
    keep = ["channel", "W", "n_eff", "naive_r", "SQI", "SQI_ci_lo", "SQI_ci_hi", "enough_data"] + (["SQI_lo", "SQI_hi"] if bootstrap else [])
    tab = raw[keep].merge(adj[["channel", "SQI", "SQI_ci_lo", "SQI_ci_hi"] + (["SQI_lo", "SQI_hi"] if bootstrap else [])]
                          .rename(columns=lambda c: c if c == "channel" else c + "_E"), on="channel")
    return tab, {"raw": pr, "adjusted": pa}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="SQI / SQI-E онлайн-видань на рівні абзаців статей")
    ap.add_argument("--run", required=True, help="назва запуску (sqi_sites_v1 …) — старі звіти не перезаписуються")
    ap.add_argument("--scores", default="articles_scores_art_v1", help="запуск оцінок абзаців (paragraph_scores.run)")
    ap.add_argument("--events", default="article_events_v1", help="запуск прив'язки статей до подій (article_events.run)")
    ap.add_argument("--events-run", default="events_v2", help="події Telegram, до яких прив'язано статті")
    ap.add_argument("--sim", type=float, default=0.92, help="поріг схожості статті з центроїдом події")
    ap.add_argument("--k", type=float, default=3.0, help="сила згладжування очікуваного рівня події (k0)")
    ap.add_argument("--main", default="article", choices=["article", "paragraph_w"], help="основний варіант для sources.csv")
    ap.add_argument("--min-pairs", type=int, default=50, help="мінімум пар uk/ru сайту для SQI за мовами")
    a = ap.parse_args()
    out = REPORTS_DIR / "m10_online_media" / a.run
    if out.exists():
        sys.exit(f"{out} уже існує — нова назва запуску (--run)")

    # ---------- дані: абзаци, статті, події ----------
    w = sqlite3.connect(f"file:{WEB_DB.as_posix()}?mode=ro", uri=True)
    par = pd.read_sql("SELECT channel, msg_id, idx, k1 FROM paragraph_scores WHERE run = ? AND idx >= 0", w, params=(a.scores,))
    arts = pd.read_sql("SELECT channel, msg_id, date, lang, url, alt_url, source FROM posts", w)
    ch = pd.read_sql("SELECT handle AS channel, title, grp AS grp0, ref_label, paired_channel FROM channels", w)
    w.close()
    ch["grp"] = ch.grp0.map(GRP)
    agg = par.groupby(["channel", "msg_id"]).k1.agg(k1="mean", n_par="size").reset_index()
    arts = arts.merge(agg, on=["channel", "msg_id"])
    arts["date"] = pd.to_datetime(arts.date, utc=True, format="ISO8601")
    alt = arts[arts.source == "alt"].copy()
    A = arts[arts.source != "alt"].merge(ch[["channel", "grp", "ref_label"]], on="channel", how="left").reset_index(drop=True)

    an = sqlite3.connect(f"file:{ANALYSIS_DB.as_posix()}?mode=ro", uri=True)
    ae = pd.read_sql("SELECT channel, msg_id, event, sim FROM article_events WHERE run = ? AND events_run = ?", an,
                     params=(a.events, a.events_run))
    an.close()
    ae = ae[(ae.sim >= a.sim) & (ae.event >= 0)]
    A = A.merge(ae[["channel", "msg_id", "event"]], on=["channel", "msg_id"], how="left")
    in_event = A.event.notna()
    A["event"] = np.where(in_event, "e" + A.event.fillna(-1).astype(int).astype(str), "a" + A.channel + ":" + A.msg_id.astype(str))
    multi = A[in_event].groupby("event").channel.nunique()
    print(f"Статей: {len(A)} (сайтів {A.channel.nunique()}), абзаців: {int(A.n_par.sum())}; у подіях {in_event.sum()} "
          f"({in_event.mean():.1%}), з них у подіях з ≥ 2 сайтами {A.event.isin(multi[multi >= 2].index).sum()}", flush=True)

    # ---------- поправка на подію (на рівні статті) ----------
    A = excess_signal_lang_balanced(A, x="k1", k=a.k)
    naive = excess_signal(A[["channel", "msg_id", "event", "k1"]], x="k1", k=a.k)
    m_art = float(A.k1.mean())
    print(f"Статей з поправкою (n_other > 0): {(A.n_other > 0).mean():.1%}; m = {m_art:.4f}")

    # абзаци з μ* статті: x_adj абзацу = clip(m + x_p − μ*_статті)
    P = par.merge(A[["channel", "msg_id", "date", "lang", "grp", "ref_label", "event", "mu_other", "n_par"]], on=["channel", "msg_id"])
    P["x_adj"] = np.clip(m_art + P.k1 - P.mu_other, 0.0, 1.0)
    P["w_par"] = 1.0 / P.n_par

    icc = icc1(P.k1.to_numpy(), (P.channel + ":" + P.msg_id.astype(str)).to_numpy())
    print(f"ICC(1) k1 абзаців у межах статті: {icc:.3f}")

    # ---------- три варіанти одиниці агрегації ----------
    variants = {
        "article": scores(A, None, bootstrap=True),           # (б) стаття = середнє абзаців; бутстреп за статтями = кластерний
        "paragraph_w": scores(P, "w_par", bootstrap=False),   # (а) абзаци з вагою 1/n_par
        "paragraph_naive": scores(P, None, bootstrap=False),  # (в) абзаци як незалежні публікації (порушує А6)
    }
    info = ch.set_index("channel")
    expo = event_exposure(A)
    share_ru = A.groupby("channel").lang.apply(lambda s: float((s == "ru").mean()))
    n_art, n_parag = A.groupby("channel").size(), A.groupby("channel").n_par.sum()
    tg = pd.read_csv(TG_SQI, encoding="utf-8-sig") if TG_SQI.exists() else None
    tabs, var_metrics = {}, {}
    for name, (tab, prior) in variants.items():
        tab = tab.copy()
        tab["title"] = tab.channel.map(info.title)
        tab["grp"] = tab.channel.map(info.grp0)
        tab["ref_label"] = tab.channel.map(info.ref_label)
        tab["articles"] = tab.channel.map(n_art)
        tab["paragraphs"] = tab.channel.map(n_parag)
        tab["exposure"] = tab.channel.map(expo)
        tab["share_ru"] = tab.channel.map(share_ru)
        tab["ci_width"] = tab.SQI_ci_hi - tab.SQI_ci_lo
        tab["ci_width_E"] = tab.SQI_ci_hi_E - tab.SQI_ci_lo_E
        tab["paired_channel"] = tab.channel.map(info.paired_channel)
        if tg is not None:
            tgm = tg.set_index("channel")
            tab["tg_SQI_E"] = tab.paired_channel.map(tgm.SQI_E)
        tabs[name] = tab
        auc_r, auc_e = validate.auc_reference(tab, "SQI"), validate.auc_reference(tab, "SQI_E")
        var_metrics[name] = {
            "n0_raw": round(prior["raw"]["n0"], 3), "n0_adjusted": round(prior["adjusted"]["n0"], 3),
            "m_raw": round(prior["raw"]["m"], 4), "within_var_raw": round(prior["raw"]["within_var"], 5),
            "auc_raw": round(auc_r, 3), "auc_event_adjusted": round(auc_e, 3),
            "auc_raw_exact_p": round(auc_exact_p(tab, "SQI"), 4), "auc_adjusted_exact_p": round(auc_exact_p(tab, "SQI_E"), 4),
            "median_ci_width": round(float(tab.ci_width.median()), 3), "median_ci_width_E": round(float(tab.ci_width_E.median()), 3),
            "sites_enough_data": int(tab.enough_data.sum()),
            "kendall_raw_vs_adjusted": round(validate.ranking_stability(tab.set_index("channel").SQI, tab.set_index("channel").SQI_E), 3),
            "spearman_SQI_vs_exposure_raw": round(float(tab[["SQI", "exposure"]].corr("spearman").iloc[0, 1]), 3),
            "spearman_SQI_vs_exposure_adjusted": round(float(tab[["SQI_E", "exposure"]].corr("spearman").iloc[0, 1]), 3),
            "mean_SQI_E_by_group": {g: round(float(v), 2) for g, v in tab.groupby("grp").SQI_E.mean().items()},
        }
        if "SQI_lo" in tab:
            var_metrics[name]["median_boot_ci_width"] = round(float((tab.SQI_hi - tab.SQI_lo).median()), 3)
    S = {n: t.set_index("channel") for n, t in tabs.items()}
    cmp = {f"kendall_SQI_E_{x}_vs_{y}": round(validate.ranking_stability(S[x].SQI_E, S[y].SQI_E), 3)
           for x, y in (("article", "paragraph_w"), ("article", "paragraph_naive"), ("paragraph_w", "paragraph_naive"))}
    cmp["max_abs_diff_SQI_E_article_vs_paragraph_w"] = round(float((S["article"].SQI_E - S["paragraph_w"].SQI_E).abs().max()), 3)

    # ---------- ефекти групи й мови (рівень статей, кластерний бутстреп за сайтами) ----------
    eff_raw = validate.group_effect_language_controlled(A, y="k1", n_boot=1000)
    eff_adj = validate.group_effect_language_controlled(A, y="x_adj", n_boot=1000)
    rnd = lambda e: {k_: round(v, 4) for k_, v in e.items()}

    # ---------- мовні пари uk/ru тієї самої статті ----------
    allv = pd.concat([A[["channel", "msg_id", "date", "lang", "url", "alt_url", "k1", "n_par"]], alt[["channel", "msg_id", "date", "lang", "url", "alt_url", "k1", "n_par"]]])
    uk = allv[allv.lang == "uk"].drop_duplicates("url")
    ru = allv[allv.lang == "ru"].drop_duplicates("url").set_index("url")
    pr = uk[uk.alt_url.isin(ru.index)].copy()
    pr = pr.join(ru[["k1", "date", "n_par"]].rename(columns=lambda c: "ru_" + c), on="alt_url")
    pr["d"] = pr.ru_k1 - pr.k1
    rng = np.random.default_rng(2026)
    bs = [rng.choice(pr.d.to_numpy(), len(pr)).mean() for _ in range(2000)]
    # SQI за мовами: ті самі статті сайту, uk-версії vs ru-версії; апріорі — з основного варіанту (сирий SQI)
    prior_main = variants["article"][1]["raw"]
    a0, b0 = prior_main["alpha"], prior_main["beta"]
    t_ref = A.date.max()
    rows = []
    for c, g in pr.groupby("channel"):
        if len(g) < a.min_pairs:
            continue
        wgt = sqi.post_weights(g.date, t_ref, 30.0)
        xu, xr = g.k1.to_numpy(), g.ru_k1.to_numpy()
        sq = lambda x, ww: 100 * (1 - (a0 + (ww * x).sum()) / (a0 + b0 + ww.sum()))
        idx = rng.integers(0, len(g), (1000, len(g)))
        dsq = np.array([sq(xr[i], wgt[i]) - sq(xu[i], wgt[i]) for i in idx])
        rows.append({"channel": c, "pairs": len(g), "delta_k1_ru_minus_uk": round(float(g.d.mean()), 4),
                     "SQI_uk": round(sq(xu, wgt), 2), "SQI_ru": round(sq(xr, wgt), 2),
                     "delta_SQI_ru_minus_uk": round(sq(xr, wgt) - sq(xu, wgt), 2),
                     "delta_SQI_ci90": [round(float(np.quantile(dsq, .05)), 2), round(float(np.quantile(dsq, .95)), 2)]})
    lp = pd.DataFrame(rows)

    # ---------- звіт ----------
    main = tabs[a.main]
    metrics = {
        "run": a.run, "scores": a.scores, "events": f"{a.events}/{a.events_run} (sim ≥ {a.sim})", "k0": a.k, "tau_days": 30.0,
        "main_variant": a.main, "articles": int(len(A)), "paragraphs": int(A.n_par.sum()), "sites": int(A.channel.nunique()),
        "t_ref": str(t_ref), "share_articles_in_event": round(float(in_event.mean()), 4),
        "share_articles_adjusted": round(float((A.n_other > 0).mean()), 4),
        "share_articles_adjusted_naive_mode": round(float((naive.n_other > 0).mean()), 4),
        # частка ваги давності (W) у статтях з поправкою — саме вона визначає, наскільки SQI-E відрізняється від SQI
        "share_W_adjusted": round(float(np.average(A.n_other > 0, weights=sqi.post_weights(A.date, A.date.max(), 30.0))), 4),
        "icc1_k1_paragraphs_within_article": round(icc, 4),
        "design_effect_mean_npar": round(float(1 + (A.n_par.mean() - 1) * icc), 2),
        "AUC_sanctioned_vs_imi": {"raw": var_metrics[a.main]["auc_raw"], "event_adjusted": var_metrics[a.main]["auc_event_adjusted"],
                                  "exact_p_raw": var_metrics[a.main]["auc_raw_exact_p"],
                                  "exact_p_adjusted": var_metrics[a.main]["auc_adjusted_exact_p"],
                                  "n_low": int((main.ref_label == "low").sum()), "n_high": int((main.ref_label == "high").sum())},
        "variants": var_metrics, "variant_comparison": cmp,
        "group_effect_raw": rnd(eff_raw["official_list"]), "group_effect_adjusted": rnd(eff_adj["official_list"]),
        "language_effect_raw": rnd(eff_raw["ru"]), "language_effect_adjusted": rnd(eff_adj["ru"]),
        "unlabeled_effect_raw": rnd(eff_raw["unlabeled"]), "group_effect_n_boot_ok": eff_raw["n_boot_ok"],
        "lang_pairs": {"pairs": int(len(pr)), "sites": int(pr.channel.nunique()),
                       "delta_k1_ru_minus_uk": round(float(pr.d.mean()), 4),
                       "ci95": [round(float(np.quantile(bs, .025)), 4), round(float(np.quantile(bs, .975)), 4)],
                       "mean_abs_delta_SQI_sites": round(float(lp.delta_SQI_ru_minus_uk.abs().mean()), 2) if len(lp) else None,
                       "mean_delta_SQI_sites": round(float(lp.delta_SQI_ru_minus_uk.mean()), 2) if len(lp) else None},
    }
    if tg is not None:
        both = main.dropna(subset=["tg_SQI_E"])
        metrics["site_vs_channel"] = {"pairs": int(len(both)),
                                      "spearman_SQI_E": round(float(both[["SQI_E", "tg_SQI_E"]].corr("spearman").iloc[0, 1]), 3) if len(both) > 2 else None,
                                      "note": "SQI-E каналу — інша модель (aug_v1) і інша одиниця (пост); порівнюємо ранги, не рівні"}
    out.mkdir(parents=True)
    cols = ["channel", "title", "grp", "ref_label", "articles", "paragraphs", "W", "n_eff", "enough_data", "naive_r",
            "SQI", "SQI_ci_lo", "SQI_ci_hi", "SQI_E", "SQI_ci_lo_E", "SQI_ci_hi_E", "ci_width", "ci_width_E",
            "exposure", "share_ru", "paired_channel", "tg_SQI_E", "SQI_lo", "SQI_hi", "SQI_lo_E", "SQI_hi_E"]
    for name, tab in tabs.items():
        t = tab[[c for c in cols if c in tab]].sort_values("SQI_E").round(4)
        t.to_csv(out / f"sources_{name}.csv", index=False, encoding="utf-8-sig")
        if name == a.main:
            t.to_csv(out / "sources.csv", index=False, encoding="utf-8-sig")
    lp.to_csv(out / "lang_pairs_by_site.csv", index=False, encoding="utf-8-sig")
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=1))
    print(main.sort_values("SQI_E")[["channel", "grp", "articles", "W", "SQI", "SQI_E", "SQI_ci_lo_E", "SQI_ci_hi_E", "share_ru"]]
          .round(2).to_string(index=False))
    print(lp.to_string(index=False))
    print(f"Звіт: {out}")


if __name__ == "__main__":
    main()

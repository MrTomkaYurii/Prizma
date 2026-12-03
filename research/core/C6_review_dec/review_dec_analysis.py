"""C6: аналіз детектора за PREREG.md — R3–R6, R10–R13 і додаткові перевірки H4, вибору моделі (OOF / Public). Без GPU.

    python research/core/C6_review_dec/review_dec_analysis.py --run review_dec_analysis_v1 [--gpu-run review_dec_gpu_v1]

Тест UNLP: логіти reports/m1_text/<run>/logits.npz (тест — середнє 5 моделей фолдів; Платт і пороги з OOF).
Нові оцінки (переклади, природні пари, вибірка корпусу) — сирі логіти моделі фолду 0 з review_dec_gpu.py; Платт і
пороги для них — з повних OOF тієї самої моделі. Базові лінії без донавчання (R5) застосовуються до базового детектора:
  A — логіт техніки мінус δ(t, мова) = logit(частка техніки серед постів цієї мови) − logit(частка техніки), навчальна частина;
  B — Платт і пороги окремо для кожної мови (з OOF цієї мови).
Звіт: reports/m1_translation/<run>/metrics.json (+ reliability.csv).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT / "src"))

from prizma.config import REPORTS_DIR  # noqa: E402
from prizma.data import unlp  # noqa: E402
from prizma.text import evaluate as ev  # noqa: E402
from prizma.text import metrics as MT  # noqa: E402
from prizma.text import postprocess as pp  # noqa: E402

RUNS = {"base": "gemma2_2b_lora_v1", "aug": "gemma2_2b_lora_aug_v1", "art": "gemma2_2b_lora_art_v1"}
NB = 2000
rng = np.random.default_rng(2026)


def R(v, n=4):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), n)


def q90(a):
    a = np.asarray(a, float)
    a = a[~np.isnan(a)]
    return [R(np.quantile(a, 0.05)), R(np.quantile(a, 0.95))]


def L_(p):
    return logit(np.clip(p, 1e-4, 1 - 1e-4))


class Cal:
    """Спосіб перетворення сирих логітів на ймовірності й рішення: global / A / B."""

    def __init__(self, oof, y, lang_tr, mode="global", delta=None):
        self.mode, self.delta = mode, delta
        ok = ~np.isnan(oof).any(1)
        oof, y, lang_tr = oof[ok], y[ok], np.asarray(lang_tr)[ok]
        if mode == "A":
            oof = oof - delta.loc[lang_tr].to_numpy()
        if mode == "B":
            self.c, self.t = {}, {}
            for l in ("uk", "ru"):
                m = lang_tr == l
                self.c[l] = pp.fit_platt(oof[m], y[m])
                self.t[l] = pp.tune_thresholds(y[m], pp.apply_platt(oof[m], self.c[l]))
        else:
            self.c = pp.fit_platt(oof, y)
            self.t = pp.tune_thresholds(y, pp.apply_platt(oof, self.c))

    def prob(self, z, lang):
        lang = np.asarray(lang)
        if self.mode == "A":
            z = z - self.delta.loc[lang].to_numpy()
        if self.mode == "B":
            p = np.zeros_like(z)
            for l in ("uk", "ru"):
                m = lang == l
                if m.any():
                    p[m] = pp.apply_platt(z[m], self.c[l])
            return p
        return pp.apply_platt(z, self.c)

    def pred(self, z, lang):
        p, lang = self.prob(z, lang), np.asarray(lang)
        if self.mode == "B":
            out = np.zeros(p.shape, np.int8)
            for l in ("uk", "ru"):
                m = lang == l
                out[m] = pp.predict(p[m], self.t[l])
            return out
        return pp.predict(p, self.t)


def boot_mean_diff(a, b=None, n=NB):
    a = np.asarray(a, float)
    if b is None:
        return [a[rng.integers(0, len(a), len(a))].mean() for _ in range(n)]
    b = np.asarray(b, float)
    return [a[rng.integers(0, len(a), len(a))].mean() - b[rng.integers(0, len(b), len(b))].mean() for _ in range(n)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--gpu-run", default=None)
    a = ap.parse_args()
    d = unlp.load()
    ytr, yte = d.y_train, d.y_test
    ltr, lte = d.train["lang"].to_numpy(), d.test["lang"].to_numpy()
    usage = d.test["usage"].to_numpy()
    priv, pub = usage == "Private", usage == "Public"
    neutral = yte.sum(1) == 0
    Z = {k: np.load(REPORTS_DIR / "m1_text" / r / "logits.npz") for k, r in RUNS.items()}
    M = {"run": a.run, "gpu_run": a.gpu_run}

    # частки технік за мовами (навчальна частина) → δ для базової лінії A і прогноз для R4
    pi = pd.DataFrame({l: ytr[ltr == l].mean(0) for l in ("uk", "ru")}, index=unlp.TECHNIQUES)
    pi["all"] = ytr.mean(0)
    delta = pd.DataFrame({l: L_(pi[l].to_numpy()) - L_(pi["all"].to_numpy()) for l in ("uk", "ru")}, index=unlp.TECHNIQUES).T
    M["class_prevalence_train"] = {t: {l: R(pi.loc[t, l]) for l in ("uk", "ru", "all")} for t in unlp.TECHNIQUES}
    M["share_manipulative_train"] = {l: R((ytr[ltr == l].sum(1) > 0).mean()) for l in ("uk", "ru")}

    cals = {"base": Cal(Z["base"]["oof"], ytr, ltr), "aug": Cal(Z["aug"]["oof"], ytr, ltr), "art": Cal(Z["art"]["oof"], ytr, ltr),
            "A": Cal(Z["base"]["oof"], ytr, ltr, "A", delta), "B": Cal(Z["base"]["oof"], ytr, ltr, "B")}
    zt = {"base": Z["base"]["test"], "aug": Z["aug"]["test"], "art": Z["art"]["test"], "A": Z["base"]["test"], "B": Z["base"]["test"]}

    # ---------- R5 (частина тесту UNLP) і порівняльна таблиця
    def fpr_block(pred):
        flag = pred.any(1)
        f = {l: flag[neutral & (lte == l)] for l in ("uk", "ru")}
        gap = boot_mean_diff(f["ru"], f["uk"])
        return {"fpr_uk": R(f["uk"].mean()), "fpr_ru": R(f["ru"].mean()), "gap": R(f["ru"].mean() - f["uk"].mean()), "gap_ci90": q90(gap)}
    T5 = {}
    preds = {}
    for k in ("base", "aug", "A", "B"):
        p = cals[k].pred(zt[k], lte)
        preds[k] = p
        T5[k] = {"private_macro_f1": R(MT.macro_f1(yte[priv], p[priv])), **fpr_block(p),
                 "uk_macro_f1": R(MT.macro_f1(yte[lte == "uk"], p[lte == "uk"])), "ru_macro_f1": R(MT.macro_f1(yte[lte == "ru"], p[lte == "ru"]))}
    M["R5_unlp_table"] = T5

    # ---------- R6: калібрування за мовами
    R6, rel = {}, []
    for k in ("base", "aug"):
        raw = pp.sigmoid(zt[k])
        cal = cals[k].prob(zt[k], lte)
        calB = Cal(Z[k]["oof"], ytr, ltr, "B").prob(zt[k], lte)
        R6[k] = {}
        for name, P in (("raw", raw), ("platt", cal), ("platt_per_lang", calB)):
            R6[k][name] = {l: R(MT.ece(P[lte == l], yte[lte == l])) for l in ("uk", "ru")}
            R6[k][name]["abs_diff"] = R(abs(R6[k][name]["ru"] - R6[k][name]["uk"]))
            for l in ("uk", "ru"):
                c = MT.reliability_curve(P[lte == l], yte[lte == l])
                rel.append(c.assign(model=k, calib=name, lang=l, level="technique"))
        k1 = cal.max(1)
        anyl = (yte.sum(1) > 0).astype(float)
        R6[k]["k1_vs_any_technique"] = {l: R(MT.ece(k1[lte == l], anyl[lte == l])) for l in ("uk", "ru")}
        for l in ("uk", "ru"):
            rel.append(MT.reliability_curve(k1[lte == l], anyl[lte == l]).assign(model=k, calib="platt", lang=l, level="k1"))
        R6[k]["diverge_after_platt"] = bool(R6[k]["platt"]["abs_diff"] > 0.02)
        R6[k]["diverge_raw"] = bool(R6[k]["raw"]["abs_diff"] > 0.02)
    M["R6_calibration_by_language"] = R6

    # ---------- H4: OOF, Public, Private, Private + Public; середній AUC; розкид між моделями фолдів
    ok = ~np.isnan(Z["base"]["oof"]).any(1) & ~np.isnan(Z["aug"]["oof"]).any(1)
    po_b = cals["base"].pred(Z["base"]["oof"][ok], ltr[ok])
    po_a = cals["aug"].pred(Z["aug"]["oof"][ok], ltr[ok])

    def paired(y, pa, pb, metric=MT.macro_f1):
        n = len(y)
        bs = []
        for _ in range(NB):
            i = rng.integers(0, n, n)
            bs.append(metric(y[i], pa[i]) - metric(y[i], pb[i]))
        return {"diff": R(metric(y, pa) - metric(y, pb)), "ci90": q90(bs), "half_width90": R((np.quantile(bs, .95) - np.quantile(bs, .05)) / 2)}
    H4 = {"oof_aug_minus_base": paired(ytr[ok], po_a, po_b), "public": paired(yte[pub], preds["aug"][pub], preds["base"][pub]),
          "private": paired(yte[priv], preds["aug"][priv], preds["base"][priv]),
          "private_plus_public": paired(yte, preds["aug"], preds["base"])}
    yo = np.concatenate([ytr[ok], yte[pub]])
    H4["oof_plus_public"] = paired(yo, np.concatenate([po_a, preds["aug"][pub]]), np.concatenate([po_b, preds["base"][pub]]))

    def mean_auc(y, p):
        return float(np.mean([roc_auc_score(y[:, j], p[:, j]) for j in range(y.shape[1]) if 0 < y[:, j].sum() < len(y)]))
    H4["mean_auc_private"] = {"base": R(mean_auc(yte[priv], zt["base"][priv])), "aug": R(mean_auc(yte[priv], zt["aug"][priv]))}
    H4["mean_auc_private_diff"] = paired(yte[priv], zt["aug"][priv], zt["base"][priv], metric=mean_auc)
    folds = {}
    for k in ("base", "aug"):
        tb = Z[k]["test_by_fold"]
        folds[k] = [MT.macro_f1(yte[priv], cals[k].pred(tb[f], lte)[priv]) for f in range(tb.shape[0])]
    H4["private_by_fold_model"] = {k: [R(v) for v in folds[k]] for k in folds}
    H4["fold_model_sd"] = {k: R(np.std(folds[k], ddof=1)) for k in folds}
    H4["fold_model_diff_aug_minus_base"] = [R(x - y) for x, y in zip(folds["aug"], folds["base"])]
    H4["fold_model_diff_sd"] = R(np.std(np.subtract(folds["aug"], folds["base"]), ddof=1))
    H4["note"] = "розкид між 5 моделями фолдів (різні 80 % навчальних даних і зерно), не між зернами за тих самих даних"
    M["H4_extra"] = H4

    # ---------- вибір рішень на OOF і Public: ансамбль проти однієї Gemma; M1′ (art) проти aug
    ZT = {"tfidf": np.load(REPORTS_DIR / "m1_text/baseline_tfidf/logits.npz"), "xlmr": np.load(REPORTS_DIR / "m1_text/xlmr_large_v1/logits.npz")}
    okb = ok & ~np.isnan(ZT["tfidf"]["oof"]).any(1) & ~np.isnan(ZT["xlmr"]["oof"]).any(1)
    parts = [(ZT["tfidf"]["oof"][okb], ZT["tfidf"]["test"]), (ZT["xlmr"]["oof"][okb], ZT["xlmr"]["test"]), (Z["base"]["oof"][okb], Z["base"]["test"])]
    eo, et, w, _ = ev.blend(parts, ytr[okb])
    ce = Cal(eo, ytr[okb], ltr[okb])
    pe_o, pe_t = ce.pred(eo, ltr[okb]), ce.pred(et, lte)
    pg_o = cals["base"].pred(Z["base"]["oof"][okb], ltr[okb])
    M["decision_ensemble_vs_gemma"] = {"weights_tfidf_xlmr_gemma": list(w), "oof": paired(ytr[okb], pe_o, pg_o),
                                       "public": paired(yte[pub], pe_t[pub], preds["base"][pub]), "private": paired(yte[priv], pe_t[priv], preds["base"][priv]),
                                       "note": "OOF: пороги й ваги підібрано на тих самих OOF — оцінка оптимістична для обох"}
    pa_t = cals["art"].pred(zt["art"], lte)
    oka = ok & ~np.isnan(Z["art"]["oof"]).any(1)
    M["decision_art_vs_aug"] = {"oof": paired(ytr[oka], cals["art"].pred(Z["art"]["oof"][oka], ltr[oka]), cals["aug"].pred(Z["aug"]["oof"][oka], ltr[oka])),
                                "public": paired(yte[pub], pa_t[pub], preds["aug"][pub]), "private": paired(yte[priv], pa_t[priv], preds["aug"][priv]),
                                "note": "art донавчено на розмітці абзаців статей; OOF порівнюється на постах UNLP"}

    # ================================================================ частина з новими оцінками (GPU)
    if a.gpu_run:
        G = REPORTS_DIR / "m1_translation" / a.gpu_run
        LG = {k: np.load(G / f"logits_{k}.npz") for k in ("base", "aug")}
        meta = {n: pd.read_csv(G / f"{n}_meta.csv", encoding="utf-8-sig") for n in ("tv1", "m2m", "nat", "neutral", "sample", "h5")}
        other = {"uk": "ru", "ru": "uk"}

        def k1(model, name, lang, mode=None):
            c = cals[mode or model]
            return c.prob(LG[model][name], lang).max(1)

        tv = meta["tv1"]
        lang_o = tv["lang"].to_numpy()
        lang_t = np.array([other[l] for l in lang_o])
        tg = (tv["set"] == "telegram").to_numpy()

        # ---------- R10: зворотний переклад
        R10 = {}
        for mdl in ("base", "aug"):
            ko, kt, kb = k1(mdl, "tv1_orig", lang_o), k1(mdl, "tv1_tr", lang_t), k1(mdl, "tv1_back", lang_o)
            r = {}
            for sl in ("uk", "ru"):
                m = tg & (lang_o == sl)
                noise, lang_eff = L_(kb[m]) - L_(ko[m]), L_(kt[m]) - L_(kb[m])
                r[f"{sl}_to_{other[sl]}"] = {"n": int(m.sum()), "noise_logit": R(noise.mean()), "noise_ci90": q90(boot_mean_diff(noise)),
                                             "language_logit": R(lang_eff.mean()), "language_ci90": q90(boot_mean_diff(lang_eff)),
                                             "total_logit": R((L_(kt[m]) - L_(ko[m])).mean()),
                                             "noise_k1": R((kb[m] - ko[m]).mean()), "language_k1": R((kt[m] - kb[m]).mean()),
                                             "total_k1": R((kt[m] - ko[m]).mean())}
            r["passes_strict"] = bool(all(abs(r[x]["noise_logit"]) < abs(r[x]["language_logit"]) / 3 for x in ("uk_to_ru", "ru_to_uk")))
            R10[mdl] = r
        M["R10_back_translation"] = R10

        # ---------- R3: сталість мовного зсуву за квінтилями (Telegram, базова модель; також aug)
        R3 = {}
        for mdl in ("base", "aug"):
            ko, kt = k1(mdl, "tv1_orig", lang_o), k1(mdl, "tv1_tr", lang_t)
            dl = L_(kt) - L_(ko)
            qs = np.zeros(len(tv), int)
            for sl in ("uk", "ru"):
                m = tg & (lang_o == sl)
                qs[m] = pd.qcut(L_(ko[m]), 5, labels=False, duplicates="drop") + 1

            def comp(idx_uk, idx_ru):
                lq = [(dl[idx_uk][qs[idx_uk] == q].mean() - dl[idx_ru][qs[idx_ru] == q].mean()) / 2 for q in range(1, 6)]
                return np.array(lq), np.polyfit(np.arange(1, 6), lq, 1)[0]
            iu, ir = np.where(tg & (lang_o == "uk"))[0], np.where(tg & (lang_o == "ru"))[0]
            lq, slope = comp(iu, ir)
            bs = [comp(rng.choice(iu, len(iu)), rng.choice(ir, len(ir)))[1] for _ in range(NB)]
            R3[mdl] = {"language_by_quintile_logit": [R(x) for x in lq], "slope": R(slope), "slope_ci90": q90(bs),
                       "constant_shift": bool(q90(bs)[0] <= 0 <= q90(bs)[1]), "mean_language_logit": R(lq.mean())}
        M["R3_shift_constancy"] = R3

        # ---------- R4: частки класів проти фактичного зсуву за техніками (сирі логіти, Telegram + UNLP)
        R4 = {}
        pred_ = (L_(pi["ru"].to_numpy()) - L_(pi["uk"].to_numpy()))
        for mdl in ("base", "aug"):
            D = LG[mdl]["tv1_tr"] - LG[mdl]["tv1_orig"]
            iu, ir = np.where(lang_o == "uk")[0], np.where(lang_o == "ru")[0]
            act = lambda u, r_: (D[u].mean(0) - D[r_].mean(0)) / 2
            A0 = act(iu, ir)
            rho = spearmanr(pred_, A0).statistic
            bs = [spearmanr(pred_, act(rng.choice(iu, len(iu)), rng.choice(ir, len(ir)))).statistic for _ in range(NB)]
            R4[mdl] = {"predicted": {t: R(x) for t, x in zip(unlp.TECHNIQUES, pred_)}, "actual_raw_logit": {t: R(x) for t, x in zip(unlp.TECHNIQUES, A0)},
                       "spearman": R(rho), "ci90": q90(bs), "passes": bool(rho >= 0.6 and q90(bs)[0] > 0)}
        M["R4_class_prior"] = R4

        # ---------- R5: міри зміщення для base, aug, A, B (природні пари, M2M) + рішення
        nat = meta["nat"]
        mm = meta["m2m"]
        ml_o = mm["lang"].to_numpy()
        ml_t = np.array([other[l] for l in ml_o])
        mtg = (mm["set"] == "telegram").to_numpy()
        R5 = {}
        for k in ("base", "aug", "A", "B"):
            mdl = "aug" if k == "aug" else "base"
            nr, nu = k1(mdl, "nat_ru", np.full(len(nat), "ru"), k), k1(mdl, "nat_uk", np.full(len(nat), "uk"), k)
            dn = nr - nu
            ko, kt = k1(mdl, "m2m_orig", ml_o, k), k1(mdl, "m2m_tr", ml_t, k)
            dm = kt - ko
            iu, ir = np.where(mtg & (ml_o == "uk"))[0], np.where(mtg & (ml_o == "ru"))[0]
            m2m_lang = (dm[iu].mean() - dm[ir].mean()) / 2
            bsm = [(dm[rng.choice(iu, len(iu))].mean() - dm[rng.choice(ir, len(ir))].mean()) / 2 for _ in range(NB)]
            R5[k] = {"natural_pairs_ru_minus_uk": R(dn.mean()), "natural_ci90": q90(boot_mean_diff(dn)),
                     "m2m_language_shift": R(m2m_lang), "m2m_ci90": q90(bsm),
                     "fpr_gap_unlp": T5[k]["gap"], "private_macro_f1": T5[k]["private_macro_f1"], "fpr_uk": T5[k]["fpr_uk"]}
        wins = {}
        for bl in ("A", "B"):
            wins[bl] = {m: bool(abs(R5["aug"][m]) <= abs(R5[bl][m]) - 0.01) for m in ("natural_pairs_ru_minus_uk", "m2m_language_shift", "fpr_gap_unlp")}
        n_both = sum(wins["A"][m] and wins["B"][m] for m in wins["A"])
        f1_ok = all(R5["aug"]["private_macro_f1"] >= R5[bl]["private_macro_f1"] - 0.01 for bl in ("A", "B"))
        R5["rule"] = {"aug_better_by_0.01": wins, "metrics_better_than_both": n_both, "f1_not_worse": f1_ok,
                      "fine_tuning_stays_main": bool(n_both >= 2 and f1_ok)}
        M["R5_baselines"] = R5

        # ---------- R11: FPR на тих самих нейтральних текстах
        ne = meta["neutral"]
        nl = ne["lang"].to_numpy()
        nlt = np.array([other[l] for l in nl])
        R11 = {"n": {l: int((nl == l).sum()) for l in ("uk", "ru")}}
        for k in ("base", "aug", "A", "B"):
            mdl = "aug" if k == "aug" else "base"
            fo = cals[k].pred(LG[mdl]["neutral_orig"], nl).any(1)
            ft = cals[k].pred(LG[mdl]["neutral_tr"], nlt).any(1)
            u, r_ = nl == "uk", nl == "ru"

            def g(ix_u, ix_r):
                return 0.5 * ((ft[ix_u].mean() - fo[ix_u].mean()) + (fo[ix_r].mean() - ft[ix_r].mean()))
            iu, ir = np.where(u)[0], np.where(r_)[0]
            bs = [g(rng.choice(iu, len(iu)), rng.choice(ir, len(ir))) for _ in range(NB)]
            R11[k] = {"fpr_uk_orig": R(fo[u].mean()), "fpr_uk_as_ru": R(ft[u].mean()), "fpr_ru_orig": R(fo[r_].mean()),
                      "fpr_ru_as_uk": R(ft[r_].mean()), "same_text_gap": R(g(iu, ir)), "same_text_gap_ci90": q90(bs),
                      "orig_gap_this_subset": R(fo[r_].mean() - fo[u].mean())}
        M["R11_fpr_same_texts"] = R11

        # ---------- R12: переклад вибірки корпусу
        sm = meta["sample"]
        sl_ = sm["lang"].to_numpy()
        R12 = {}
        for mdl in ("aug", "base"):
            sm2 = sm.assign(k_orig=k1(mdl, "sample_orig", sl_), k_uk=k1(mdl, "sample_uk", np.full(len(sm), "uk")))
            cm = sm2.groupby("channel").agg(ref=("ref_label", "first"), o=("k_orig", "mean"), t=("k_uk", "mean"), n=("k_orig", "size"))
            low = (cm.ref == "low").to_numpy()

            def auc(s, lw):
                A_, B_ = s[lw], s[~lw]
                dd = B_[None, :] - A_[:, None]
                return float(((dd < 0) + 0.5 * (dd == 0)).mean())  # вища маніпулятивність у «low»
            ao, at = auc(cm.o.to_numpy(), low), auc(cm.t.to_numpy(), low)
            bs = []
            for _ in range(NB):
                i = rng.integers(0, len(cm), len(cm))
                if low[i].all() or (~low[i]).all():
                    continue
                bs.append((auc(cm.o.to_numpy()[i], low[i]), auc(cm.t.to_numpy()[i], low[i])))
            bs = np.array(bs)
            R12[mdl] = {"channels": int(len(cm)), "posts": int(len(sm)), "auc_orig": R(ao), "auc_translated": R(at),
                        "auc_translated_ci90": q90(bs[:, 1]), "drop": R(ao - at), "drop_ci90": q90(bs[:, 0] - bs[:, 1]),
                        "passes": bool(at >= 0.85 and ao - at <= 0.10),
                        "group_mean_shift_k1": {g_: R(x) for g_, x in (cm.t - cm.o).groupby(cm.ref).mean().items()}}
        M["R12_symmetric_translation_sample"] = R12

        # ---------- R13: H5′ — мовна частка всередині каналів
        h5 = meta["h5"]
        hl = h5["lang"].to_numpy()
        hlt = np.array([other[l] for l in hl])
        R13 = {}
        for mdl in ("aug", "base"):
            hh = h5.assign(k=k1(mdl, "h5_orig", hl), kt=k1(mdl, "h5_tr", hlt))

            def gaps(g_):
                ru, uk = g_[g_.lang == "ru"], g_[g_.lang == "uk"]
                o = ru.k.mean() - uk.k.mean()
                c = 0.5 * ((ru.kt.mean() - uk.k.mean()) + (ru.k.mean() - uk.kt.mean()))
                return o, c, o - c
            per = {c: gaps(g_) for c, g_ in hh.groupby("channel")}
            est = np.mean(list(per.values()), axis=0)
            groups = [g_ for _, g_ in hh.groupby(["channel", "lang"])]
            B = []
            for _ in range(1000):
                bb = pd.concat([g_.iloc[rng.integers(0, len(g_), len(g_))] for g_ in groups])
                B.append(np.mean([gaps(g_) for _, g_ in bb.groupby("channel")], axis=0))
            B = np.array(B)
            ci = q90(B[:, 2])
            R13[mdl] = {"channels": {c: {"gap_orig": R(v[0]), "gap_content": R(v[1]), "gap_language": R(v[2])} for c, v in per.items()},
                        "gap_orig": R(est[0]), "gap_content": R(est[1]), "gap_language": R(est[2]), "gap_language_ci90": ci,
                        "gap_orig_ci90": q90(B[:, 0]), "equivalent_within_0.02": bool(ci[0] >= -0.02 and ci[1] <= 0.02)}
        M["R13_H5prime"] = R13

    rep = REPORTS_DIR / "m1_translation" / a.run
    rep.mkdir(parents=True, exist_ok=False)
    (rep / "metrics.json").write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.concat(rel).round(4).to_csv(rep / "reliability.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(M, ensure_ascii=False, indent=1)[:8000])
    print("Звіт:", rep)


if __name__ == "__main__":
    main()

"""H1: чи штрафує сирий SQI канали з «важкою» (воєнною) тематикою — з незалежною мірою тематики.

    python research/core/C2_sqi_e/h1_topic.py --run h1_topic_v1

Проблема попередньої перевірки: «експозиція» каналу рахувалась із тих самих подій, що й поправка SQI-E (замкнене коло).
Тут тематика визначається незалежно від подій і від детектора технік, двома способами:
  * словник воєнної лексики (uk + ru, корені) — прозоро й відтворювано;
  * ембедінги e5 (ті самі, що для подій): близькість поста до опису «воєнна тематика» мінус до «інша тематика»
    (описи uk і ru, префікс «query: ») — власна модель ембедінгів, не LLM; поріг — така сама частка, як за словником.
Пост «воєнний», якщо так вважають обидва способи (згода — у звіті).

Перевірки:
  (а) рівень постів: k1 ~ воєнний + група + рос. мова (OLS, кластерний бутстреп за каналами, 90 % ДІ) — чи підвищує
      воєнна тематика оцінку детектора за однакових групи й мови;
  (б) рівень каналів: ρ Спірмена «частка воєнних постів» з SQI і з SQI-E, у т. ч. в межах групи (залишки від середнього
      групи) — чи зменшує SQI-E залежність індексу від тематики.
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

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.config import CACHE_DIR, DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.events import EventParams  # noqa: E402

WAR_STEMS = ["обстріл", "обстрел", "ракет", "дрон", "шахед", "shahed", "бпла", "удар", "фронт", "зсу", "всу", "окупант",
             "оккупант", "бойов", "боев", "атак", "вибух", "взрыв", "ппо", "пво", "загину", "погиб", "поранен", "ранен",
             "мобіліз", "мобилиз", "військ", "войск", "полон", "бригад", "артилер", "окуп", "оккуп",
             "тцк", "контрнаступ", "контрнаступл", "авіабомб", "авиабомб", "кабами", "ураження", "поражени"]
WAR_RE = re.compile(r"\b(" + "|".join(WAR_STEMS) + r")", re.IGNORECASE)
PROTO = {
    "war": ["query: новини про війну: обстріли, ракетні удари, бої на фронті, втрати, мобілізація",
            "query: новости о войне: обстрелы, ракетные удары, бои на фронте, потери, мобилизация"],
    "other": ["query: новини про економіку, політику, суспільство, культуру, спорт, погоду",
              "query: новости об экономике, политике, обществе, культуре, спорте, погоде"],
}
MODELS = {"gemma2_2b_lora_v1_fold0": "sqi_e_v2_lang_balanced", "gemma2_2b_lora_aug_v1_fold0": "sqi_e_v3_aug"}


def proto_embeddings() -> dict[str, np.ndarray]:
    import torch
    from transformers import AutoModel, AutoTokenizer
    p = EventParams()
    tok = AutoTokenizer.from_pretrained(p.model_name); model = AutoModel.from_pretrained(p.model_name).eval()
    out = {}
    for k, texts in PROTO.items():
        enc = tok(texts, padding=True, return_tensors="pt")
        with torch.no_grad():
            h = model(**enc).last_hidden_state
        m = enc["attention_mask"].unsqueeze(-1).float()
        v = torch.nn.functional.normalize((h * m).sum(1) / m.sum(1), dim=-1).mean(0)
        out[k] = torch.nn.functional.normalize(v, dim=0).numpy()
    return out


def cluster_ols(d: pd.DataFrame, y: str, n_boot: int, seed: int = 2026) -> dict:
    def X(z):
        return np.column_stack([np.ones(len(z)), z["war"].astype(float), (z.grp == "official_list").astype(float),
                                (z.grp == "unlabeled").astype(float), (z.lang == "ru").astype(float)])
    fit = lambda z: np.linalg.lstsq(X(z), z[y].to_numpy(float), rcond=None)[0]
    base = fit(d)
    chans = d.channel.unique(); by = {c: d[d.channel == c] for c in chans}
    rng = np.random.default_rng(seed)
    B = np.array([fit(pd.concat([by[c] for c in rng.choice(chans, len(chans))])) for _ in range(n_boot)])
    names = ["const", "war", "official_list", "unlabeled", "ru"]
    return {n: {"coef": round(float(base[i]), 4), "lo": round(float(np.quantile(B[:, i], .05)), 4),
                "hi": round(float(np.quantile(B[:, i], .95)), 4)} for i, n in enumerate(names)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="H1: тематика vs SQI")
    ap.add_argument("--run", required=True, help="назва запуску (нова для кожного експерименту)")
    ap.add_argument("--n-boot", type=int, default=300)
    a = ap.parse_args()

    z = np.load(CACHE_DIR / "events_e5_clean.npz")
    emb = z["emb"] / np.linalg.norm(z["emb"], axis=1, keepdims=True)
    P = proto_embeddings()
    sem = pd.Series(emb @ P["war"] - emb @ P["other"], index=z["keys"])

    src = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    po = pd.read_sql("select channel, msg_id, text from posts", src)
    ch = pd.read_sql("select handle as channel, grp from channels", src)
    src.close()
    an = sqlite3.connect(DATA_DIR / "analysis.sqlite")
    sc = pd.read_sql(f"select channel, msg_id, model, lang, k1 from technique_scores where model in ({','.join('?' * len(MODELS))})",
                     an, params=list(MODELS))
    an.close()

    po["key"] = po.channel + ":" + po.msg_id.astype(str)
    po = po[po.key.isin(sem.index)]
    po["lex"] = po.text.fillna("").map(lambda t: bool(WAR_RE.search(t)))  # str.contains ігнорує IGNORECASE скомпільованого виразу
    diff = sem.loc[po.key].to_numpy()
    thr = float(np.quantile(diff, 1 - po["lex"].mean()))  # поріг e5: та сама частка «воєнних», що й за словником
    po["emb"] = diff > thr
    po["war"] = po["lex"] & po["emb"]
    agree = float((po["lex"] == po["emb"]).mean())
    print(f"Постів: {len(po)} · воєнних за словником {po["lex"].mean():.1%}, за e5 {po["emb"].mean():.1%}, обома {po.war.mean():.1%}; "
          f"згода способів {agree:.1%}")

    chan = po.groupby("channel").agg(war_share=("war", "mean"), lex_share=("lex", "mean"), emb_share=("emb", "mean")).reset_index()
    chan = chan.merge(ch, on="channel")
    res = {"run": a.run, "posts": int(len(po)), "war_share_lex": round(float(po["lex"].mean()), 3),
           "war_share_emb": round(float(po["emb"].mean()), 3), "war_share_both": round(float(po.war.mean()), 3),
           "method_agreement": round(agree, 3), "emb_threshold": round(thr, 4),
           "cohen_kappa": round(float(((po["lex"] == po["emb"]).mean() - (po["lex"].mean() * po["emb"].mean() + (1 - po["lex"].mean()) * (1 - po["emb"].mean())))
                                    / (1 - (po["lex"].mean() * po["emb"].mean() + (1 - po["lex"].mean()) * (1 - po["emb"].mean())))), 3), "models": {}}
    for model, sqi_run in MODELS.items():
        d = sc[sc.model == model].merge(po[["channel", "msg_id", "war"]], on=["channel", "msg_id"]).merge(ch, on="channel")
        d = d[(d.channel != "frontliner_ua") & d.grp.notna()]
        ols = cluster_ols(d, "k1", a.n_boot)
        s = pd.read_csv(REPORTS_DIR / "m3_sqi_e" / sqi_run / "sources.csv", encoding="utf-8-sig")[["channel", "SQI", "SQI_E"]]
        t = chan.merge(s, on="channel")
        for c in ("SQI", "SQI_E", "war_share"):
            t[c + "_wg"] = t[c] - t.groupby("grp")[c].transform("mean")  # у межах групи
        rho = lambda x, y: round(float(t[[x, y]].corr("spearman").iloc[0, 1]), 3)
        res["models"][model] = {
            "post_level_war_effect_on_k1": ols["war"], "post_level_group_effect": ols["official_list"], "post_level_ru_effect": ols["ru"],
            "spearman_war_share_vs_SQI": rho("war_share", "SQI"), "spearman_war_share_vs_SQI_E": rho("war_share", "SQI_E"),
            "spearman_within_group_vs_SQI": rho("war_share_wg", "SQI_wg"), "spearman_within_group_vs_SQI_E": rho("war_share_wg", "SQI_E_wg")}
        print(model, json.dumps(res["models"][model], ensure_ascii=False))
        chan = chan.merge(s.rename(columns={"SQI": f"SQI_{model}", "SQI_E": f"SQI_E_{model}"}), on="channel", how="left")

    rep = REPORTS_DIR / "m3_sqi_e" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    (rep / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    chan.sort_values("war_share").round(3).to_csv(rep / "channels.csv", index=False, encoding="utf-8-sig")
    print(f"Звіт: {rep}")


if __name__ == "__main__":
    main()

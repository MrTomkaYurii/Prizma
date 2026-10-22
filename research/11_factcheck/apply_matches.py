"""Етап 5 кроку 11: правило збігу (match_rule) → усі кандидати → таблиця claim_matches нової бази застосунку.

    python research/11_factcheck/apply_matches.py --run claim_matches_v1 --candidates claim_nli_v1 --rule match_rule_v1
    python research/11_factcheck/apply_matches.py --run claim_matches_v2 --scores claim_xenc_scores_v1 [--combine or]

1) Кандидати (reports/m11_factcheck/<candidates>/candidates.csv: e5, lex, p_entail для пар «твердження ↔ пост/стаття»)
   фільтруються правилом з reports/m11_factcheck/<rule>/rule.json (на розмічених парах точність ≥ 0,70).
   З --scores <run> — власною моделлю збігів (score_claim_pairs.py): p_xenc ≥ поріг моделі (OOF-точність ≥ 0,80);
   --combine or — модель АБО правило.
2) Позиція поста щодо твердження (stance): «debunk», якщо в тексті є маркери спростування (фейк, роспроп,
   спростування, заперечили…; на розмічених парах — точність 18/18, повнота 18/28), інакше «spread» (точність 0,82).
   У профілі джерела «поширив спростоване» рахуються лише збіги spread.
3) Нова база застосунку app_v{N+1} — копія найновішої з заміненою таблицею claim_matches (+ колонки stance, method);
   лишаються лише пари, для яких і спростування, і пост/стаття є в базі застосунку.
Звіт: reports/m11_factcheck/<run>/summary.json, matches.csv (без текстів).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.service.claims import DEBUNK  # noqa: E402  (маркери спростування — спільні з живим циклом)

APP = DATA_DIR / "app"


def texts_for(keys: pd.DataFrame) -> dict[tuple, str]:
    out = {}
    tg = sqlite3.connect(f"file:{DATA_DIR / 'telegram' / 'posts.sqlite'}?mode=ro", uri=True)
    web = sqlite3.connect(f"file:{DATA_DIR / 'web' / 'articles.sqlite'}?mode=ro", uri=True)
    for r in keys.itertuples():
        if r.kind == "telegram":
            row = tg.execute("SELECT text FROM posts WHERE channel=? AND msg_id=?", (r.channel, int(r.msg_id))).fetchone()
        else:
            row = web.execute("SELECT COALESCE(title,'') || ' ' || substr(text, 1, 1500) FROM posts WHERE channel=? AND msg_id=?",
                              (r.channel, int(r.msg_id))).fetchone()
        out[(r.channel, int(r.msg_id))] = (row[0] if row else "") or ""
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--candidates", default="claim_nli_v1")
    ap.add_argument("--rule", default="match_rule_v1")
    ap.add_argument("--scores", default="", help="run score_claim_pairs.py — збіги за власною моделлю")
    ap.add_argument("--combine", choices=["model", "or"], default="model")
    ap.add_argument("--no-app", action="store_true", help="лише звіт, без нової бази застосунку")
    a = ap.parse_args()
    rep = REPORTS_DIR / "m11_factcheck"
    out = rep / a.run
    if (out / "summary.json").exists():
        raise FileExistsError(f"{a.run} уже є — нова назва запуску.")
    rule = json.loads((rep / a.rule / "rule.json").read_text(encoding="utf-8"))["rule"]
    c = pd.read_csv(rep / a.candidates / "candidates.csv")
    by_rule = (c.lex >= rule["lex"]) & (c.p_entail >= rule["p_entail"]) & (c.e5 >= rule["e5"])
    method = f"правило {a.rule}"
    if a.scores:
        sc = pd.read_csv(rep / a.scores / "scores.csv")
        thr = json.loads((rep / a.scores / "summary.json").read_text(encoding="utf-8"))["threshold"]
        c = c.merge(sc[["ref_channel", "ref_msg_id", "channel", "msg_id", "p_xenc"]], how="left",
                    on=["ref_channel", "ref_msg_id", "channel", "msg_id"])
        by_rule = (c.lex >= rule["lex"]) & (c.p_entail >= rule["p_entail"]) & (c.e5 >= rule["e5"])
        by_model = c.p_xenc >= thr
        rule = {**rule, "model_scores": a.scores, "model_threshold": thr, "combine": a.combine}
        method = f"модель {a.scores} (поріг {thr})" + (f" або правило {a.rule}" if a.combine == "or" else "")
        by_rule = (by_model | by_rule) if a.combine == "or" else by_model
    m = c[by_rule].copy()
    txt = texts_for(m[["kind", "channel", "msg_id"]].drop_duplicates())
    m["stance"] = [("debunk" if DEBUNK.search(txt.get((r.channel, int(r.msg_id)), "")) else "spread") for r in m.itertuples()]
    m["ref_id"] = m.ref_channel + "/" + m.ref_msg_id.astype("int64").astype(str)
    m["news_id"] = m.channel + "/" + m.msg_id.astype("int64").astype(str)
    m["after"] = (pd.to_datetime(m.date, utc=True, format="ISO8601") > pd.to_datetime(m.ref_date, utc=True, format="ISO8601")).astype(int)
    m = m.sort_values("e5", ascending=False).drop_duplicates(["ref_id", "news_id"])
    out.mkdir(parents=True, exist_ok=True)
    m[["ref_id", "news_id", "kind", "e5", "lex", "p_entail", "stance", "after", "verdict"]].to_csv(out / "matches.csv", index=False)
    summ = {"run": a.run, "rule": rule, "candidates": int(len(c)), "matches": int(len(m)),
            "by_stance": m.stance.value_counts().to_dict(), "by_kind": m.kind.value_counts().to_dict(),
            "after_refutation_share": round(float(m.after.mean()), 3) if len(m) else None,
            "top_spreaders": m[m.stance == "spread"].channel.value_counts().head(15).to_dict()}
    if not a.no_app:
        apps = sorted(APP.glob("app_v*.sqlite"), key=lambda p: int(p.stem[5:]))
        src, n = apps[-1], int(apps[-1].stem[5:])
        dst = APP / f"app_v{n + 1}.sqlite"
        s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
        d = sqlite3.connect(dst)
        s.backup(d); s.close()
        news = {r[0] for r in d.execute("SELECT id FROM news")}
        refs = {r[0] for r in d.execute("SELECT id FROM refutations")}
        keep = m[m.news_id.isin(news) & m.ref_id.isin(refs)]
        d.execute("DROP TABLE IF EXISTS claim_matches")
        d.execute("CREATE TABLE claim_matches (ref_id TEXT, news_id TEXT, score REAL, overlap REAL, after INTEGER, "
                  "stance TEXT, method TEXT, PRIMARY KEY (ref_id, news_id))")
        d.executemany("INSERT INTO claim_matches VALUES (?,?,?,?,?,?,?)",
                      [(r.ref_id, r.news_id, float(r.e5), float(r.lex), int(r.after), r.stance, a.run) for r in keep.itertuples()])
        d.execute("DELETE FROM meta WHERE key IN ('claim_match_model', 'claim_match_threshold', 'claim_match_rule')")
        d.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", [
            ("claim_match_model", json.dumps(f"кандидати e5 ({a.candidates}); {method}; позиція — словник маркерів", ensure_ascii=False)),
            ("claim_match_rule", json.dumps(rule, ensure_ascii=False))])
        d.commit(); d.close()
        summ["app_db"] = {"from": src.name, "to": dst.name, "matches_in_app": int(len(keep)),
                          "by_stance_in_app": keep.stance.value_counts().to_dict()}
    (out / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

r"""Наскрізний приклад для записки v2 (підрозділ 3.4): що видає кожна модель конвеєра для однієї публікації.

Читає готові результати з бази застосунку (лише читання) і перераховує поправку на подію за формулами
(2.10), (2.11), (2.13) записки v2 (k = 3, мовно-збалансована база). Це ілюстрація: основний запуск SQI-E
рахується в research/core на аналітичній базі; m тут — середній k1 постів Telegram у базі застосунку.
Запуск:  C:\prizma\.venv\Scripts\python.exe thesis/v2/tools/example_post.py --run example_post_v1 [--id zerada1/32350]
Результат: reports/thesis_v2/<run>/metrics.json
"""
import argparse, json, os, sqlite3, statistics as st
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", required=True)
ap.add_argument("--id", default="zerada1/32350")
ap.add_argument("--db", default=str(Path(os.environ.get("PRIZMA_HOME", r"C:\prizma")) / "data" / "app" / "app_v12.sqlite"))
a = ap.parse_args()
out = Path(__file__).resolve().parents[3] / "reports" / "thesis_v2" / a.run
out.mkdir(parents=True, exist_ok=True)
c = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
cols = "text,techniques,detected,spans,targets,narratives,relevant_p,event,photo_first_date,date,lang,k1,channel"
r = dict(zip(cols.split(","), c.execute(f"select {cols} from news where id=?", (a.id,)).fetchone()))
rows = c.execute("select channel, lang, k1 from news where event=? and kind='telegram'", (r["event"],)).fetchall()
m = st.mean(x for (x,) in c.execute("select k1 from news where kind='telegram' and k1 is not null"))
by = {}
for ch, lang, k in rows:
    if ch != r["channel"]:
        by.setdefault(lang, []).append(k)
mu = {l: st.mean(v) for l, v in by.items()}
n_eff = len(by) * min(len(v) for v in by.values())
mu_bal = st.mean(mu.values())
k = 3
mu_star = (n_eff * mu_bal + k * m) / (n_eff + k)
r_i = r["k1"] - mu_star
src = dict(zip(["title", "group", "posts", "SQI", "SQI_E", "SQI_E_lo", "SQI_E_hi"], c.execute(
    'select title, "group", posts, SQI, SQI_E, SQI_ci_lo_E, SQI_ci_hi_E from sources where channel=?', (r["channel"],)).fetchone()))
res = {
    "id": a.id, "db": Path(a.db).name, "date": r["date"], "lang": r["lang"], "text": r["text"],
    "m1": {"k1": r["k1"], "techniques": json.loads(r["techniques"]), "detected": r["detected"].split(",")},
    "m2": {"spans": json.loads(r["spans"])},
    "m3": {"event": r["event"], "event_posts": len(rows), "event_channels": len({x[0] for x in rows}),
           "others_by_lang": {l: {"n": len(v), "mean_k1": mu[l]} for l, v in by.items()},
           "m_corpus": m, "mu_bal": mu_bal, "n_eff": n_eff, "mu_star": mu_star, "r": r_i,
           "x_adj": min(1.0, max(0.0, m + r_i))},
    "m4": {"relevant_p": r["relevant_p"], "targets": json.loads(r["targets"]), "narratives": json.loads(r["narratives"] or "[]")},
    "m5": {"claim_matches": c.execute("select count(*) from claim_matches where news_id=?", (a.id,)).fetchone()[0]},
    "photo": {"first_date": r["photo_first_date"]},
    "source": src,
}
(out / "metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("ok", out / "metrics.json")

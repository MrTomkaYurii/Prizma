"""Частка абзаців статей з технікою за групами сайтів: стара модель (+ пороги для статей) проти нової моделі для статей.

    python research/10_online_media/paragraph_group_share.py --run paragraph_group_share_v1

Навіщо: частка «статей з хоча б однією технікою» залежить від довжини статті (більше абзаців — більше шансів на
спрацювання), тому групи сайтів коректніше порівнювати на рівні абзаців. Відношення «санкційні / ІМІ» — проста міра
того, наскільки модель розрізняє групи. Звіт: reports/m10_online_media/<run>/summary.json.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--old", default="articles_scores_v1")
    ap.add_argument("--new", default="articles_scores_art_v1")
    ap.add_argument("--old-thresholds", default=str(REPORTS_DIR / "m10_online_media" / "article_thresholds_v2" / "thresholds.json"))
    a = ap.parse_args()
    th = json.loads(Path(a.old_thresholds).read_text(encoding="utf-8"))["article_thresholds"]
    con = sqlite3.connect(f"file:{DATA_DIR / 'web' / 'articles.sqlite'}?mode=ro", uri=True)
    grp = dict(con.execute("SELECT handle, grp FROM channels").fetchall())
    res = {"run": a.run}
    for name, run, thr in (("old_with_article_thresholds", a.old, th), ("new_article_model", a.new, None)):
        tot, hit, k1 = Counter(), Counter(), Counter()
        for ch, tj, dj, k in con.execute("SELECT channel, techniques, detected, k1 FROM paragraph_scores WHERE run=? AND idx>=0", (run,)):
            g = grp.get(ch, "?")
            d = {t for t, p in json.loads(tj).items() if p >= thr[t]} if thr else set(json.loads(dj))
            tot[g] += 1; hit[g] += bool(d); k1[g] += k or 0.0
        res[name] = {g: {"paragraphs": tot[g], "share_with_technique": round(hit[g] / tot[g], 4),
                         "mean_k1": round(k1[g] / tot[g], 4)} for g in sorted(tot)}
        s = res[name]
        if "imi_white" in s and "sanctioned" in s:
            res[name]["ratio_sanctioned_to_imi"] = {
                "share": round(s["sanctioned"]["share_with_technique"] / max(1e-9, s["imi_white"]["share_with_technique"]), 3),
                "mean_k1": round(s["sanctioned"]["mean_k1"] / max(1e-9, s["imi_white"]["mean_k1"]), 3)}
    out = REPORTS_DIR / "m10_online_media" / a.run
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

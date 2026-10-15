"""Вибірка для розмітки політичного шару (кодова книга v2): ≈ 64 пости з кожного каналу, «сліпі» тексти.

    python research/07_political_layer/make_sample_v2.py --run political_v2

Відбір: оригінальні пости (без пересланих), ≥ 80 символів, без дублікатів тексту, без постів пілоту v1; рівна кількість
з кожного каналу (стратифікація за каналом; мова — природна для каналу). Тексти «сліпі»: прибрано посилання, згадки й
підписи каналів (`prizma.events.clean_text`), а також назви й адреси каналів реєстру, — щоб розмітник не знав джерела.
Порядок постів перемішано (idx), щоб пости одного каналу не йшли підряд.

Вихід: reports/m7_political/<run>/sample_ids.csv (idx, channel, msg_id — у git) і
DATA_DIR/annotation/<run>_texts.jsonl (idx, text — поза git).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()) / "src"))  # корінь репозиторію

from prizma.collect import store  # noqa: E402
from prizma.config import DATA_DIR, REPORTS_DIR  # noqa: E402
from prizma.events import clean_text  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--per-channel", type=int, default=64)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()

    df = store.load_posts()
    df = df[(df.channel != "frontliner_ua") & df.fwd_from.isna() & (df.text.str.len() >= 80)].drop_duplicates("text")
    pilot = pd.read_csv(REPORTS_DIR / "m5_narratives" / "sample_ids.csv")
    df = df[~df.set_index(["channel", "msg_id"]).index.isin(pilot.set_index(["channel", "msg_id"]).index)]

    names = set()
    for _, r in df[["channel", "title"]].drop_duplicates().iterrows():
        names |= {r.channel, str(r.title)}
    # лише цілі слова (інакше «Резидент» спрацьовує всередині «Президент»)
    name_re = re.compile(r"(?<!\w)(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True) if len(n) >= 4) + r")(?!\w)", re.I)
    promo_re = re.compile(r"[^.!?\n]*(підпиш|подпиш|subscribe|прислать контент|надіслати новину|надіслати контент|"
                          r"наш канал|наш telegram|facebook \| |\| x \||youtube|instagram|t\.me/)[^.!?\n]*[.!?]?", re.I)

    def blind(t: str) -> str:
        t = promo_re.sub(" ", clean_text(t))  # рекламні рядки й підписи каналу (пост часто склеєний в один рядок)
        return re.sub(r"\s+", " ", name_re.sub("[джерело]", t)).strip()

    parts = [g.sample(min(a.per_channel, len(g)), random_state=a.seed) for _, g in df.groupby("channel")]
    s = pd.concat(parts).sample(frac=1, random_state=a.seed).reset_index(drop=True)
    s["text_blind"] = s.text.map(blind)
    s = s[s.text_blind.str.len() >= 60].reset_index(drop=True)
    s["idx"] = range(len(s))

    rep = REPORTS_DIR / "m7_political" / a.run
    rep.mkdir(parents=True, exist_ok=True)
    s[["idx", "channel", "msg_id"]].to_csv(rep / "sample_ids.csv", index=False)
    out = DATA_DIR / "annotation" / f"{a.run}_texts.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for r in s.itertuples():
            f.write(json.dumps({"idx": r.idx, "text": r.text_blind}, ensure_ascii=False) + "\n")
    print(f"Вибірка: {len(s)} постів з {s.channel.nunique()} каналів; групи: {s.grp.value_counts().to_dict()}")
    print(f"ID → {rep / 'sample_ids.csv'}\nТексти → {out}")


if __name__ == "__main__":
    main()

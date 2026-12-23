"""Завантажує мітки розмітника «claude» (configs/labels/labels_claude_political_v2.tsv) у таблицю annotations_v2.

    python research/07_political_layer/load_claude_labels_v2.py --run political_v2
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())  # корінь репозиторію
sys.path.insert(0, str(ROOT / "src"))

from prizma.annotate import political as P  # noqa: E402
from prizma.config import REPORTS_DIR  # noqa: E402

MODEL = "claude-opus-5-5"


def parse(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = (line.split("\t") + ["", "", ""])[:4]
        idx, rel, narr, tg = parts
        targets = []
        for t in filter(None, (x.strip() for x in tg.split(","))):
            actor, tone = t.split(":")
            targets.append({"actor": actor, "tone": "T" + tone})
        rows.append({"idx": int(idx), **P.normalize({"relevant": int(rel), "targets": targets,
                                                     "narratives": [n.strip() for n in narr.split(",") if n.strip()]})})
    return rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="political_v2")
    a = ap.parse_args()
    ids = pd.read_csv(REPORTS_DIR / "m7_political" / a.run / "sample_ids.csv").set_index("idx")
    rows = parse(ROOT / "configs" / "labels" / "labels_claude_political_v2.tsv")
    for r in rows:
        r["channel"], r["msg_id"] = ids.loc[r["idx"], "channel"], int(ids.loc[r["idx"], "msg_id"])
    con = P.connect()
    print(f"Завантажено міток claude: {P.save_labels(con, rows, 'claude', MODEL)}")
    con.close()


if __name__ == "__main__":
    main()

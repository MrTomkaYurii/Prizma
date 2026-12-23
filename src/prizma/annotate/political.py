"""Політичний шар (кодова книга v2): мішень-актор і тон щодо неї + релевантність і наративи v1.

Окрема таблиця `annotations_v2` (пілот v1 у `annotations` не змінюється). Розмітку виконують мовні моделі
(передрозмітка; модель, версія, промпт = кодова книга, дата — фіксуються) і автор (сліпа вибіркова перевірка).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import pandas as pd

from prizma.annotate.core import NARRATIVES
from prizma.collect import store
from prizma.config import REPO_ROOT

CODEBOOK = REPO_ROOT / "configs" / "codebooks" / "codebook_v2.md"
CODEBOOK_VERSION = "v2"
ACTORS = [f"A{i}" for i in range(1, 11)]
ACTOR_UK = {"A1": "Президент і ОП", "A2": "Уряд і держоргани", "A3": "Рада, партії, політики", "A4": "Сили оборони",
            "A5": "Правоохоронні й антикорупційні", "A6": "Українське суспільство", "A7": "США", "A8": "ЄС, Європа, НАТО",
            "A9": "Росія", "A10": "Інші держави й міжнародні орг."}
TONES = ["T-", "T0", "T+"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS annotations_v2 (
    channel TEXT NOT NULL,
    msg_id INTEGER NOT NULL,
    annotator TEXT NOT NULL,       -- claude / qwen3 / author
    model_version TEXT,
    codebook TEXT,
    relevant INTEGER,
    narratives TEXT,               -- JSON-список N1..N10
    targets TEXT,                  -- JSON-список {"actor": "A1", "tone": "T-"}
    rationale TEXT,
    created_at TEXT,
    PRIMARY KEY (channel, msg_id, annotator)
);
"""


def connect():
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def codebook_text() -> str:
    return CODEBOOK.read_text(encoding="utf-8")


def normalize(d: dict) -> dict | None:
    """Перевіряє й нормалізує відповідь: невідомі коди відкидаються, мішені — без повторів, до 3."""
    try:
        rel = int(d.get("relevant", 0))
    except (TypeError, ValueError):
        return None
    narr = sorted({n for n in (d.get("narratives") or []) if n in NARRATIVES}) if rel else []
    tg, seen = [], set()
    for t in (d.get("targets") or []) if rel else []:
        if not isinstance(t, dict):
            continue
        a, tone = str(t.get("actor", "")).strip(), str(t.get("tone", "")).strip().replace("−", "-")
        if a in ACTORS and tone in TONES and a not in seen:
            tg.append({"actor": a, "tone": tone}); seen.add(a)
    return {"relevant": rel, "narratives": narr, "targets": tg[:3], "rationale": str(d.get("rationale", ""))[:300]}


def parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return normalize(json.loads(m.group(0)))
    except json.JSONDecodeError:
        return None


def save_labels(con, rows: list[dict], annotator: str, model_version: str) -> int:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con.executemany("INSERT OR REPLACE INTO annotations_v2 VALUES (?,?,?,?,?,?,?,?,?,?)", [
        (r["channel"], int(r["msg_id"]), annotator, model_version, CODEBOOK_VERSION, int(r["relevant"]),
         json.dumps(r["narratives"], ensure_ascii=False), json.dumps(r["targets"], ensure_ascii=False),
         r.get("rationale"), now) for r in rows])
    con.commit()
    return len(rows)


def load_labels() -> pd.DataFrame:
    con = connect()
    df = pd.read_sql("SELECT * FROM annotations_v2", con)
    con.close()
    df["narratives"] = df["narratives"].apply(json.loads)
    df["targets"] = df["targets"].apply(json.loads)
    return df

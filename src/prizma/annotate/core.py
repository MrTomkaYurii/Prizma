"""Сховище міток, вибірка для розмітки, кодова книга та коефіцієнт узгодженості Кріппендорфа."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from prizma.collect import store
from prizma.config import REPO_ROOT

CODEBOOK = REPO_ROOT / "configs" / "codebooks" / "codebook_v1.md"
CODEBOOK_VERSION = "v1"
NARRATIVES = [f"N{i}" for i in range(1, 11)]
NARR_UK = {
    "N1": "Дискредитація України", "N2": "Мобілізація і ТЦК", "N3": "Посилення страхів війни",
    "N4": "Безнадійність опору", "N5": "Дискредитація Заходу", "N6": "«Росія — жертва»",
    "N7": "Звеличення Росії", "N8": "Приховані змови", "N9": "Недовіра до медіа", "N10": "«Перемога близько»",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS annotations (
    channel TEXT NOT NULL,
    msg_id INTEGER NOT NULL,
    annotator TEXT NOT NULL,       -- claude / mamaylm / qwen3 / author
    model_version TEXT,            -- точна версія моделі (для людини — «author»)
    codebook TEXT,                 -- версія кодової книги
    relevant INTEGER,
    narratives TEXT,               -- JSON-список кодів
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


def make_sample(n_per_channel: int = 11, min_chars: int = 80, seed: int = 2026) -> pd.DataFrame:
    """Стратифікована вибірка: однакова кількість постів з кожного каналу (без пересланих і дублікатів)."""
    df = store.load_posts()
    df = df[(df["text"].str.len() >= min_chars) & df["fwd_from"].isna()].drop_duplicates("text")
    parts = [d.sample(min(n_per_channel, len(d)), random_state=seed) for _, d in df.groupby("channel")]
    return pd.concat(parts).sort_values(["channel", "msg_id"]).reset_index(drop=True)


def save_labels(con, rows: list[dict], annotator: str, model_version: str) -> int:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con.executemany(
        "INSERT OR REPLACE INTO annotations VALUES (?,?,?,?,?,?,?,?,?)",
        [(r["channel"], int(r["msg_id"]), annotator, model_version, CODEBOOK_VERSION, int(r["relevant"]),
          json.dumps(sorted(set(r.get("narratives", [])) & set(NARRATIVES)), ensure_ascii=False),
          r.get("rationale"), now) for r in rows])
    con.commit()
    return len(rows)


def load_labels() -> pd.DataFrame:
    con = connect()
    df = pd.read_sql("SELECT * FROM annotations", con)
    con.close()
    df["narratives"] = df["narratives"].apply(json.loads)
    for c in NARRATIVES:
        df[c] = df["narratives"].apply(lambda x, c=c: int(c in x))
    return df


def parse_json(text: str) -> dict | None:
    """Витягує перший JSON-об'єкт з відповіді моделі й перевіряє формат."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        d["relevant"] = int(d.get("relevant", 0))
        d["narratives"] = [n for n in d.get("narratives", []) if n in NARRATIVES] if d["relevant"] else []
        return d
    except (json.JSONDecodeError, ValueError, TypeError):
        return None


# ---------------- Узгодженість ----------------
def krippendorff_alpha_nominal(data: np.ndarray) -> float:
    """α Кріппендорфа для номінальних даних. data: [розмітники × одиниці], np.nan — пропуск.

    α = 1 − D_o / D_e: 1 — повна згода, 0 — згода на рівні випадковості, < 0 — систематична незгода.
    """
    units = [data[:, j][~np.isnan(data[:, j])] for j in range(data.shape[1])]
    units = [u for u in units if len(u) >= 2]
    if not units:
        return float("nan")
    values = np.unique(np.concatenate(units))
    idx = {v: i for i, v in enumerate(values)}
    o = np.zeros((len(values), len(values)))
    for u in units:
        m = len(u)
        for a in range(m):
            for b in range(m):
                if a != b:
                    o[idx[u[a]], idx[u[b]]] += 1 / (m - 1)
    n_c = o.sum(1); n = n_c.sum()
    d_o = (o.sum() - np.trace(o)) / n
    d_e = (n * n - (n_c ** 2).sum()) / (n * (n - 1))
    return float(1 - d_o / d_e) if d_e > 0 else float("nan")


def agreement_table(labels: pd.DataFrame, annotators: list[str]) -> pd.DataFrame:
    """α Кріппендорфа для релевантності й кожного наративу між заданими розмітниками (на спільних постах)."""
    lab = labels[labels["annotator"].isin(annotators)]
    rows = []
    for col in ["relevant"] + NARRATIVES:
        piv = lab.pivot_table(index="annotator", columns=["channel", "msg_id"], values=col, aggfunc="first")
        piv = piv.reindex(annotators)
        rows.append({"мітка": col if col == "relevant" else f"{col} {NARR_UK[col]}",
                     "α": krippendorff_alpha_nominal(piv.to_numpy(float)),
                     "одиниць": int(piv.notna().all(0).sum()), "частка «так»": float(np.nanmean(piv.to_numpy(float)))})
    return pd.DataFrame(rows)

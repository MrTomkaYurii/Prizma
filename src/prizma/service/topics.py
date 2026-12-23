"""Теми в реальному часі: той самий метод, що й події ядра (src/prizma/events.py) — ембедінги e5 очищених текстів +
онлайн-кластеризація в часі (поріг 0,92, подія активна 48 год, не довше 72 год).

Кожен цикл живого конвеєра: кластеризуємо пости бази застосунку за останні `horizon_h` годин (ембедінги кешуються,
тож рахуються лише нові пости). Кластер, про який написали ≥ `min_sources` каналів, — тема. Номер теми стабільний:
кластер успадковує номер, який мала більшість його постів раніше (з пакетного експорту чи попереднього циклу);
інакше отримує новий «L…» (від першого поста кластера).
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from prizma import events as ev

WORD = re.compile(r"[a-zа-яіїєґ'’]{5,}")


def _first_sentence(t: str, n: int = 140) -> str:
    t = re.sub(r"^[^\wА-Яа-яЇїІіЄєҐґ«\"]+", "", t.strip().split("\n")[0]).strip()
    m = re.match(r"(.{25,}?[.!?])(\s|$)", t)
    s = m.group(1) if m else t
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


class LiveTopics:
    def __init__(self, device, horizon_h: int = 72, min_sources: int = 4):
        from transformers import AutoModel, AutoTokenizer
        self.p = ev.EventParams()
        self.device, self.horizon_h, self.min_sources = device, horizon_h, min_sources
        self.tok = AutoTokenizer.from_pretrained(self.p.model_name)
        self.model = AutoModel.from_pretrained(self.p.model_name).to(device).eval()
        self.cache: dict[str, np.ndarray] = {}

    @torch.inference_mode()
    def _embed(self, texts: list[str]) -> np.ndarray:
        out = []
        for i in range(0, len(texts), self.p.batch_size):
            enc = self.tok(["passage: " + t[: self.p.max_chars] for t in texts[i:i + self.p.batch_size]], truncation=True,
                           max_length=512, padding=True, return_tensors="pt").to(self.device)
            with torch.autocast(device_type=self.device.type, dtype=torch.bfloat16, enabled=self.device.type == "cuda"):
                h = self.model(**enc).last_hidden_state.float()
            m = enc["attention_mask"].unsqueeze(-1).float()
            out.append(torch.nn.functional.normalize((h * m).sum(1) / m.sum(1), dim=-1).cpu().numpy())
        return np.concatenate(out)

    def update(self, app_db: Path) -> dict:
        """Перераховує теми останніх horizon_h годин і записує їх у базу застосунку. Повертає підсумок."""
        con = sqlite3.connect(app_db, timeout=60)  # живий конвеєр і сайти пишуть у цю базу одночасно
        since = (datetime.now(timezone.utc) - timedelta(hours=self.horizon_h)).isoformat(timespec="seconds")
        # лише пости Telegram; статті сайтів отримують тему окремо — за центроїдом постів теми (web_live.assign_topics)
        tg = " AND (kind IS NULL OR kind = 'telegram')" if "kind" in {r[1] for r in con.execute("PRAGMA table_info(news)")} else ""
        D = pd.read_sql(f"SELECT id, channel, date, text, topic_id FROM news WHERE date >= ?{tg} ORDER BY date", con, params=(since,))
        if D.empty:
            con.close()
            return {"posts": 0, "topics": 0}
        missing = [i for i, k in enumerate(D.id) if k not in self.cache]
        if missing:
            E = self._embed([ev.clean_text(D.text[i]) or D.text[i] for i in missing])
            for i, v in zip(missing, E):
                self.cache[D.id[i]] = v
        keep = set(D.id)
        self.cache = {k: v for k, v in self.cache.items() if k in keep}  # пам'ять не росте
        E = np.stack([self.cache[k] for k in D.id])
        t = pd.to_datetime(D.date, utc=True)
        hours = ((t - t.min()).dt.total_seconds() / 3600).to_numpy()
        D["cl"] = ev.cluster_online(E, hours, self.p)

        D["words"] = D.text.str.lower().map(lambda s: set(WORD.findall(s)))
        df = Counter(w for ws in D.words for w in ws)
        sqi = dict(con.execute("SELECT channel, COALESCE(SQI_E, SQI, 0) FROM sources").fetchall())
        old_titles = dict(con.execute("SELECT id, title FROM topics").fetchall())
        rows, assign, used = [], [], set()
        # більші кластери першими обирають успадкований номер; кожен номер — лише одному кластеру
        groups = sorted(D.groupby("cl"), key=lambda x: -len(x[1]))
        for cl, g in groups:
            if g.channel.nunique() < self.min_sources:
                continue
            prev = [x for x, _ in Counter(x for x in g.topic_id if isinstance(x, str) and x).most_common() if x not in used]
            tid = prev[0] if prev else "L" + hashlib.md5(g.id.iloc[0].encode()).hexdigest()[:8]
            used.add(tid)
            lead = g.assign(r=g.channel.map(sqi).fillna(0)).sort_values(["r", "date"], ascending=[False, True]).iloc[0]
            rows.append({"id": tid, "title": old_titles.get(tid) or _first_sentence(lead.text),
                         "keywords": self._keywords(g, df, len(D)), "start": g.date.min(), "end": g.date.max(),
                         "n_posts": int(len(g)), "n_sources": int(g.channel.nunique())})
            assign += [(tid, i) for i in g.id]
        if rows:
            cols = {r[1] for r in con.execute("PRAGMA table_info(topics)")}
            if "updated_at" not in cols:
                con.execute("ALTER TABLE topics ADD COLUMN updated_at TEXT")
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            con.executemany("DELETE FROM topics WHERE id = ?", [(r["id"],) for r in rows])
            con.executemany('INSERT INTO topics (id, title, keywords, start, "end", n_posts, n_sources, updated_at) '
                            "VALUES (?,?,?,?,?,?,?,?)",
                            [(r["id"], r["title"], r["keywords"], r["start"], r["end"], r["n_posts"], r["n_sources"], now) for r in rows])
            con.execute(f"UPDATE news SET topic_id = NULL WHERE date >= ? AND topic_id LIKE 'L%'{tg}", (since,))
            con.executemany("UPDATE news SET topic_id = ? WHERE id = ?", assign)
            # дублікати номерів (з попередньої версії) — лишаємо найновіший рядок
            con.execute("DELETE FROM topics WHERE rowid NOT IN (SELECT MAX(rowid) FROM topics GROUP BY id)")
            con.commit()
        con.close()
        return {"posts": int(len(D)), "topics": len(rows), "new_topics": sum(r["id"].startswith("L") for r in rows)}

    @staticmethod
    def _keywords(g: pd.DataFrame, df: Counter, n: int, k: int = 5) -> str:
        """Слова, які вжили ≥ 25 % каналів теми (мінімум 2), зважені рідкістю серед усіх постів горизонту."""
        per: dict[str, set] = {}
        for chn, ws in zip(g.channel, g.words):
            for w in ws:
                per.setdefault(w, set()).add(chn)
        n_ch = g.channel.nunique()
        need = max(2, int(np.ceil(0.25 * n_ch)))
        score = {w: len(c) / n_ch * np.log(n / df[w]) for w, c in per.items() if len(c) >= need}
        return ", ".join(sorted(score, key=score.get, reverse=True)[:k])

"""Цифри з бази застосунку для пульта (лише читання). Друкує JSON; потрібна лише стандартна бібліотека."""
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

files = [p for p in Path(r"C:\Prizma\data\app").glob("app_v*.sqlite") if re.fullmatch(r"app_v\d+", p.stem)]
if files:
    db = max(files, key=lambda p: int(p.stem[5:]))
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
    one = lambda sql, *a: con.execute(sql, a).fetchone()[0]
    post, art = "COALESCE(kind,'') != 'web'", "kind = 'web'"
    print(json.dumps({
        "file": db.name, "size_mb": round(db.stat().st_size / 2**20),
        "posts": one(f"SELECT count(*) FROM news WHERE {post}"), "articles": one(f"SELECT count(*) FROM news WHERE {art}"),
        "posts_24h": one(f"SELECT count(*) FROM news WHERE {post} AND ingested_at >= ?", since),
        "articles_24h": one(f"SELECT count(*) FROM news WHERE {art} AND ingested_at >= ?", since),
        "last_post": one(f"SELECT max(ingested_at) FROM news WHERE {post}"),
        "last_article": one(f"SELECT max(ingested_at) FROM news WHERE {art}"),
        "refutations": one("SELECT count(*) FROM refutations"), "claim_matches": one("SELECT count(*) FROM claim_matches"),
    }))
    con.close()

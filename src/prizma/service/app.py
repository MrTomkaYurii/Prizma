r"""Сервіс моделей ПРИЗМИ (FastAPI): аналіз довільного тексту + живий конвеєр нових постів Telegram
і статей онлайн-видань / спростувань фактчекерів (prizma.service.web_live).

Запуск (з кореня репозиторію):
    C:\\prizma\\.venv\\Scripts\\python.exe -m prizma.service.app --port 8077
    ... --no-collect      # без збору з Telegram (лише аналіз тексту й дооцінка вже зібраних постів)
    ... --interval 300    # як часто збирати нові пости, с
    ... --web-every 1800  # як часто збирати статті сайтів і спростування (RSS), с; 0 — цикл сайтів вимкнено
    ... --mt-stream full     # переклад англійською в потоці: full — заголовки й тексти (типово), titles — лише
                             # заголовки (VPS без GPU; тексти — на запит), off — лише на запит. Або PRIZMA_MT_STREAM

Ендпоінти: GET /health · GET /status · POST /analyze {"text": "..."} · POST /translate {"texts": [...], "tgt": "en"} · POST /localize {"text", "detected", "kind"}
"""
from __future__ import annotations

import argparse
import os

# менше фрагментації відеопам'яті між пачками різної довжини (до імпорту torch)
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
import asyncio
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from prizma.service.live import LivePipeline, newest_app_db
from prizma.service.models import ART_MODEL, Models

STATE: dict = {}


class AnalyzeIn(BaseModel):
    text: str


class AnalyzeUrlIn(BaseModel):
    url: str


class LiveConfigIn(BaseModel):
    chunk: int | None = None  # 1, 2, 4, 8, 16, 32, 64 або null — авто


class AdminControlIn(BaseModel):
    key: str
    value: bool | int | str | None = None


class AdminActionIn(BaseModel):
    action: str


class LocalizeIn(BaseModel):
    text: str
    detected: list[str]
    kind: str = "post"


class TranslateIn(BaseModel):
    texts: list[str]
    tgt: str = "en"
    src: str | None = None


def get_translator():
    """Один спільний перекладач (NLLB) для /translate і для живого конвеєра; модель вантажиться при першому перекладі."""
    if "translator" not in STATE:
        from prizma.service.translate import MODEL, Translator
        STATE["translator"] = Translator()
        STATE["translator_model"] = MODEL
    return STATE["translator"]


def create_app(collect: bool, interval: int, poll: int = 60, web_every: int = 1800, mt_stream: str | None = None, max_age_h: int = 48) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # другий LoRA-адаптер (техніки в статтях) — лише коли увімкнено цикл сайтів
        from prizma.service.control import Control, LogBuffer
        log = LogBuffer()
        control = Control(log)
        STATE["log"], STATE["control"] = log, control
        models = await asyncio.to_thread(lambda: Models(log=log, article_model=ART_MODEL if web_every else None))
        STATE["models"] = models
        from prizma.service.topics import LiveTopics
        # e5 (теми, ембедінги статей і спростувань) — типово на процесорі: на GPU вона займає ≈ 2 ГБ, і тоді моделям
        # технік не вистачає відеопам'яті (Windows переливає її в ОЗП, пост — 4–5 с замість часток секунди); на CPU
        # e5 ≈ 0,1 с на текст, а теми рахуються в повільному циклі. PRIZMA_TOPICS_DEVICE=cuda — повернути на GPU.
        import os as _os
        import torch as _torch
        topics_dev = _torch.device(_os.environ.get("PRIZMA_TOPICS_DEVICE", "cpu"))
        topics = await asyncio.to_thread(LiveTopics, topics_dev)
        app_db = newest_app_db()
        web = None
        from prizma.service.translate import StreamQueue
        mt = StreamQueue(get_translator, control.values["mt_stream"] or mt_stream, log=log)
        STATE["mt"] = mt
        if web_every:
            from prizma.service.web_live import WebLivePipeline
            web = WebLivePipeline(models, app_db, topics, every=web_every, mt=mt, log=log)  # режим потоку — mt.mode (пульт)
            STATE["web"] = web
        live = LivePipeline(models, app_db, interval=interval, collect=collect, max_age_h=max_age_h, topics=topics, poll=poll, web=web, mt=mt, log=log)
        STATE["live"] = live
        if not collect:
            control.values["collect"] = False
        control.apply(STATE)
        log(f"[сервіс] готовий: база {app_db.name}, пульт {control.values}")
        tasks = [asyncio.create_task(live.run()), asyncio.create_task(mt.run())]
        tasks += [asyncio.create_task(web.run())] if web else []
        yield
        for t in tasks:
            t.cancel()

    app = FastAPI(title="ПРИЗМА — сервіс моделей", lifespan=lifespan)

    @app.get("/", response_class=HTMLResponse)
    def index():
        st = STATE.get("live").status if "live" in STATE else {}
        ws = STATE["web"].status if "web" in STATE else None
        web = (f"<p>Цикл сайтів і фактчекерів: запусків {ws['runs']} · статей додано {ws['total'].get('articles_added', 0)} · "
               f"спростувань {ws['total'].get('refutations_added', 0)} · останній {ws['last_run']}</p>") if ws else "<p>Цикл сайтів вимкнено.</p>"
        return (f"<meta charset=utf-8><body style='font:15px sans-serif;background:#0A0A0A;color:#F2F2EC;padding:24px'>"
                f"<h2>ПРИЗМА — сервіс моделей</h2><p>Це API для застосунку, а не сайт. Застосунок: "
                f"<a style='color:#FFD400' href='http://localhost:5093'>http://localhost:5093</a></p>"
                f"<p>Моделі: {'готові' if 'models' in STATE else 'завантажуються…'} · циклів живого збору: {st.get('cycles', 0)} · "
                f"нових постів оцінено: {st.get('total_new', 0)} · останній цикл: {st.get('last_cycle')}</p>{web}"
                f"<p><a style='color:#FFD400' href='/status'>/status</a> · <a style='color:#FFD400' href='/docs'>/docs</a></p>")

    @app.get("/health")
    def health():
        return {"ok": "models" in STATE}

    @app.get("/status")
    def status():
        return {"models": STATE["models"].version if "models" in STATE else None,
                "live": STATE["live"].status if "live" in STATE else None,
                "web": STATE["web"].status if "web" in STATE else None,
                "translate": STATE["translator"].stats if "translator" in STATE else None,
                "translate_stream": STATE["mt"].status if "mt" in STATE else None}

    @app.post("/analyze")
    async def analyze(body: AnalyzeIn):
        text = body.text.strip()
        if not 20 <= len(text) <= 20000:
            raise HTTPException(422, "Текст має містити від 20 до 20 000 символів.")
        if "models" not in STATE:
            raise HTTPException(503, "Моделі ще завантажуються.")
        res = (await asyncio.to_thread(STATE["models"].analyze, [text]))[0]
        return {**res, "models": STATE["models"].version}

    @app.post("/localize")
    async def localize(body: LocalizeIn):
        """Підсвітка за техніками на вимогу (коли новину відкрили): для кожної знайденої техніки — речення, де вона явно
        виражена, або [] («у тексті загалом»). Кеш — PRIZMA_HOME/data/app/localize.sqlite (ключ: модель + вид + текст + техніки)."""
        if "models" not in STATE:
            raise HTTPException(503, "Моделі ще завантажуються.")
        if "control" in STATE and not STATE["control"].values["localize"]:
            raise HTTPException(409, "Підсвітку за техніками вимкнено на пульті.")
        if body.kind not in ("post", "article") or not 1 <= len(body.text) <= 60000:
            raise HTTPException(422, "kind — post / article, текст до 60 000 символів.")
        import hashlib, json as _json, sqlite3
        from prizma.config import PRIZMA_HOME
        m = STATE["models"]
        det = sorted(set(body.detected) & set(m.techniques))
        ver = m.version.get("techniques_articles" if body.kind == "article" else "techniques")
        key = hashlib.sha1(f"{ver}|{body.kind}|{','.join(det)}|{body.text}".encode("utf-8")).hexdigest()
        db = PRIZMA_HOME / "data" / "app" / "localize.sqlite"
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE IF NOT EXISTS loc (h TEXT PRIMARY KEY, model TEXT, result TEXT)")
        row = con.execute("SELECT result FROM loc WHERE h = ?", (key,)).fetchone()
        if row:
            con.close()
            return {"techniques": _json.loads(row[0]), "cached": True, "model": ver}
        res = await asyncio.to_thread(m.localize, body.text, det, body.kind)
        con.execute("INSERT OR REPLACE INTO loc VALUES (?, ?, ?)", (key, ver, _json.dumps(res)))
        con.commit(); con.close()
        return {"techniques": res, "cached": False, "model": ver}

    @app.get("/live/config")
    def live_config():
        from prizma.service.control import CHUNKS
        return {"chunk": STATE["control"].values["chunk"] if "control" in STATE else None, "options": list(CHUNKS)}

    @app.post("/live/config")
    def set_live_config(body: LiveConfigIn):
        return admin_control(AdminControlIn(key="chunk", value=body.chunk))

    # ---------- пульт суперадміна (у застосунку — /admin/control, лише суперадмін) ----------
    @app.get("/admin/state")
    def admin_state():
        from prizma.service.control import snapshot
        if "control" not in STATE:
            raise HTTPException(503, "Сервіс ще запускається.")
        return snapshot(STATE, STATE["control"])

    @app.post("/admin/control")
    def admin_control(body: AdminControlIn):
        if "control" not in STATE:
            raise HTTPException(503, "Сервіс ще запускається.")
        try:
            STATE["control"].set(STATE, body.key, body.value)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return {"control": STATE["control"].values}

    @app.post("/admin/action")
    def admin_action(body: AdminActionIn):
        """Дії: live_now / slow_now (цикли Telegram), web_now (цикл сайтів), clear_localize (кеш підсвітки за техніками)."""
        log = STATE.get("log", print)
        if body.action == "live_now" and "live" in STATE:
            STATE["live"].wake("fast")
        elif body.action == "slow_now" and "live" in STATE:
            STATE["live"].wake("slow")
        elif body.action == "web_now" and "web" in STATE:
            STATE["web"].wake()
        elif body.action == "clear_localize":
            import sqlite3
            from prizma.config import PRIZMA_HOME
            db = PRIZMA_HOME / "data" / "app" / "localize.sqlite"
            if db.exists():
                con = sqlite3.connect(db); con.execute("DELETE FROM loc"); con.commit(); con.execute("VACUUM"); con.close()
        else:
            raise HTTPException(422, "Невідома дія або цю частину сервісу не запущено.")
        log(f"[пульт] дія: {body.action}")
        return {"ok": True}

    @app.get("/live/feed")
    def live_feed():
        """Реальний процес для сторінки «Наживо»: надійшло з Telegram → черга → пачка на GPU (етап) → збережено в БД."""
        return STATE["live"].feed_snapshot() if "live" in STATE else {"batch": None, "queue": [], "arrived": [], "saved": []}

    @app.post("/translate")
    async def translate(body: TranslateIn):
        """Машинний переклад для читання (оцінки — на оригіналі); речення кешуються, модель вантажиться при першому запиті."""
        if body.tgt not in ("en", "uk", "ru") or (body.src and body.src not in ("uk", "ru", "en")):
            raise HTTPException(422, "Підтримуються мови uk, ru, en.")
        if not body.texts or len(body.texts) > 50 or sum(map(len, body.texts)) > 60000:
            raise HTTPException(422, "Від 1 до 50 текстів, разом до 60 000 символів.")
        out, segs = await asyncio.to_thread(get_translator().translate_aligned, body.texts, body.tgt, body.src)
        return {"texts": out, "segments": segs, "model": STATE["translator_model"], "machine": True}

    @app.post("/analyze_url")
    async def analyze_url(body: AnalyzeUrlIn):
        if "models" not in STATE:
            raise HTTPException(503, "Моделі ще завантажуються.")
        from prizma.service.fetch import chunks, fetch
        try:
            src = await asyncio.to_thread(fetch, body.url)
        except ValueError as e:
            raise HTTPException(422, str(e))
        except Exception as e:
            raise HTTPException(502, f"Не вдалося завантажити: {type(e).__name__}")
        text = src.pop("text")[:20000]
        parts = chunks(text)
        res = await asyncio.to_thread(STATE["models"].analyze, [p for _, p in parts])
        return {**merge(text, parts, res), "source": src, "chunks": len(parts), "models": STATE["models"].version}

    return app


def merge(text: str, parts: list, res: list[dict]) -> dict:
    """Зведення частин довгого тексту: ймовірність техніки — максимум, фрагменти — зі зсувом, мішені й наративи — об'єднання."""
    if len(res) == 1:
        return {**res[0], "text": text}
    tech = {k: max(r["techniques"][k] for r in res) for k in res[0]["techniques"]}
    detected = sorted({d for r in res for d in r["detected"]})
    spans = [[s + off, e + off] + rest for (off, _), r in zip(parts, res) for s, e, *rest in r["spans"]]
    tg = {}
    for r in res:
        for t in r["targets"]:
            if t["actor"] not in tg or t["p"] > tg[t["actor"]]["p"]:
                tg[t["actor"]] = t
    nar = {}
    for r in res:
        for n in r["narratives"]:
            nar[n["code"]] = max(nar.get(n["code"], 0), n["p"])
    return {"text": text, "lang": max(res, key=lambda r: 1)["lang"], "techniques": tech, "detected": detected,
            "k1": max(tech.values()), "spans": spans, "relevant_p": max(r["relevant_p"] for r in res),
            "narr_p": max(r["narr_p"] for r in res), "narratives": [{"code": k, "p": v} for k, v in nar.items()],
            "targets": list(tg.values())}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8077)
    ap.add_argument("--interval", type=int, default=300, help="повільний цикл: теми, фото, кольори, с")
    ap.add_argument("--poll", type=int, default=60, help="швидкий цикл: збір і аналіз нових постів, с")
    ap.add_argument("--no-collect", action="store_true", help="без збору з Telegram")
    ap.add_argument("--web-every", type=int, default=1800, help="цикл сайтів і фактчекерів, с (30–60 хв); 0 — вимкнено")
    ap.add_argument("--mt-stream", choices=["full", "titles", "off"], default=None,
                    help="переклад англійською в потоці (типово PRIZMA_MT_STREAM або full)")
    ap.add_argument("--max-age-h", type=int, default=48, help="оцінювати пости не старші за N год (дооцінювання після простою)")
    a = ap.parse_args()
    import uvicorn
    uvicorn.run(create_app(not a.no_collect, a.interval, a.poll, a.web_every, a.mt_stream, a.max_age_h), host="127.0.0.1", port=a.port)


if __name__ == "__main__":
    main()

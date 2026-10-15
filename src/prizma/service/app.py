r"""Сервіс моделей ПРИЗМИ (FastAPI): аналіз довільного тексту + живий конвеєр нових постів Telegram.

Запуск (з кореня репозиторію):
    C:\\prizma\\.venv\\Scripts\\python.exe -m prizma.service.app --port 8077
    ... --no-collect      # без збору з Telegram (лише аналіз тексту й дооцінка вже зібраних постів)
    ... --interval 300    # як часто збирати нові пости, с

Ендпоінти: GET /health · GET /status · POST /analyze {"text": "..."}
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from prizma.service.live import LivePipeline, newest_app_db
from prizma.service.models import Models

STATE: dict = {}


class AnalyzeIn(BaseModel):
    text: str


class AnalyzeUrlIn(BaseModel):
    url: str


def create_app(collect: bool, interval: int, poll: int = 60) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        models = await asyncio.to_thread(Models)
        STATE["models"] = models
        from prizma.service.topics import LiveTopics
        topics = await asyncio.to_thread(LiveTopics, models.device)
        live = LivePipeline(models, newest_app_db(), interval=interval, collect=collect, topics=topics, poll=poll)
        STATE["live"] = live
        task = asyncio.create_task(live.run())
        yield
        task.cancel()

    app = FastAPI(title="ПРИЗМА — сервіс моделей", lifespan=lifespan)

    @app.get("/", response_class=HTMLResponse)
    def index():
        st = STATE.get("live").status if "live" in STATE else {}
        return (f"<meta charset=utf-8><body style='font:15px sans-serif;background:#0A0A0A;color:#F2F2EC;padding:24px'>"
                f"<h2>ПРИЗМА — сервіс моделей</h2><p>Це API для застосунку, а не сайт. Застосунок: "
                f"<a style='color:#FFD400' href='http://localhost:5093'>http://localhost:5093</a></p>"
                f"<p>Моделі: {'готові' if 'models' in STATE else 'завантажуються…'} · циклів живого збору: {st.get('cycles', 0)} · "
                f"нових постів оцінено: {st.get('total_new', 0)} · останній цикл: {st.get('last_cycle')}</p>"
                f"<p><a style='color:#FFD400' href='/status'>/status</a> · <a style='color:#FFD400' href='/docs'>/docs</a></p>")

    @app.get("/health")
    def health():
        return {"ok": "models" in STATE}

    @app.get("/status")
    def status():
        return {"models": STATE["models"].version if "models" in STATE else None,
                "live": STATE["live"].status if "live" in STATE else None}

    @app.post("/analyze")
    async def analyze(body: AnalyzeIn):
        text = body.text.strip()
        if not 20 <= len(text) <= 20000:
            raise HTTPException(422, "Текст має містити від 20 до 20 000 символів.")
        if "models" not in STATE:
            raise HTTPException(503, "Моделі ще завантажуються.")
        res = (await asyncio.to_thread(STATE["models"].analyze, [text]))[0]
        return {**res, "models": STATE["models"].version}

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
    ap.add_argument("--no-collect", action="store_true")
    a = ap.parse_args()
    import uvicorn
    uvicorn.run(create_app(not a.no_collect, a.interval, a.poll), host="127.0.0.1", port=a.port)


if __name__ == "__main__":
    main()

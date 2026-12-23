"""Свіжі знімки застосунку для презентації (бриф: Playwright + Edge, 1600×1000, масштаб 1,25, світла тема).
Застосунок має бути запущений (.claude/launch.json → prizma-web, http://localhost:5093). Запуск: python shots.py"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "img"
BASE = "http://localhost:5093"
SHOTS = {"scr_news": "/news/zerada1.32350", "scr_sources": "/sources"}
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    ctx = b.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=1.25)
    ctx.add_cookies([{"name": "pz_theme", "value": "light", "url": BASE}])
    pg = ctx.new_page()
    for _ in range(90):  # очікування, поки застосунок підніметься
        try:
            pg.goto(BASE, wait_until="domcontentloaded")
            break
        except Exception:
            pg.wait_for_timeout(2000)
    for name, path in SHOTS.items():
        pg.goto(BASE + path, wait_until="networkidle")
        pg.wait_for_timeout(2500)
        pg.screenshot(path=str(OUT / f"{name}.png"))
        print(name, pg.title(), pg.url)
    b.close()

"""HTML-схема → PNG 300 dpi через Edge (Playwright). Запуск: python render_html.py <файл.html> <вихід.png> [ширина_см]"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
src, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
width_cm = float(sys.argv[3]) if len(sys.argv) > 3 else 16.5
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1100, "height": 800}, device_scale_factor=round(width_cm / 2.54 * 300 / 1100, 3))
    pg.goto(src.as_uri()); pg.wait_for_timeout(300)
    pg.locator("body").screenshot(path=str(out))
    b.close()
print("ok", out)

"""Автономна HTML-копія презентації ПРИЗМА: усі слайди й зображення в одному файлі (base64), гортання стрілками
або клацанням, масштаб під вікно, N — нотатки доповідача, F — повний екран. Запуск: python export_html.py"""
import base64
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

HERE = Path(__file__).resolve().parent
from datetime import date
OUT = Path(f"C:/Prizma-main/diploma/final/2_Презентація_SQI-L_{date.today().isoformat()}.html")
OUT.parent.mkdir(parents=True, exist_ok=True)
deck = json.loads((HERE / "deck.json").read_text(encoding="utf-8"))


def embed(m):
    path = Path(unquote(urlparse(m.group(1)).path.lstrip("/")))
    return 'src="data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode() + '"'


slides = [re.sub(r'src="(file:///[^"]+)"', embed, (HERE / "slides" / f"{sid}.html").read_text(encoding="utf-8"))
          for sid in deck["order"]]
page = f"""<!doctype html>
<html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{deck['title']}</title>
<style>
* {{ margin: 0; box-sizing: border-box; }}
html, body {{ height: 100%; background: #2b2b2b; overflow: hidden; }}
#stage {{ position: absolute; left: 50%; top: 50%; width: 1920px; height: 1080px; transform-origin: 0 0; }}
section {{ position: absolute !important; inset: 0; display: none; }}
section.on {{ display: block; }}
aside {{ display: none; }}
table {{ border-collapse: collapse; }}
#notes {{ position: fixed; left: 0; right: 0; bottom: 0; max-height: 30%; overflow: auto; background: #fff;
  font: 17px/1.5 Calibri, Arial, sans-serif; padding: 12px 20px; border-top: 3px solid #111; display: none; }}
#hint {{ position: fixed; right: 12px; bottom: 8px; color: #9a9a9a; font: 12px Calibri, Arial, sans-serif; }}
</style></head><body>
<div id="stage">{''.join(slides)}</div>
<div id="notes"></div>
<div id="hint">← → гортати · N — нотатки · F — повний екран</div>
<script>
const S = [...document.querySelectorAll('section')], stage = document.getElementById('stage');
const notes = document.getElementById('notes');
let i = Math.max(0, (parseInt(location.hash.slice(1)) || 1) - 1);
function fit() {{ const k = Math.min(innerWidth / 1920, innerHeight / 1080);
  stage.style.transform = `scale(${{k}}) translate(-960px, -540px)`; }}
function show() {{ S.forEach((s, j) => s.classList.toggle('on', j === i)); location.hash = i + 1;
  const a = S[i].querySelector('aside'); notes.textContent = a ? a.textContent : ''; }}
addEventListener('resize', fit);
addEventListener('keydown', e => {{
  if (['ArrowRight', 'PageDown', ' '].includes(e.key)) i = Math.min(S.length - 1, i + 1);
  else if (['ArrowLeft', 'PageUp'].includes(e.key)) i = Math.max(0, i - 1);
  else if (e.key === 'Home') i = 0; else if (e.key === 'End') i = S.length - 1;
  else if (e.key.toLowerCase() === 'n') notes.style.display = notes.style.display === 'block' ? 'none' : 'block';
  else if (e.key.toLowerCase() === 'f') document.documentElement.requestFullscreen?.();
  else return;
  show(); }});
addEventListener('click', e => {{ if (e.target.closest('#notes')) return;
  i = e.clientX > innerWidth / 2 ? Math.min(S.length - 1, i + 1) : Math.max(0, i - 1); show(); }});
fit(); show();
</script></body></html>"""
OUT.write_text(page, encoding="utf-8")
print(OUT, round(OUT.stat().st_size / 1e6, 1), "МБ,", len(slides), "слайдів")

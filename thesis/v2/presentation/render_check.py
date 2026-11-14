"""Рендер і перевірка слайдів: PNG кожного слайда (render/NN.png) і автоматичні перевірки верстки.
Перевіряється: (1) жоден елемент не виходить за 1920×1080; (2) текст не переповнює свій блок; (3) вміст тіла слайда
не заходить на блок «Головне:» і підвал; (4) заголовок уміщується в один рядок; (5) рисунки завантажилися.
Запуск: python render_check.py [номери слайдів]. Код виходу 1, якщо є дефекти."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE / "render"
CHECK = r"""() => {
  const sec = document.querySelector('section'); const bad = [];
  const r = el => el.getBoundingClientRect();
  for (const el of sec.querySelectorAll('*')) {
    if (el.closest('aside')) continue;
    const b = r(el);
    if (b.width === 0 && b.height === 0) continue;
    if (b.left < -1 || b.top < -1 || b.right > 1921 || b.bottom > 1081)
      bad.push(`за межами слайда: <${el.tagName}> ${el.textContent.trim().slice(0, 50)}`);
    if (['P','TD','TH','H1','H2'].includes(el.tagName) && (el.scrollWidth > el.clientWidth + 2))
      bad.push(`текст ширший за блок: ${el.textContent.trim().slice(0, 60)}`);
    if (el.tagName === 'IMG' && !el.naturalWidth) bad.push(`рисунок не завантажився: ${el.src.slice(-60)}`);
  }
  const key = [...sec.children].find(e => e.textContent.trim().startsWith('Результат:'));
  const keyTop = key ? r(key).top : 1080;
  const bodies = [...sec.children].filter(e => e.tagName === 'DIV' && r(e).top > 200 && r(e).top < keyTop - 2);
  const limit = key ? keyTop - 8 : 1000;
  for (const bd of bodies) {
    let maxb = 0;
    for (const d of bd.querySelectorAll('*')) { const q = r(d); if (q.height > 0) maxb = Math.max(maxb, q.bottom); }
    if (maxb > limit) bad.push(`тіло слайда заходить на «Результат:» на ${Math.round(maxb - limit)} px`);
    for (const d of bd.querySelectorAll('div,table')) {
      const q = r(d), p = r(bd);
      if (q.right > p.right + 2) bad.push(`блок виходить праворуч за робочу зону на ${Math.round(q.right - p.right)} px`);
    }
  }
  const pre = [...sec.children].find(e => e.tagName === "P" && /^(Питання|Актуальність|Маємо):/.test(e.textContent.trim()));
  if (pre && bodies.length && r(pre).bottom > r(bodies[0]).top - 4) bad.push(`преамбула довша за 2 рядки на ${Math.round(r(pre).bottom - r(bodies[0]).top + 4)} px`);
  const foot = [...sec.children].find(e => e.tagName === 'DIV' && r(e).top > keyTop + 10);
  if (foot && r(foot).bottom > 1074) bad.push(`джерела не вміщуються в підвал на ${Math.round(r(foot).bottom - 1074)} px`);
  const h = sec.querySelector('h2');
  if (h && h.scrollWidth > h.clientWidth + 2) bad.push('заголовок не вміщується в рядок');
  if (key) { const p = key.querySelector('p'); if (p.scrollHeight > r(key).height + 2) bad.push('текст «Результат:» не вміщується'); }
  return bad;
}"""


def main():
    order = json.loads((HERE / "deck.json").read_text(encoding="utf-8"))["order"]
    only = {int(x) for x in sys.argv[1:]}
    OUT.mkdir(exist_ok=True)
    problems = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge")
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        for k, sid in enumerate(order, 1):
            if only and k not in only:
                continue
            html = (HERE / "slides" / f"{sid}.html").read_text(encoding="utf-8")
            tmp = HERE / "_tmp.html"
            tmp.write_text('<!doctype html><html><head><meta charset="utf-8"><style>*{margin:0;box-sizing:border-box}'
                           'body{margin:0}aside{display:none}table{border-collapse:collapse}</style></head><body>'
                           + html + "</body></html>", encoding="utf-8")
            pg.goto(tmp.as_uri())
            pg.wait_for_load_state("networkidle")
            bad = pg.evaluate(CHECK)
            pg.locator("section").screenshot(path=str(OUT / f"{k:02d}.png"))
            if bad:
                problems += len(bad)
                print(f"{k:02d} {sid}:")
                for x in dict.fromkeys(bad):
                    print("   ✗", x)
        b.close()
    (HERE / "_tmp.html").unlink(missing_ok=True)
    print("дефектів:", problems)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

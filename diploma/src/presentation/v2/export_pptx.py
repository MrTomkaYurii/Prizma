"""Експорт презентації ПРИЗМА в редагований PPTX (адаптовано з експортера ФАКТУМ).

Кожен слайд slides/*.html верстається в Edge (1920×1080, шрифти Georgia/Calibri), з DOM знімаються координати й стилі,
і слайд відтворюється нативними об'єктами PowerPoint: текстові поля, прямокутники й рамки, рисунки.
Текст <aside> переходить у нотатки доповідача. Потрібні playwright (msedge) і python-pptx.  Запуск: python export_pptx.py"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

HERE = Path(__file__).resolve().parent
DECK = HERE
PPTX = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[3] / "diploma" / "final" / "Презентація.pptx"
EMU = 6350  # 1 px слайда 1920×1080 = 6350 EMU (16:9, 13,333 дюйма)

# адреси завантажених у презентацію зображень -> локальні файли
BLOBS = {}
# Верстка тими самими шрифтами, що будуть у PowerPoint: заголовки Georgia, текст Arial
CSS = """
* { margin: 0; box-sizing: border-box; }
body { margin: 0; background: #fff; }
section { position: relative; width: 1920px; height: 1080px; overflow: hidden; }
aside { display: none; }
ol, ul { padding-left: 1.3em; }
table { border-collapse: collapse; width: 100%; }
"""
SHAPES = {"arrow-right": MSO_SHAPE.RIGHT_ARROW, "arrow-up": MSO_SHAPE.UP_ARROW, "arrow-down": MSO_SHAPE.DOWN_ARROW}

COLLECT = r"""() => {
  const out = [], sec = document.querySelector('section');
  const TEXT = new Set(['P', 'H1', 'H2', 'H3', 'LI', 'TD', 'TH']);
  const R = el => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
  const runs = el => {
    const res = [];
    const walk = n => { for (const c of n.childNodes) {
      if (c.nodeType === 3) { if (c.textContent.length) { const s = getComputedStyle(c.parentElement);
        res.push({t: c.textContent, color: s.color, b: parseInt(s.fontWeight) >= 600, i: s.fontStyle === 'italic',
                  size: parseFloat(s.fontSize), serif: s.fontFamily.includes('Georgia'), hl: c.parentElement.tagName === 'SPAN' ? s.backgroundColor : ''}); } }
      else if (c.nodeName === 'BR') res.push({br: 1});
      else if (c.nodeType === 1) walk(c); } };
    walk(el); return res; };
  const visit = el => {
    const s = getComputedStyle(el);
    if (el.tagName === 'ASIDE' || s.display === 'none') return;
    const sides = ['Top', 'Right', 'Bottom', 'Left'].map(k => ({w: parseFloat(s['border' + k + 'Width']) || 0,
      c: s['border' + k + 'Color'], st: s['border' + k + 'Style']}));
    const bg = s.backgroundColor;
    if (el !== sec && el.tagName !== 'TABLE' && (bg !== 'rgba(0, 0, 0, 0)' || sides.some(x => x.w > 0 && x.st !== 'none')))
      out.push({k: 'box', r: R(el), bg, sides});
    if (el.tagName === 'IMG') { out.push({k: 'img', r: R(el), src: el.src, nw: el.naturalWidth, nh: el.naturalHeight}); return; }
    if (el.tagName.toLowerCase() === 'svg') {
      const poly = el.querySelector('polygon');   // svg без polygon (не стрілка) пропускається
      if (poly) out.push({k: 'arrow', r: R(el), kind: el.getAttribute('data-kind'), fill: poly.getAttribute('fill')});
      return; }
    if (TEXT.has(el.tagName)) {
      let prefix = '';
      if (el.tagName === 'LI') { const p = el.parentElement;
        prefix = p.tagName === 'OL' ? (Array.from(p.children).indexOf(el) + 1) + '. ' : '•  '; }
      out.push({k: 'text', r: R(el), runs: runs(el), prefix, align: s.textAlign, lh: s.lineHeight,
                fs: parseFloat(s.fontSize), upper: s.textTransform === 'uppercase', ls: parseFloat(s.letterSpacing) || 0,
                pad: [s.paddingTop, s.paddingRight, s.paddingBottom, s.paddingLeft].map(parseFloat)});
      return; }
    for (const c of el.children) visit(c);
  };
  visit(sec);
  return out;
}"""


def arrow_svg(m):
    kind, style = m.group(1), m.group(2)
    w = int(re.search(r"width:(\d+)px", style).group(1))
    h = int(re.search(r"height:(\d+)px", style).group(1))
    c = re.search(r"background:(#[0-9A-Fa-f]{6})", style).group(1)
    pts = {"arrow-right": f"0,{h*.3} {w*.6},{h*.3} {w*.6},0 {w},{h/2} {w*.6},{h} {w*.6},{h*.7} 0,{h*.7}",
           "arrow-down": f"{w*.3},0 {w*.7},0 {w*.7},{h*.6} {w},{h*.6} {w/2},{h} 0,{h*.6} {w*.3},{h*.6}",
           "arrow-up": f"{w*.3},{h} {w*.7},{h} {w*.7},{h*.4} {w},{h*.4} {w/2},0 0,{h*.4} {w*.3},{h*.4}"}[kind]
    return f'<svg data-kind="{kind}" width="{w}" height="{h}" style="flex:none"><polygon points="{pts}" fill="{c}"/></svg>'


def page(html):
    html = re.sub(r'<x-shape kind="(arrow-\w+)" style="([^"]*)"></x-shape>', arrow_svg, html)
    html = re.sub(r'/_blob/([0-9a-f]{32})', lambda m: BLOBS[m.group(1)].as_uri(), html)
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{html}</body></html>'


def rgb(css):
    v = [int(float(x)) for x in re.findall(r"[\d.]+", css)[:3]]
    return RGBColor(*v)


def transparent(css):
    return css.startswith("rgba") and float(re.findall(r"[\d.]+", css)[3]) == 0


def E(px):
    return Emu(int(round(px * EMU)))


def plain(sh):
    """Прибрати стиль теми (тінь, ефекти) — лише явно задані заливка й контур."""
    st = sh._element.find(qn("p:style"))
    if st is not None:
        sh._element.remove(st)


def rect(slide, x, y, w, h, fill=None, line=None, line_w=0, dash=False):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, E(x), E(y), E(max(w, 0.5)), E(max(h, 0.5)))
    plain(sh)
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = line
        sh.line.width = E(line_w)
        if dash:
            sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        sh.line.fill.background()
    return sh


def add_box(slide, it):
    x, y, w, h = it["r"]
    sides = it["sides"]
    vis = [s for s in sides if s["w"] > 0 and s["st"] != "none"]
    uniform = len(vis) == 4 and len({(s["w"], s["c"]) for s in vis}) == 1
    fill = None if transparent(it["bg"]) else rgb(it["bg"])
    if uniform:
        rect(slide, x, y, w, h, fill, rgb(vis[0]["c"]), vis[0]["w"], vis[0]["st"] == "dashed")
        return
    if fill:
        rect(slide, x, y, w, h, fill)
    t, r_, b, l_ = sides
    for s, (sx, sy, sw, sh) in ((t, (x, y, w, t["w"])), (b, (x, y + h - b["w"], w, b["w"])),
                                (l_, (x, y, l_["w"], h)), (r_, (x + w - r_["w"], y, r_["w"], h))):
        if s["w"] > 0 and s["st"] != "none":
            rect(slide, sx, sy, sw, sh, rgb(s["c"]))


def add_img(slide, it):
    x, y, w, h = it["r"]
    path = Path(unquote(urlparse(it["src"]).path.lstrip("/")))
    k = min(w / it["nw"], h / it["nh"])  # object-fit: contain
    iw, ih = it["nw"] * k, it["nh"] * k
    slide.shapes.add_picture(str(path), E(x + (w - iw) / 2), E(y + (h - ih) / 2), E(iw), E(ih))


def add_text(slide, it):
    x, y, w, h = it["r"]
    if it["prefix"]:  # маркер списку стоїть ліворуч від рамки <li>
        x -= 1.3 * it["fs"]
        w += 1.3 * it["fs"]
    pt, pr, pb, pl = it["pad"]
    lh = float(it["lh"][:-2]) if it["lh"].endswith("px") else it["fs"] * 1.15
    single = (h - pt - pb) < lh * 1.5  # один рядок: не переносити, центрувати по висоті
    tb = slide.shapes.add_textbox(E(x), E(y), E(w + (2 if single else 4)), E(h))
    tf = tb.text_frame
    tf.word_wrap = not single
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE if single else MSO_ANCHOR.TOP
    tf.margin_top, tf.margin_right, tf.margin_bottom, tf.margin_left = E(pt), E(pr), E(pb), E(pl)
    p = tf.paragraphs[0]
    p.alignment = {"center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}.get(it["align"], PP_ALIGN.LEFT)
    p.line_spacing = 1.0 if single else Pt(lh * 0.5)  # багаторядковий текст — точний інтервал, як у браузері
    p.space_before = p.space_after = Pt(0)
    runs = list(it["runs"])
    if it["prefix"] and runs:
        runs.insert(0, dict(runs[0], t=it["prefix"]))
    for rn in runs:
        if rn.get("br"):
            p.add_line_break()
            continue
        text = rn["t"].replace("\n", " ")
        text = re.sub(r"\s+", " ", text)
        if it["upper"]:
            text = text.upper()
        r = p.add_run()
        r.text = text
        f = r.font
        f.size = Pt(rn["size"] * 0.5)
        f.bold = rn["b"]
        f.italic = rn["i"]
        f.name = "Georgia" if rn["serif"] else "Calibri"
        r._r.get_or_add_rPr().set("lang", "uk-UA")      # українська для перевірки правопису (без червоних хвиль)
        f.color.rgb = rgb(rn["color"])
        if rn.get("hl") and not transparent(rn["hl"]):  # підсвічений фрагмент (span з фоном) → виділення тексту
            from lxml import etree
            rpr = r._r.get_or_add_rPr()
            hl = etree.SubElement(rpr, qn("a:highlight"))
            clr = etree.SubElement(hl, qn("a:srgbClr"))
            clr.set("val", "%02X%02X%02X" % tuple(rgb(rn["hl"])))
        if it["ls"]:  # міжлітерний інтервал (сотні пункта)
            r._r.get_or_add_rPr().set("spc", str(int(it["ls"] * 0.5 * 100)))
    # прибрати пробіли на початку першого фрагмента
    if p.runs:
        p.runs[0].text = p.runs[0].text.lstrip()


def build():
    order = json.loads((DECK / "deck.json").read_text(encoding="utf-8"))["order"]
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(1920 * EMU), Emu(1080 * EMU)
    tmp = HERE / "_slide.html"
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        for sid in order:
            html = (DECK / "slides" / f"{sid}.html").read_text(encoding="utf-8")
            a = re.search(r"<aside>(.*?)</aside>", html, re.S)
            tmp.write_text(page(html), encoding="utf-8")
            pg.goto(tmp.as_uri())
            pg.wait_for_load_state("networkidle")
            items = pg.evaluate(COLLECT)
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            bg = re.search(r"<section[^>]*background:(#[0-9A-Fa-f]{6})", html).group(1)
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor.from_string(bg[1:])
            for it in items:
                {"box": add_box, "img": add_img, "text": add_text,
                 "arrow": lambda s, i: setattr(rect_arrow(s, i), "name", "arrow")}[it["k"]](slide, it)
            slide.notes_slide.notes_text_frame.text = a.group(1).strip() if a else ""
        b.close()
    tmp.unlink()
    PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(PPTX)
    print("слайдів:", len(order), "->", PPTX)
    top = HERE.parents[3] / "diploma" / "final"
    if top.is_dir() and len(sys.argv) == 1:
        try:
            (top / "2_Презентація.pptx").write_bytes(PPTX.read_bytes())
            if (HERE.parents[3] / "diploma" / "final" / "Доповідь.docx").exists():
                (top / "2_Доповідь.docx").write_bytes((HERE.parents[3] / "diploma" / "final" / "Доповідь.docx").read_bytes())
            print("  + копія: diploma/final/2_Презентація.pptx та 2_Доповідь.docx")
        except PermissionError:
            print("  ! diploma/final/2_Презентація.pptx відкрито — копію не оновлено")


def rect_arrow(slide, it):
    x, y, w, h = it["r"]
    sh = slide.shapes.add_shape(SHAPES[it["kind"]], E(x), E(y), E(w), E(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(it["fill"][1:])
    sh.line.fill.background()
    plain(sh)
    return sh


if __name__ == "__main__":
    build()

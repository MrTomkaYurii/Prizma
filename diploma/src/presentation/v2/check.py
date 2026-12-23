"""Перевірка верстки (сітка): переповнення комірок, вихід за слайд, низ літератури, заповнення рисунками."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
H = Path(__file__).parent
order = json.loads((H / "deck.json").read_text(encoding="utf-8"))["order"]
JS = r"""()=>{const s=document.querySelector('section');const out=[];
for(const e of s.querySelectorAll('p,h1,h2,img,table,div')){const r=e.getBoundingClientRect();const t=(e.textContent||e.src||'').slice(0,40);
 if(r.right>1922) out.push('RIGHT '+t+' '+Math.round(r.right));
 if(r.bottom>1080) out.push('BOTTOM '+t);
 if((e.tagName==='DIV'||e.tagName==='P')&&e.clientHeight>0&&e.scrollHeight>e.clientHeight+3) out.push('TALL '+t+' '+e.scrollHeight+'>'+e.clientHeight);
 if(e.tagName==='P'&&e.scrollWidth>e.clientWidth+2) out.push('WIDE '+t);}
const lit=[...s.querySelectorAll('[data-r=lit],[data-r=foot]')];const last=lit.length?Math.max(...lit.map(p=>p.getBoundingClientRect().bottom)):0;
if(last>1032) out.push('LIT-BOTTOM '+Math.round(last));
const b=s.querySelector('[data-r=body]');const info=[];
if(b){info.push('body '+Math.round(b.getBoundingClientRect().height));
 for(const i of b.querySelectorAll('img')){const r=i.getBoundingClientRect();const k=Math.min(r.width/i.naturalWidth,r.height/i.naturalHeight);
  info.push('img '+Math.round(i.naturalWidth*k)+'x'+Math.round(i.naturalHeight*k)+' у '+Math.round(r.width)+'x'+Math.round(r.height));}}
return [out,info];}"""
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge"); pg = b.new_page(viewport={"width": 1920, "height": 1080})
    for sid in order:
        pg.goto((H / "slides" / f"{sid}.html").as_uri()); pg.wait_for_load_state("networkidle")
        pg.add_style_tag(content="*{margin:0;box-sizing:border-box} body{margin:0} aside{display:none}")
        out, info = pg.evaluate(JS)
        print(sid, "|", "; ".join(info), *sorted(set(out))[:6], sep="\n  " if out else " ")
    b.close()

"""Заміна рисунків у docx на комплект acad_color або acad_gray (зіставлення за вмістом)."""
import docx, io, sys
import numpy as np
from PIL import Image
from docx.oxml.ns import qn
from pathlib import Path
SRC, OUT, MODE = sys.argv[1], sys.argv[2], sys.argv[3]   # MODE: color | gray
FIG = Path("C:/Prizma-main/diploma/src/figures")              # acad_color / acad_gray — в основній копії (поза git)
CH4 = Path(__file__).resolve().parents[2] / "figures" / "acad"   # рисунки розділу 4 — у репозиторії
def thumb(im):
    a=np.asarray(im.convert("L").resize((64,64)),float); a-=a.mean(); n=np.linalg.norm(a); return a/(n or 1)
files={f.name: f for f in (FIG/"acad_gray").glob("*.png")}
files.update({n: CH4/n for n in ("4_op_factors.png","4_bns_modes.png")})
lib={n:(thumb(Image.open(f)), Image.open(f).size) for n,f in files.items()}
def load(name):
    if name.startswith("4_op") or name.startswith("4_bns"):
        im=Image.open(CH4/name)
    else:
        im=Image.open(FIG/("acad_color" if MODE=="color" else "acad_gray")/name)
    if im.mode in ("RGBA","LA","P"):
        im=im.convert("RGBA"); bg=Image.new("RGBA",im.size,(255,255,255,255)); bg.alpha_composite(im); im=bg
    im=im.convert("L" if MODE=="gray" else "RGB")
    b=io.BytesIO(); im.save(b,"PNG",dpi=(600,600),optimize=True); return b.getvalue(), im.size
d=docx.Document(SRC); done=set(); log=[]
for drawing in d.element.body.iter(qn("w:drawing")):
    blip=next(drawing.iter(qn("a:blip")),None)
    if blip is None: continue
    part=d.part.related_parts[blip.get(qn("r:embed"))]
    if not str(part.partname).endswith(".png"): continue      # скани публікацій (jpg) не чіпаємо
    im=Image.open(io.BytesIO(part.blob)); th=thumb(im); ar=im.size[0]/im.size[1]
    sc=sorted(((float((th*v[0]).sum())-0.3*abs(np.log(ar/(v[1][0]/v[1][1]))),k) for k,v in lib.items()),reverse=True)
    best,s=sc[0][1],sc[0][0]
    if s<0.45: raise SystemExit(f"низька схожість {part.partname}: {best} {s:.2f}")
    blob,(w,h)=load(best)
    if id(part) not in done:
        part._blob=blob; done.add(id(part))
    # зберегти ширину, висоту — за пропорціями нового рисунка
    ext=drawing.find(".//"+qn("wp:extent")); cx=int(ext.get("cx")); cy=int(round(cx*h/w))
    old_cy=int(ext.get("cy")); ext.set("cy",str(cy))
    for e in drawing.iter(qn("a:ext")):
        if e.get("cx")==str(cx): e.set("cy",str(cy))
    log.append((str(part.partname),best,round(s,3),round(cy/old_cy,3)))
for l in log: print(*l)
print("замінено",len(log))
d.save(OUT)

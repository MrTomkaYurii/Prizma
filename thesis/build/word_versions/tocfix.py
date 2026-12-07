import docx,re,sys,pymupdf
from docx.oxml.ns import qn
W=lambda t: qn("w:"+t)
SRC=sys.argv[1]; PDF=sys.argv[2]; WRITE=len(sys.argv)>3
d=docx.Document(SRC)
pdf=pymupdf.open(PDF)
norm=lambda s: re.sub(r"\s+"," ",s.replace("\xa0"," ")).strip()
pages=[]
for i in range(len(pdf)):
    ls=[norm(l) for l in pdf[i].get_text().splitlines() if l.strip()]
    num=next((l for l in ls[:3] if l.isdigit()),None)
    pages.append((num," ".join(ls)))
toc_end=max(i for i,(n,t) in enumerate(pages) if "PAGEREF" in t or t.startswith("Зміст") or " Зміст " in t[:40]) if False else 9
changes=[]
for p in d.element.body.iter(W("p")):
    if p.find(".//"+W("instrText")) is None or "PAGEREF" not in "".join(x.text or "" for x in p.iter(W("instrText"))): continue
    ts=list(p.iter(W("t")))
    title=norm("".join(t.text or "" for t in ts[:-1])); old=ts[-1].text
    key=title[:45]
    hit=None
    for i,(n,t) in enumerate(pages):
        if i<9: continue
        # заголовок має стояти як рядок сторінки
        lines=[norm(l) for l in pdf[i].get_text().splitlines()]
        if any(l and key.startswith(l[:45]) and len(l)>=min(len(key),12) and l[:20]==key[:20] for l in lines):
            hit=n; break
    changes.append((title[:70],old,hit))
    if WRITE and hit and hit!=old: ts[-1].text=hit
for c in changes: print(("*" if c[1]!=c[2] else " "),c)
if WRITE: d.save(SRC)

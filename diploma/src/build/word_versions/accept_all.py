"""Копія docx з прийнятими всіма правками (для вимірювання обсягу)."""
import sys, docx
from docx.oxml.ns import qn
W=lambda t: qn('w:'+t)
d=docx.Document(sys.argv[1]); body=d.element.body
for el in list(body.iter(W('del'))):
    par=el.getparent()
    if par.tag==W('rPr'):  # видалений знак абзацу: злити абзац з наступним
        p=par.getparent().getparent()
        nxt=p.getnext()
        par.remove(el)
        kids=[k for k in p if k.tag!=W('pPr')]
        if nxt is not None and nxt.tag==W('p'):
            ppr=nxt.find(W('pPr'))
            for k in kids: nxt.insert(1 if ppr is not None else 0, k)
        p.getparent().remove(p)
    else:
        par.remove(el)
for tag in ('ins',):
    for el in list(body.iter(W(tag))):
        par=el.getparent()
        if par.tag in (W('rPr'), W('trPr')): par.remove(el); continue
        i=par.index(el)
        for k in list(el): par.insert(i,k); i+=1
        par.remove(el)
for el in list(body.iter(W('pPrChange'))): el.getparent().remove(el)
# записку могли зберегти в LibreOffice — повернути Word-ідентифікатори стилів, на які спираються інші скрипти
from wv_common import normalize_style_ids
ren = normalize_style_ids(d)
if ren: print("стилі (LibreOffice → Word):", ", ".join(ren))
d.save(sys.argv[2])

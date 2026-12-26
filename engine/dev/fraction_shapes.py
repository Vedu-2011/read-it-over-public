"""Dev only (fh2 job 230): the hand-made proof. Every way tried to tag the five fractions of New York's Question 16.

  python engine/dev/fraction_shapes.py OUT_DIR     writes OUT_DIR/<shape>.pdf, then read them with ax_tree.swift and ax_tree.mjs
"""
import sys

import pikepdf
from pikepdf import Name, Dictionary, Array, String, Operator, ContentStreamInstruction as I
from pathlib import Path
D=Path(sys.argv[1]); D.mkdir(parents=True, exist_ok=True); SRC='web/public/samples/baked/ny2023-grade3-page9-fixed.pdf'
WORDS=[("four fourths",4,4),("two over one",2,1),("two halves",2,2),("four over one",4,1),("four halves",4,2)]
def formulas(pdf):
    r=[]
    def w(e):
        if isinstance(e,Array): [w(x) for x in e]
        elif isinstance(e,Dictionary):
            if e.get('/S')=='/Formula': r.append(e)
            elif '/K' in e: w(e.K)
    w(pdf.Root.StructTreeRoot.K); return r
def op(s,*a): return I(list(a),Operator(s))
def build(name, shape, mathml=True, af='AF'):
    pdf=pikepdf.open(SRC); page=pdf.pages[0]; ops=list(pikepdf.parse_content_stream(page))
    fs=formulas(pdf)
    par=pdf.Root.StructTreeRoot.ParentTree.Nums
    parents=[par[i] for i in range(1,len(par),2) if int(par[i-1])==int(page.obj.StructParents)][0]
    for f,(w,a,b) in zip(fs,WORDS):
        ids=[int(k) for k in f.K]
        st=[next(i for i,o in enumerate(ops) if str(o.operator)=='BDC' and isinstance(o.operands[1],Dictionary) and o.operands[1].get('/MCID')==m) for m in ids]
        en=[next(i for i in range(s,len(ops)) if str(ops[i].operator)=='EMC') for s in st]
        shape(ops,f,ids,st,en,parents,w)
        if mathml:
            x=f'<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac><mn>{a}</mn><mn>{b}</mn></mfrac></math>'.encode()
            s=pdf.make_stream(x); s.Type=Name.EmbeddedFile; s.Subtype=Name('/application/mathml+xml'); s.Params=Dictionary(Size=len(x))
            fsx=pdf.make_indirect(Dictionary(Type=Name.Filespec,F=String('formula.mml'),UF=String('formula.mml'),AFRelationship=Name.Supplement,EF=Dictionary(F=s,UF=s)))
            f.AF=Array([fsx])
    page.Contents=pdf.make_stream(pikepdf.unparse_content_stream([o for o in ops if o is not None])); pdf.save(D/f'{name}.pdf')
def region(ops,st,en):
    a=st[0]
    while str(ops[a].operator)!='q': a-=1
    return a,en[-1]
def outer(props=None,inner=None,whole=None):
    def s(ops,f,ids,st,en,parents,w):
        a,b=region(ops,st,en)
        d=Dictionary(MCID=ids[0]); 
        if props: d.update(props(w)) if False else [d.__setitem__(k,v) for k,v in props(w).items()]
        for n,(x,y) in enumerate(zip(st,en)):
            if inner and inner(n) is not None: ops[x]=inner(n)
            else: ops[x]=_Pair(); ops[y]=_Pair()

        ops[a]=_Pair(op('BDC',Name.Formula,d),*([op('BDC',Name.Span,Dictionary(ActualText=String(whole(w))))] if whole else []),ops[a]); 
        ops[b]=_Pair(*(ops[b].x if isinstance(ops[b],_Pair) else [ops[b]]),*([op("EMC")]*(2 if whole else 1)))
        f.K=ids[0]
        for m in ids[1:]: parents[m]=None
    return s
class _Pair:
    def __init__(s,*x): s.x=x; s.operator='pair'
def own(keep, tag=Name.Artifact, struct_k='one'):
    def s(ops,f,ids,st,en,parents,w):
        for n,m in enumerate(ids):
            if n!=keep: ops[st[n]]=op('BMC',tag); parents[m]=None
        f.K=ids[keep]
    return s
_un=pikepdf.unparse_content_stream
def flat(l):
    for o in l:
        if isinstance(o,_Pair): yield from o.x
        elif o is not None: yield o
pikepdf.unparse_content_stream=lambda l:_un(list(flat(l)))
def same(ops,f,ids,st,en,parents,w): pass
AT=lambda w:{'/ActualText':String(w)}
art=op('BMC',Name.Artifact); span=op('BMC',Name.Span)
FR={w:f'{a}/{b}' for w,a,b in WORDS}
V={
 'E-whole-words':(outer(whole=lambda w:w),True),'E-whole-slash':(outer(whole=lambda w:FR[w]),True),'E-whole-empty':(outer(whole=lambda w:''),True),
 'E-top-words':(outer(inner=lambda n: op('BDC',Name.Span,Dictionary(ActualText=String('x'))) if n==0 else None),True),
 'now':(same,False),'now-ml':(same,True),
 'A-outer':(outer(),True),
 'B-top':(own(0),True),'B-bottom':(own(1),True),'B-bar':(own(2),True),
 'D-actual':(outer(AT),True),
 'D-inner-art-top':(outer(inner=lambda n: art if n==0 else None),True),
 'D-inner-art-digits':(outer(inner=lambda n: art if n<2 else None),True),
 'D-inner-actual-top':(outer(inner=lambda n: op('BDC',Name.Span,Dictionary(ActualText=String('')) ) if n==0 else None),True),
 'D-inner-actual-each':(outer(inner=lambda n: op('BDC',Name.Span,Dictionary(ActualText=String('')) ) if n<2 else None),True),
}
for n,(s,m) in V.items(): build(n,s,m); print(n)

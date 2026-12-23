"""Second counting route, written apart from measure.py, with pikepdf. Prints numbers only."""
import sys, json, pikepdf, re
from pikepdf import Name, Dictionary, Array
def words(v):
    try: t=str(v).replace('\x00','').strip()
    except Exception: return False
    return bool(re.search(r'[^\W_]',t)) and not re.fullmatch(r'\S+\.(png|jpe?g|gif|eps|wmf|emf|tiff?|ai|svg|pdf|bmp|indd)',t,re.I) and t.lower() not in ('image','picture','equation','formula','figure','graphic','math','photo','object','untitled','null')
pdf=pikepdf.open(sys.argv[1]); o=dict(pages=len(pdf.pages),tagged=False,formula_tags=0,formula_with_words=0,figure_tags=0,figures_with_alt=0,pages_no_text=0,structure_tags=0)
root=pdf.Root.get('/StructTreeRoot'); rm={}
if root is not None:
    rm={k:str(v) for k,v in (root.get('/RoleMap') or {}).items()} if '/RoleMap' in root else {}
def role(s):
    n=0
    while s in rm and s not in ('/Formula','/Figure') and n<20: s=rm[s]; n+=1
    return s
# every object in the file, not a walk down the tree: structure elements are dictionaries with /S and /P whose /S is a tag name
reach=set()
def walk(k):
    st=[k]
    while st:
        x=st.pop()
        if isinstance(x,Array): st.extend(list(x)); continue
        if not isinstance(x,Dictionary) or '/S' not in x: continue
        if x.is_indirect:
            if x.objgen in reach: continue
            reach.add(x.objgen)
        o['structure_tags']+=1; s=role(str(x.S)); w=words(x.get('/Alt','')) or words(x.get('/ActualText',''))
        if s=='/Formula': o['formula_tags']+=1; o['formula_with_words']+=w
        if s=='/Figure': o['figure_tags']+=1; o['figures_with_alt']+=w
        if '/K' in x: st.append(x.K)
if root is not None and '/K' in root: walk(root.K)
o['tagged']=o['structure_tags']>0
def shows(obj,res,seen,d=0):
    try: ins=pikepdf.parse_content_stream(obj)
    except Exception as e: return None
    for i in ins:
        op=str(i.operator)
        if op in ('Tj','TJ',"'",'"'):
            for a in i.operands:
                for y in (a if isinstance(a,Array) else [a]):
                    if isinstance(y,pikepdf.String) and len(bytes(y)): return True
        if op=='Do' and d<12 and res is not None and '/XObject' in res:
            f=res.XObject.get(str(i.operands[0]))
            if f is not None and f.get('/Subtype')==Name.Form and f.objgen not in seen:
                seen.add(f.objgen)
                if shows(f,f.get('/Resources',res),seen,d+1): return True
    return False
for p in pdf.pages:
    o['pages_no_text']+= not shows(p.obj if False else p,p.obj.get('/Resources') or p.resources,set())
print(json.dumps(o))

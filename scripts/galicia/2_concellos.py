import duckdb,json,re,unicodedata
from shapely import wkb,coverage_simplify,clip_by_rect,make_valid
from shapely.ops import unary_union,linemerge
from shapely.geometry import mapping,box
c=duckdb.connect();q=lambda s:c.execute(s).fetchall()
s=open('i.html',encoding='utf-8').read()
C=re.search(r"const CONC='([^']+)'",s).group(1).split('|')
N=lambda x:re.sub('[^a-z]','',unicodedata.normalize('NFD',x.lower()).encode('ascii','ignore').decode())
L=[(n,make_valid(wkb.loads(bytes(g)).simplify(1e-4))) for n,g in q("select n,g from 'div.parquet' where region='ES-GA' and subtype='locality'")]
from shapely import prepare
E=[g.buffer(1e-3) for _,g in L];[prepare(e) for e in E]
inside=lambda i:[j for j,(m,h) in enumerate(L) if j!=i and h.area<L[i][1].area*.98 and E[i].contains(h.representative_point())]
com={i:v for i in range(len(L)) if len(v:=inside(i))>=2}
R={}
for i,(n,g) in enumerate(L):
    if i not in com:R[N(n)]=g
poly=lambda g:unary_union([p for p in (g.geoms if hasattr(g,'geoms') else [g]) if p.geom_type=='Polygon' and p.area>max(2e-6,g.area*.004)])
miss=[x for x in C if N(x) not in R];used=[];print('sin poligono directo',len(miss),miss)
# el resto de cada comarca es el concello que falta
rest={}
for i,v in com.items():
    g=poly(L[i][1].difference(unary_union([L[j][1] for j in v if j not in com]).buffer(2e-4)).buffer(2e-4))
    if not g.is_empty and g.area>5e-4:rest[L[i][0]]=g
print({k:round(v.area*1e3,1) for k,v in rest.items()})
P={N(n):None for n in C}
for x in list(miss):
    k=N(x);h=next((r for r in rest if N(r)==k),None)
    if h:R[k]=rest.pop(h);miss.remove(x)
pts={}
for n,g in q("select n,g from 'pl.parquet' where subtype='locality' order by population desc nulls last"):
    pts.setdefault(N(n or ''),wkb.loads(bytes(g)))
print('faltan',miss,'sobran',{k:pts and [x for x in miss if N(x) in pts and v.contains(pts[N(x)])] for k,v in rest.items()}, 'extra',[k for k in R if k not in P][:20])
import pickle;pickle.dump((C,R,rest,miss),open('r.pkl','wb'))

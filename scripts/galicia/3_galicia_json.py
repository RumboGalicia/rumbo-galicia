import pickle,json,duckdb,os,re,unicodedata
from shapely import wkb,coverage_simplify,make_valid
from shapely.ops import unary_union,linemerge
from shapely.geometry import mapping,box,shape
c=duckdb.connect();q=lambda s:c.execute(s).fetchall()
C,R,rest,miss=pickle.load(open('r.pkl','rb'))
N=lambda x:re.sub('[^a-z]','',unicodedata.normalize('NFD',x.lower()).encode('ascii','ignore').decode())
AL={'A Pastoriza':'pastoriza','Alfoz':'alfozdocastrodouro','Campo Lameiro':'ocampolameiro','Cangas':'cangasdemorrazo','Castro Caldelas':'ocastrodecaldelas','Porto do Son':'oportodoson','Ribeira de Piquín':'aribeiradepiquin','Riós':'orios'}
CO={'Caldas de Reis':'Caldas','Santiago de Compostela':'Santiago','Viana do Bolo':'Viana'}
names=[];gs=[]
clean=lambda g:unary_union([p for p in (g.geoms if hasattr(g,'geoms') else [g]) if p.geom_type=='Polygon' and p.area>4e-6]).buffer(0)
for n in C:
    g=rest[CO[n]] if n in CO else R[AL.get(n,N(n))]
    names.append(n);gs.append(g)
# sin solapes ni huecos: se recorta cada uno con los anteriores (de menor a mayor)
o=sorted(range(len(gs)),key=lambda i:gs[i].area);acc=None;out={}
from shapely.strtree import STRtree
T=STRtree(gs);done=set()
for i in o:
    nb=[j for j in T.query(gs[i]) if j in done]
    out[i]=clean(gs[i].difference(unary_union([out[j] for j in nb]))) if nb else clean(gs[i]);done.add(i)
B=(-9.6,41.5,-6.3,44.1)
ext=unary_union([make_valid(wkb.loads(bytes(g)).simplify(1e-3)) for (g,) in q("select g from 'div.parquet' where subtype='region' and (country='PT' or region<>'ES-GA')")])
gal=unary_union([make_valid(wkb.loads(bytes(g)).simplify(2e-4)) for (g,) in q("select g from 'div.parquet' where subtype='region' and region='ES-GA'")])
print('regiones',gal.area,sum(g.area for g in out.values()))
r=lambda o,d=4:round(o,d) if isinstance(o,float) else [r(x,d) for x in o] if isinstance(o,(list,tuple)) else o
F=[]
def add(g,**p):
    if g.is_empty:return
    m=mapping(g);F.append({'type':'Feature','properties':p,'geometry':{'type':m['type'],'coordinates':r(m['coordinates'])}})
add(ext.intersection(box(-12,40.6,-4.4,45)).simplify(.004),l='x')
add(clean(gal.simplify(.0011)),l='gal')
for i,n in enumerate(names):
    g=out[i].simplify(.0016);add(g,l='c',n=n)
for k,cl,tol,ml in (('m',"'motorway','trunk'",.0007,.01),('p',"'primary'",.0009,.02)):
    L=[wkb.loads(bytes(g)) for (g,) in q(f"select g from 'rd.parquet' where class in({cl})")]
    m=linemerge(unary_union([x.simplify(1e-4) for x in L]))
    ls=[x.simplify(tol) for x in m.geoms if x.length>ml and x.intersects(gal)]
    from shapely.geometry import MultiLineString
    add(MultiLineString(ls),l='rd',k=k);print(k,len(ls))
W=[make_valid(wkb.loads(bytes(g))) for (g,) in q("select g from 'wa.parquet'")]
W=[clean(x.simplify(.0006)) for x in W if x.geom_type in('Polygon','MultiPolygon') and x.area>8e-6 and x.intersects(gal)]
add(unary_union(W),l='w');print('agua',len(W))
# un punto con el nombre de cada concello, por población
pop={}
for n,p,g in q("select n,population,g from 'pl.parquet' where subtype='locality' order by population desc nulls last"):pop.setdefault(N(n or ''),[]).append((p or 0,wkb.loads(bytes(g))))
for i,n in enumerate(names):
    big=out[i].buffer(.002);h=[x for x in pop.get(N(n),[])+pop.get(N(n.split(' de ')[0]),[]) if big.contains(x[1])]
    p,g=h[0] if h else (0,out[i].representative_point())
    add(g,l='pc',n=n,p=int(p))
json.dump({'type':'FeatureCollection','attribution':'© OpenStreetMap contributors (ODbL), Overture Maps Foundation','features':F},open('galicia.json','w'),ensure_ascii=False,separators=(',',':'))
by={}
for f in F:by[f['properties']['l']]=by.get(f['properties']['l'],0)+len(json.dumps(f))
print(os.path.getsize('galicia.json')/1e6,by);print(sorted([(f['properties']['p'],f['properties']['n']) for f in F if f['properties']['l']=='pc'],reverse=True)[:22],sum(f['properties']['l']=='pc' and not f['properties']['p'] for f in F))

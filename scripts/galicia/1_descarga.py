import duckdb,sys,time
R='2026-11-18.0';t0=time.time();q=sys.argv[1]
c=duckdb.connect();import os,glob,importlib.util
for k in list(os.environ):
    if k.startswith('AWS_'): del os.environ[k]
for n in('httpfs','spatial'):
    p=glob.glob(os.path.join(os.path.dirname(importlib.util.find_spec(f'duckdb_extension_{n}').origin),'extensions','*',f'{n}.duckdb_extension'))[0];c.execute(f"load '{p}'")
c.execute("CREATE SECRET (TYPE s3, KEY_ID '', SECRET '', REGION 'us-west-2')")
B="bbox.xmax>-9.6 and bbox.xmin<-6.3 and bbox.ymax>41.5 and bbox.ymin<44.1"
S={'div':("divisions/type=division_area","subtype,class,names.primary n,country,region,ST_AsWKB(geometry) g",f"{B} and country in('ES','PT') and class='land'"),
'pl':("divisions/type=division","subtype,class,names.primary n,population,region,ST_AsWKB(geometry) g",f"{B} and country='ES' and region='ES-GA' and subtype in('locality','county','localadmin')"),
'rd':("transportation/type=segment","class,ST_AsWKB(geometry) g",f"{B} and subtype='road' and class in('motorway','trunk','primary')"),
'wa':("base/type=water","subtype,class,names.primary n,ST_AsWKB(geometry) g",f"{B} and (subtype in('river','reservoir','lake')) and (bbox.xmax-bbox.xmin>0.012 or bbox.ymax-bbox.ymin>0.012)")}
p,sel,w=S[q]
c.execute(f"copy (select {sel} from read_parquet('s3://overturemaps-us-west-2/release/{R}/theme={p}/*.parquet',hive_partitioning=0) where {w}) to '/tmp/gal/{q}.parquet'")
print(q,c.execute(f"select count(*) from '/tmp/gal/{q}.parquet'").fetchone(),round(time.time()-t0))

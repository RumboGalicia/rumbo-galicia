#!/usr/bin/env python3
"""Genera www/mapa-offline.json: plano ligero de Pontevedra, Vilagarcía, Vilanova y A Illa para usar sin conexión.

Datos: Overture Maps (temas transportation, base, buildings y divisions), que en estas
capas procede de OpenStreetMap (ODbL). Atribución obligatoria: © OpenStreetMap, Overture Maps.

Uso:
  pip install duckdb==2.0.0 duckdb-extension-httpfs==2.0.0 duckdb-extension-spatial==2.0.0 shapely
  python3 scripts/build_mapa.py                # descarga y genera
  python3 scripts/build_mapa.py --cache /tmp/m # guarda/reutiliza la descarga en esa carpeta
"""
import argparse, json, os, sys
from collections import defaultdict
from shapely.geometry import shape, mapping
from shapely.ops import linemerge, unary_union
from shapely import clip_by_rect

RELEASE = '2026-11-18.0'
ZONAS = {   # caja (oeste, sur, este, norte) y centro urbano, donde se dibujan también los edificios medianos
    'pontevedra': ((-8.75, 42.38, -8.55, 42.48), (-8.665, 42.41, -8.615, 42.445)),
    'vilagarcia': ((-8.82, 42.55, -8.71, 42.65), (-8.785, 42.585, -8.745, 42.622)),
    'arousa': ((-8.89, 42.53, -8.82, 42.59), (-8.875, 42.555, -8.86, 42.568)),   # Vilanova y A Illa (la caja de Vilagarcía sigue hacia el este)
}
W, S, E, N = ZONAS['pontevedra'][0]
CENTRO = ZONAS['pontevedra'][1]
OUT = os.path.join(os.path.dirname(__file__), '..', 'www', 'mapa-offline.json')

def download(cache):
    import duckdb, glob, importlib.util
    for k in list(os.environ):
        if k.startswith('AWS_'): del os.environ[k]          # el cubo de Overture es público
    c = duckdb.connect()
    for n in ('httpfs', 'spatial'):
        try: c.sql(f'INSTALL {n}; LOAD {n}')
        except Exception:
            spec = importlib.util.find_spec(f'duckdb_extension_{n}')
            p = glob.glob(os.path.join(os.path.dirname(spec.origin), 'extensions', '*', f'{n}.duckdb_extension'))[0]
            c.sql(f"LOAD '{p}'")
    c.sql("CREATE SECRET (TYPE s3, KEY_ID '', SECRET '', REGION 'us-west-2')")
    R = f's3://overturemaps-us-west-2/release/{RELEASE}'
    B = f'bbox.xmin<{E} and bbox.xmax>{W} and bbox.ymin<{N} and bbox.ymax>{S}'
    src = {'roads': 'transportation/type=segment', 'water': 'base/type=water', 'land': 'base/type=land',
           'landuse': 'base/type=land_use', 'buildings': 'buildings/type=building', 'places': 'divisions/type=division'}
    for k, path in src.items():
        f = os.path.join(cache, f'raw_{k}.jsonl')
        if os.path.exists(f): continue
        rows = c.sql(f"select subtype, class, names.primary, ST_AsGeoJSON(geometry) from read_parquet('{R}/theme={path}/*.parquet') where {B}").fetchall()
        with open(f, 'w') as o:
            for r in rows: o.write(json.dumps([r[0], r[1], r[2], json.loads(r[3])]) + '\n')
        print(k, len(rows), file=sys.stderr)

def rows(cache, k):
    for l in open(os.path.join(cache, f'raw_{k}.jsonl')):
        s, c, n, g = json.loads(l)
        yield s, c, n, shape(g)

def rnd(o, d=5):
    if isinstance(o, float): return round(o, d)
    if isinstance(o, (list, tuple)): return [rnd(x, d) for x in o]
    return o

feats = []
def add(geom, tol, **p):
    if geom.is_empty: return
    geom = clip_by_rect(geom, W, S, E, N)
    if geom.is_empty: return
    geom = geom.simplify(tol, preserve_topology=True)
    if geom.is_empty: return
    g = mapping(geom)
    if g['type'] == 'GeometryCollection': return
    feats.append({'type': 'Feature', 'properties': p, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}})

M = 1e-5   # ~1 m en latitud
def build(cache):
    # ría y ríos (polígonos) + arroyos (líneas)
    for s, c, n, g in rows(cache, 'water'):
        if g.geom_type in ('Polygon', 'MultiPolygon') and c != 'swimming_pool' and s != 'physical':
            add(g, 2*M, l='w')
        elif g.geom_type in ('LineString', 'MultiLineString') and s in ('river', 'canal', 'stream'):
            add(g, 3*M, l='wl', k=('r' if s == 'river' else 's'))
    # zonas verdes: parques y jardines (ciudad), bosques (afueras), playas
    green_lu = {'park', 'garden', 'village_green', 'recreation_ground', 'grass', 'cemetery', 'grave_yard', 'nature_reserve', 'pitch'}
    for s, c, n, g in rows(cache, 'landuse'):
        if g.geom_type in ('Polygon', 'MultiPolygon') and c in green_lu and g.area > 2e-8:
            add(g, 2*M, l='g', k=('p' if c in ('park', 'garden', 'village_green', 'nature_reserve') else 'o'))
        elif c in ('pedestrian', 'plaza') and g.geom_type in ('Polygon', 'MultiPolygon'):
            add(g, 1*M, l='pz')
    for s, c, n, g in rows(cache, 'land'):
        if g.geom_type in ('Polygon', 'MultiPolygon'):
            if s == 'forest' and g.area > 5e-7: add(g, 6*M, l='g', k='f')
            elif s == 'sand': add(g, 3*M, l='g', k='b')
    # edificios: en el centro todos los medianos; fuera, solo los grandes
    for s, c, n, g in rows(cache, 'buildings'):
        if g.geom_type not in ('Polygon', 'MultiPolygon'): continue
        a = g.area * 111320 * 82200            # m² aproximados a 42.4° N
        cx, cy = g.centroid.x, g.centroid.y
        centro = CENTRO[0] < cx < CENTRO[2] and CENTRO[1] < cy < CENTRO[3]
        if a > 2500 or (centro and a > 120):
            add(g, 1.5*M, l='b')
    # calles: se unen los tramos con el mismo nombre y tipo para que las etiquetas salgan bien
    cls = {'motorway': 'm', 'trunk': 'm', 'primary': 'p', 'secondary': 's', 'tertiary': 't',
           'residential': 'r', 'unclassified': 'r', 'living_street': 'r', 'unknown': 'r', 'service': 'v',
           'pedestrian': 'pe', 'footway': 'f', 'path': 'f', 'steps': 'f', 'cycleway': 'f'}
    groups = defaultdict(list)
    for s, c, n, g in rows(cache, 'roads'):
        if s == 'rail': groups[('rail', None)].append(g); continue
        k = cls.get(c)
        if k: groups[(k, n)].append(g)
    tol = {'m': 6*M, 'p': 4*M, 's': 4*M, 't': 4*M, 'r': 3*M, 'v': 3*M, 'f': 3*M, 'pe': 2*M, 'rail': 6*M}
    for (k, n), gs in groups.items():
        merged = linemerge(unary_union(gs)) if len(gs) > 1 else gs[0]
        if k == 'rail': add(merged, tol[k], l='rw'); continue
        p = {'l': 'rd', 'k': k}
        if n: p['n'] = n
        add(merged, tol[k], **p)
    # nombres de barrios y parroquias (pocos)
    for s, c, n, g in rows(cache, 'places'):
        if n and s in ('macrohood', 'neighborhood') or (s == 'locality' and c in ('city', 'town', 'village')):
            add(g, 0, l='pl', k=('c' if c == 'city' else 't' if c in ('town', 'village') or s == 'macrohood' else 'n'), n=n)
def save():
    order = {'w': 0, 'g': 1, 'pz': 2, 'wl': 3, 'b': 4, 'rw': 5, 'rd': 6, 'pl': 7}
    feats.sort(key=lambda f: order[f['properties']['l']])
    out = {'type': 'FeatureCollection',
           'attribution': '© OpenStreetMap contributors (ODbL), Overture Maps Foundation',
           'release': RELEASE, 'bbox': [min(z[0][0] for z in ZONAS.values()), min(z[0][1] for z in ZONAS.values()), max(z[0][2] for z in ZONAS.values()), max(z[0][3] for z in ZONAS.values())], 'features': feats}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{OUT}: {len(feats)} elementos, {os.path.getsize(OUT)/1e6:.2f} MB', file=sys.stderr)

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache', default=None)
    a = ap.parse_args()
    cache = a.cache or os.path.join(os.path.dirname(OUT), '..', '.mapa-cache')
    for z, (caja, centro) in ZONAS.items():
        W, S, E, N = caja; CENTRO = centro
        d = os.path.join(cache, z); os.makedirs(d, exist_ok=True)
        download(d); build(d)
    save()

#!/usr/bin/env python3
"""Genera www/pontevedra.json a partir del GTFS de la Xunta (feed mdb-2821 / NAP 1584).
Uso: python3 scripts/build_data.py ruta/al/feed.zip [zona|--todas]
Zonas en scripts/zonas.json (por defecto: pontevedra). --todas genera todas las zonas activas."""
import csv, io, json, re, sys, zipfile, datetime, collections, colorsys

import os
HERE = os.path.dirname(os.path.abspath(__file__))
ZONAS = {k: v for k, v in json.load(open(os.path.join(HERE, 'zonas.json'), encoding='utf-8')).items() if not k.startswith('_')}
arg = sys.argv[2] if len(sys.argv) > 2 else 'pontevedra'
if arg == '--todas':
    import subprocess
    for z, cfg in ZONAS.items():
        if cfg.get('activa'): subprocess.run([sys.executable, '-I', __file__, sys.argv[1], z], check=True)
    sys.exit(0)
ZONA = ZONAS[arg]
zf = zipfile.ZipFile(sys.argv[1])
R = lambda f: csv.DictReader(io.TextIOWrapper(zf.open(f), encoding='utf-8-sig'))

EXT = {}      # route_id -> concellos permitidos en las líneas de un concello con 'extension'
CLIP = None   # concellos permitidos cuando se recortan líneas que salen de la zona
if ZONA.get('prefijos'):
    routes = {r['route_id']: r for r in R('routes.txt') if r['route_short_name'].startswith(tuple(ZONA['prefijos']))}
    if ZONA.get('cercanias'):   # líneas que unen la zona base con concellos cercanos, recortadas a ese tramo
        base, near = set(ZONA['base']), set(ZONA['cercanias'])
        CLIP = base | near
        zof = {s['stop_id']: s['zone_id'][:5] for s in R('stops.txt')}
        t2r = {t['trip_id']: t['route_id'] for t in R('trips.txt')}
        rz = collections.defaultdict(set)
        for r in R('stop_times.txt'): rz[t2r[r['trip_id']]].add(zof.get(r['stop_id']))
        for r in R('routes.txt'):
            if r['route_id'] in routes: continue
            z = rz[r['route_id']]
            for c, vec in ZONA.get('extension', {}).items():   # todas las líneas de ese concello, hasta los concellos vecinos
                if c in z: routes[r['route_id']] = r; EXT[r['route_id']] = EXT.get(r['route_id'], CLIP) | {c} | set(vec)
            if z & base and z & near: routes[r['route_id']] = r
else:   # por concellos: líneas con alguna parada en la zona
    zstops = {s['stop_id'] for s in R('stops.txt') if s['zone_id'][:5] in set(ZONA['concellos'])}
    t2r = {t['trip_id']: t['route_id'] for t in R('trips.txt')}
    hit = {t2r[r['trip_id']] for r in R('stop_times.txt') if r['stop_id'] in zstops}
    routes = {r['route_id']: r for r in R('routes.txt') if r['route_id'] in hit}
trips = {t['trip_id']: t for t in R('trips.txt') if t['route_id'] in routes}
st = collections.defaultdict(list)
for row in R('stop_times.txt'):
    if row['trip_id'] in trips: st[row['trip_id']].append(row)
CUT = {}   # trip_id -> (parada inicial, parada final) del tramo recortado
if CLIP:
    for tid in list(st):
        if routes[trips[tid]['route_id']]['route_short_name'].startswith(tuple(ZONA['prefijos'])): continue
        rows = sorted(st[tid], key=lambda r: int(r['stop_sequence']))
        ok = [i for i, r in enumerate(rows) if zof.get(r['stop_id']) in EXT.get(trips[tid]['route_id'], CLIP)]
        if len(ok) < 2: del st[tid]; continue
        rows = rows[ok[0]:ok[-1] + 1]; st[tid] = rows
        CUT[tid] = (rows[0]['stop_id'], rows[-1]['stop_id'])
    trips = {k: v for k, v in trips.items() if k in st}
used = {r['stop_id'] for v in st.values() for r in v}
stops = {s['stop_id']: s for s in R('stops.txt') if s['stop_id'] in used}
services = {t['service_id'] for t in trips.values()}
days = ['monday','tuesday','wednesday','thursday','friday','saturday','sunday']
pd = lambda s: datetime.date(int(s[:4]), int(s[4:6]), int(s[6:]))
svc = {}
for c in R('calendar.txt'):
    if c['service_id'] not in services: continue
    d, e, out = pd(c['start_date']), pd(c['end_date']), []
    while d <= e:
        if c[days[d.weekday()]] == '1': out.append(int(d.strftime('%Y%m%d')))
        d += datetime.timedelta(1)
    svc[c['service_id']] = out
if 'calendar_dates.txt' in zf.namelist():
    for c in R('calendar_dates.txt'):
        if c['service_id'] not in services: continue
        l = svc.setdefault(c['service_id'], []); d = int(c['date'])
        if c['exception_type'] == '1' and d not in l: l.append(d)
        if c['exception_type'] == '2' and d in l: l.remove(d)
shape_ids = {t['shape_id'] for t in trips.values()}
shp = collections.defaultdict(list)
for row in R('shapes.txt'):
    if row['shape_id'] in shape_ids:
        shp[row['shape_id']].append((int(row['shape_pt_sequence']), float(row['shape_pt_lat']), float(row['shape_pt_lon'])))

def hm(t): h, m, _ = map(int, t.split(':')); return h * 60 + m
def rdp(pts, eps):
    if len(pts) < 3: return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]; dx, dy = x2 - x1, y2 - y1; L = (dx*dx + dy*dy) ** .5
    dmax, ix = 0, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i]
        # recorridos circulares (inicio = fin): se usa la distancia al punto inicial para no colapsarlos
        d = abs(dy*x - dx*y + x2*y1 - y2*x1) / L if L > 1e-9 else ((x-x1)**2 + (y-y1)**2) ** .5
        if d > dmax: dmax, ix = d, i
    return rdp(pts[:ix+1], eps)[:-1] + rdp(pts[ix:], eps) if dmax > eps else [pts[0], pts[-1]]

SMALL = {'de', 'do', 'da', 'dos', 'das', 'e'}
def limpia(n):
    n = re.sub(r'\s+', ' ', n.strip())
    if n != n.upper() or ' ' not in n and len(n) < 5: return n
    return ' '.join(w if '.' in w or w in ('IES', 'CEIP', 'CPI', 'CPR') else w.lower() if i and w.lower() in SMALL else re.sub(r'[^\W\d_]+', lambda m: m[0].capitalize(), w)
                    for i, w in enumerate(n.split(' ')))
EXTC = {}   # línea -> código del concello con 'extension' en el que para (si son varios, el primero de zonas.json); la app las agrupa
for tid, rows in st.items():
    if trips[tid]['route_id'] not in EXT: continue
    code, para = routes[trips[tid]['route_id']]['route_short_name'], {zof.get(r['stop_id']) for r in rows}
    c = next((c for c in ZONA['extension'] if c in para or c == EXTC.get(code)), None)
    if c: EXTC[code] = c
cnt = collections.Counter((routes[t['route_id']]['route_short_name'], routes[t['route_id']]['route_long_name']) for t in trips.values())
URB = {32: ('L1', '#B83A3A'), 33: ('L2', '#3557C0')}
lines = []
for c in sorted({k[0] for k in cnt}):
    name = re.sub(r'^[A-ZÑ]{2,4}:\s*', '', max((n, k[1]) for k, n in cnt.items() if k[0] == c)[1])
    name = '-'.join(limpia(x) if len(x.strip()) > 3 else x for x in name.split('-'))
    n = int(c[-3:]) if c[-3:].isdigit() else 0; lab = URB.get(n, (str(n),))[0] if c.startswith('XG628') else (str(n) if c.startswith(tuple(ZONA.get('prefijos', ['~']))) else c.replace('XG', ''))
    kind = 'urbana' if c.startswith('XG628') and n in URB else ('escolar' if re.search(r'\b(IES|CEIP|CPI|CPR|Colexio|Escola Naval)\b', name, re.I) else 'parroquial')
    lines.append(dict(code=c, label=lab, name=name, kind=kind, trips=sum(v for k, v in cnt.items() if k[0] == c)))
    if kind != 'urbana' and c in EXTC: lines[-1]['zona'] = EXTC[c]
oth = [l for l in lines if l['kind'] != 'urbana']
for l in lines:
    if l['kind'] == 'urbana': l['color'] = URB[int(l['code'][-3:])][1]
def lum(rgb):
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = map(f, rgb); return 0.2126*r + 0.7152*g + 0.0722*b
# el color de cada línea no cambia al añadir zonas: los ya publicados están en colores.json y los nuevos salen del código
FIJOS = json.load(open(os.path.join(HERE, 'colores.json'), encoding='utf-8'))
for l in oth:
    if l['code'] in FIJOS: l['color'] = FIJOS[l['code']]; continue
    n = int(re.sub(r'\D', '', l['code']) or 0)
    h, light = (n * 0.618034 + 0.08) % 1, (0.45 if l['kind'] == 'escolar' else 0.40)
    while True:   # oscurece hasta que el texto blanco tenga contraste >= 4.5 (WCAG AA)
        rgb = colorsys.hls_to_rgb(h, light, 0.48)
        if 1.05 / (lum(rgb) + 0.05) >= 4.5: break
        light -= 0.01
    l['color'] = '#%02X%02X%02X' % tuple(int(c*255) for c in rgb)
lidx = {l['code']: i for i, l in enumerate(lines)}
sids = sorted(stops); sidx = {s: i for i, s in enumerate(sids)}
# concello de cada parada y precios oficiales entre concellos (scripts/tarifas.json)
CN = {k: v for k, v in json.load(open(os.path.join(HERE, 'concellos.json'), encoding='utf-8')).items() if not k.startswith('_')}
TF = json.load(open(os.path.join(HERE, 'tarifas.json'), encoding='utf-8'))['precios'] if os.path.exists(os.path.join(HERE, 'tarifas.json')) else {}
conc = sorted({CN[stops[s]['zone_id'][:5]] for s in sids if stops[s]['zone_id'][:5] in CN}); cix = {n: i for i, n in enumerate(conc)}
cof = lambda s: cix.get(CN.get(stops[s]['zone_id'][:5]), -1)
# nombres: sin mayúsculas sostenidas, y con el concello detrás si el mismo nombre existe en dos sitios distintos
# (la app trata las paradas con el mismo nombre como un solo lugar)
NM = {s: limpia(stops[s]['stop_name']) for s in sids}
CORTO = {'Vilagarcía de Arousa': 'Vilagarcía', 'Vilanova de Arousa': 'Vilanova', 'Caldas de Reis': 'Caldas', 'A Illa de Arousa': 'A Illa', 'Santiago de Compostela': 'Santiago'}
groups = collections.defaultdict(list)
for s in sids: groups[NM[s].lower()].append(s)
def metros(a, b):
    a, b = stops[a], stops[b]; la, lo = float(a['stop_lat']), float(a['stop_lon'])
    return ((la - float(b['stop_lat'])) ** 2 + ((lo - float(b['stop_lon'])) * 0.74) ** 2) ** .5 * 111320
for g in groups.values():
    cs = []   # grupos de paradas a menos de 800 m entre sí
    for s in g:
        hit = [c for c in cs if any(metros(s, x) < 800 for x in c)]
        cs = [c for c in cs if c not in hit] + [sum(hit, [s])]
    if len(cs) < 2: continue
    for c in cs:
        z = collections.Counter(stops[s]['zone_id'][:5] for s in c).most_common(1)[0][0]
        if z in set(ZONA.get('base', [])) or z not in CN: continue   # la zona base conserva el nombre
        k = CORTO.get(CN[z], CN[z])
        if k.lower() not in NM[c[0]].lower():
            for s in c: NM[s] += ', ' + k
S = [[NM[s], round(float(stops[s]['stop_lat']), 5), round(float(stops[s]['stop_lon']), 5), stops[s]['stop_code'], cof(s)] for s in sids]
FARES = [[TF.get(f'{a}|{b}') for b in conc] for a in conc] if TF else []
dates = sorted({x for v in svc.values() for x in v}); didx = {d: i for i, d in enumerate(dates)}
svcids = sorted(svc); sv = {s: i for i, s in enumerate(svcids)}
SV = [''.join('1' if d in set(svc[s]) else '0' for d in dates) for s in svcids]   # una cifra por fecha
def near(pts, st_id):
    la, lo = float(stops[st_id]['stop_lat']), float(stops[st_id]['stop_lon'])
    return min(range(len(pts)), key=lambda i: (pts[i][0] - la) ** 2 + (pts[i][1] - lo) ** 2)
for tid, (a, b) in CUT.items():   # cada tramo recortado usa su trozo de recorrido
    sid = trips[tid]['shape_id']
    if sid not in shp: continue
    key = f"{sid}|{a}|{b}"
    if key not in shp:
        pts = [(p[1], p[2]) for p in sorted(shp[sid])]
        i, j = near(pts, a), near(pts, b)
        if j <= i: i, j = 0, len(pts) - 1
        shp[key] = [(k, x, y) for k, (x, y) in enumerate(pts[i:j + 1])]
    trips[tid] = dict(trips[tid], shape_id=key)
used_sh = {t['shape_id'] for t in trips.values()}
for k in list(shp):
    if k not in used_sh: del shp[k]
shids = sorted(shp); shx = {s: i for i, s in enumerate(shids)}
SH = [[[round(a, 5), round(b, 5)] for a, b in rdp([(p[1], p[2]) for p in sorted(shp[s])], 0.00004)] for s in shids]
pat, P, dl, DL, hs, H, T = {}, [], {}, [], {}, [], []
for tid, t in trips.items():
    rows = sorted(st[tid], key=lambda r: int(r['stop_sequence']))
    if len(rows) < 2 or t['service_id'] not in sv: continue
    seq = tuple(sidx[r['stop_id']] for r in rows)
    key = (lidx[routes[t['route_id']]['route_short_name']], int(t['direction_id'] or 0), shx.get(t['shape_id'], -1), seq)
    if key not in pat: pat[key] = len(P); P.append([key[0], key[1], key[2], list(seq)])
    tm = [hm(r['departure_time'] or r['arrival_time']) for r in rows]
    d = tuple(x - tm[0] for x in tm)
    if d not in dl: dl[d] = len(DL); DL.append(list(d))
    h = t['trip_headsign'].strip() or S[seq[-1]][0]; h = limpia(h)
    if h not in hs: hs[h] = len(H); H.append(h)
    T.append([pat[key], sv[t['service_id']], hs[h], tm[0], dl[d]])
T.sort(key=lambda x: (x[0], x[3]))
out = dict(generated=datetime.date.today().isoformat(), zone=arg, zoneName=ZONA['nombre'], dates=dates, lines=lines, stops=S, services=SV,
           shapes=SH, patterns=P, deltas=DL, headsigns=H, trips=T, concellos=conc, fares=FARES)
today = int(datetime.date.today().strftime('%Y%m%d'))
if len(lines) < 10 or len(T) < 1000 or dates[-1] < today:
    sys.exit(f'Datos sospechosos: {len(lines)} líneas, {len(T)} expediciones, última fecha {dates[-1]}. No se publican.')
json.dump(out, open(os.path.join(HERE, '..', 'www', arg + '.json'), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
print(f'{len(lines)} líneas, {len(S)} paradas, {len(T)} expediciones, fechas {dates[0]}–{dates[-1]}')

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

if ZONA.get('prefijos'):
    routes = {r['route_id']: r for r in R('routes.txt') if r['route_short_name'].startswith(tuple(ZONA['prefijos']))}
else:   # por concellos: líneas con alguna parada en la zona
    zstops = {s['stop_id'] for s in R('stops.txt') if s['zone_id'][:5] in set(ZONA['concellos'])}
    t2r = {t['trip_id']: t['route_id'] for t in R('trips.txt')}
    hit = {t2r[r['trip_id']] for r in R('stop_times.txt') if r['stop_id'] in zstops}
    routes = {r['route_id']: r for r in R('routes.txt') if r['route_id'] in hit}
trips = {t['trip_id']: t for t in R('trips.txt') if t['route_id'] in routes}
st = collections.defaultdict(list)
for row in R('stop_times.txt'):
    if row['trip_id'] in trips: st[row['trip_id']].append(row)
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

cnt = collections.Counter((routes[t['route_id']]['route_short_name'], routes[t['route_id']]['route_long_name']) for t in trips.values())
URB = {32: ('L1', '#B83A3A'), 33: ('L2', '#3557C0')}
lines = []
for c in sorted({k[0] for k in cnt}):
    name = re.sub(r'^[A-ZÑ]{2,4}:\s*', '', max((n, k[1]) for k, n in cnt.items() if k[0] == c)[1])
    n = int(c[-3:]) if c[-3:].isdigit() else 0; lab = URB.get(n, (str(n),))[0] if c.startswith('XG628') else (str(n) if c.startswith(tuple(ZONA.get('prefijos', ['~']))) else c.replace('XG', ''))
    kind = 'urbana' if c.startswith('XG628') and n in URB else ('escolar' if re.search(r'\b(IES|CEIP|Escola Naval)\b', name) else 'parroquial')
    lines.append(dict(code=c, label=lab, name=name, kind=kind, trips=sum(v for k, v in cnt.items() if k[0] == c)))
oth = [l for l in lines if l['kind'] != 'urbana']
for l in lines:
    if l['kind'] == 'urbana': l['color'] = URB[int(l['code'][-3:])][1]
def lum(rgb):
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = map(f, rgb); return 0.2126*r + 0.7152*g + 0.0722*b
for i, l in enumerate(oth):
    h, light = (i * 0.618034 + 0.08) % 1, (0.45 if l['kind'] == 'escolar' else 0.40)
    while True:   # oscurece hasta que el texto blanco tenga contraste >= 4.5 (WCAG AA)
        rgb = colorsys.hls_to_rgb(h, light, 0.48)
        if 1.05 / (lum(rgb) + 0.05) >= 4.5: break
        light -= 0.01
    l['color'] = '#%02X%02X%02X' % tuple(int(c*255) for c in rgb)
lidx = {l['code']: i for i, l in enumerate(lines)}
sids = sorted(stops); sidx = {s: i for i, s in enumerate(sids)}
S = [[stops[s]['stop_name'].strip(), round(float(stops[s]['stop_lat']), 5), round(float(stops[s]['stop_lon']), 5), stops[s]['stop_code']] for s in sids]
dates = sorted({x for v in svc.values() for x in v}); didx = {d: i for i, d in enumerate(dates)}
svcids = sorted(svc); sv = {s: i for i, s in enumerate(svcids)}
SV = [''.join('1' if d in set(svc[s]) else '0' for d in dates) for s in svcids]   # una cifra por fecha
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
    h = t['trip_headsign'].strip() or S[seq[-1]][0]
    if h not in hs: hs[h] = len(H); H.append(h)
    T.append([pat[key], sv[t['service_id']], hs[h], tm[0], dl[d]])
T.sort(key=lambda x: (x[0], x[3]))
out = dict(generated=datetime.date.today().isoformat(), zone=arg, zoneName=ZONA['nombre'], dates=dates, lines=lines, stops=S, services=SV,
           shapes=SH, patterns=P, deltas=DL, headsigns=H, trips=T)
today = int(datetime.date.today().strftime('%Y%m%d'))
if len(lines) < 10 or len(T) < 1000 or dates[-1] < today:
    sys.exit(f'Datos sospechosos: {len(lines)} líneas, {len(T)} expediciones, última fecha {dates[-1]}. No se publican.')
json.dump(out, open(os.path.join(HERE, '..', 'www', arg + '.json'), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
print(f'{len(lines)} líneas, {len(S)} paradas, {len(T)} expediciones, fechas {dates[0]}–{dates[-1]}')

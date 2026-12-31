#!/usr/bin/env python3
"""Cuenta los votos de «Pide tu zona» y escribe www/votos.json (clasificación pública).
Uso: python3 scripts/contar_votos.py respuestas.csv [AAAA-MM-DD]
El CSV son las respuestas del formulario de Google (Marca temporal, zona). Reglas:
- Cada móvil (código tras «#») cuenta una vez: vale su último voto.
- Los votos sin código solo cuentan si son anteriores a CORTE (el formulario de antes, con inicio de sesión).
- Más de MAX_MIN votos a la misma zona en el mismo minuto se descartan (rachas automáticas).
- Los días 1 y 15 se cierra la ronda: gana la zona con más votos hasta ese momento, si llega a MINIMO. Las demás conservan los suyos.
- «ronda» es el día en que se cierra la ronda abierta (AAAA-MM-DD).
Las zonas ya disponibles se leen de OZ_ON en www/index.html, para no repetir la lista."""
import collections, csv, datetime, json, os, re, sys, unicodedata

MINIMO, MAX_MIN = 25, 5
CORTE = datetime.datetime(2026, 12, 27, 0, 0)   # día en que salió la 3.18; desde entonces cada voto lleva código
WWW = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'www')
SALIDA = os.path.join(WWW, 'votos.json')

norm = lambda s: ' '.join(''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn').split())
html = open(os.path.join(WWW, 'index.html'), encoding='utf-8').read()
CONC = re.search(r"^const CONC='([^']+)'", html, re.M).group(1).split('|')
SERV = [norm(x) for x in re.findall(r"'([^']+)'", re.search(r"const OZ_ON=\[(.*?)\]", html).group(1))]
assert len(CONC) == 313 and SERV, 'No encuentro CONC u OZ_ON en index.html'
OFICIAL = {norm(c): c for c in CONC}
servida = lambda z: any(norm(z) == s or norm(z).startswith(s + ' de ') for s in SERV)


def lector(textos):
    """Google escribe la fecha según el idioma de la hoja. Se elige el formato que entiende todas las filas."""
    def lee(f, s):
        try: return datetime.datetime.strptime(s.strip(), f)
        except ValueError: return None
    for f in ('%d/%m/%Y %H:%M:%S', '%Y-%m-%d %H:%M:%S', '%m/%d/%Y %H:%M:%S', '%Y/%m/%d %H:%M:%S'):
        if all(lee(f, s) for s in textos): return lambda s: lee(f, s)
    sys.exit('No entiendo las fechas del CSV')


def contar(filas, antes_de=None):
    """[(zona, votos)] de mayor a menor. En empate va delante la que llegó antes a esa cifra."""
    ultimo, sueltos, minuto, fuera = {}, [], collections.Counter(), 0
    for k, (f, zona, cod) in enumerate(filas):
        if antes_de and f >= antes_de: continue
        if not cod:
            if f < CORTE: sueltos.append((f, zona))
            else: fuera += 1
            continue
        # el tope por minuto solo frena móviles nuevos: cambiar el voto no suma
        if cod not in ultimo:
            minuto[zona, f.replace(second=0)] += 1
            if minuto[zona, f.replace(second=0)] > MAX_MIN: fuera += 1; continue
        ultimo[cod] = (f, zona)
    n, t = collections.Counter(), {}
    for f, z in list(ultimo.values()) + sueltos: n[z] += 1; t[z] = max(t.get(z, f), f)
    return sorted(n.items(), key=lambda x: (-x[1], t[x[0]])), fuera


def cierre(d):
    """Primer cierre de ronda (día 1 o 15) posterior a d."""
    return d.replace(day=15) if d.day < 15 else (d.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)


def main():
    hoy = datetime.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else datetime.date.today()
    with open(sys.argv[1], encoding='utf-8-sig', newline='') as fh: crudas = list(csv.reader(fh))
    if not crudas or len(crudas[0]) < 2: sys.exit('El CSV no parece el de las respuestas del formulario')
    crudas = [x for x in crudas[1:] if len(x) > 1 and x[1].strip()]
    fecha, filas = lector([x[0] for x in crudas]), []
    for x in crudas:
        m = re.fullmatch(r'(.*?)(?:\s*#([0-9a-f]{12}))?', x[1].strip(), re.S)
        f, z = fecha(x[0]), OFICIAL.get(norm(m.group(1)))
        if not z: z = next((c for c in CONC if norm(c).startswith(norm(m.group(1)) + ' de ')), None) if len(m.group(1)) > 3 else None
        if z: filas.append((f, z, m.group(2)))
    filas.sort(key=lambda x: x[0])
    viejo = json.load(open(SALIDA, encoding='utf-8')) if os.path.exists(SALIDA) else {}
    if viejo.get('total', 0) > 2 * len(filas): sys.exit('Faltan más de la mitad de los votos: no se cambia la clasificación')
    gana, ronda = viejo.get('ganadoras', []), viejo.get('ronda') or cierre(hoy).isoformat()
    if len(ronda) == 7: ronda += '-15'   # antes las rondas eran de un mes entero («2027-01»)
    ronda = datetime.date.fromisoformat(ronda)
    while hoy >= ronda:   # normalmente una vuelta; más si el recuento estuvo parado
        cl, _ = contar(filas, datetime.datetime(ronda.year, ronda.month, ronda.day))
        libres = [(z, n) for z, n in cl if not servida(z) and z not in {g['zona'] for g in gana}]
        if libres and libres[0][1] >= MINIMO: gana = gana + [{'cierre': ronda.isoformat(), 'zona': libres[0][0], 'votos': libres[0][1]}]
        ronda = cierre(ronda)
    cl, fuera = contar(filas)
    zonas = [[z, n] for z, n in cl if not servida(z) and z not in {g['zona'] for g in gana}]
    nuevo = {'actualizado': hoy.isoformat(), 'ronda': ronda.isoformat(), 'minimo': MINIMO, 'total': sum(n for _, n in zonas), 'zonas': zonas, 'ganadoras': gana}
    # sin cambios no se toca el archivo, salvo una vez por semana: así GitHub no apaga las tareas por falta de actividad (60 días)
    igual = {k: v for k, v in viejo.items() if k != 'actualizado'} == {k: v for k, v in nuevo.items() if k != 'actualizado'}
    reciente = viejo.get('actualizado') and (hoy - datetime.date.fromisoformat(viejo['actualizado'])).days < 7
    if igual and reciente: print('Sin cambios'); return
    json.dump(nuevo, open(SALIDA, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f"{nuevo['total']} votos en {len(zonas)} zonas, {fuera} descartados. Primera: {zonas[0] if zonas else '—'}. Ganadoras: {gana}")


if __name__ == '__main__': main()

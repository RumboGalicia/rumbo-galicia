#!/usr/bin/env python3
"""Comprueba que la app está lista para enviar a las tiendas. Uso: python3 scripts/check_release.py"""
import json, re, datetime, pathlib, sys
root = pathlib.Path(__file__).resolve().parent.parent
html = (root/'www/index.html').read_text(encoding='utf-8'); priv = (root/'www/privacidad.html').read_text(encoding='utf-8')
cfg = json.loads((root/'capacitor.config.json').read_text(encoding='utf-8')); data = json.loads((root/'www/pontevedra.json').read_text(encoding='utf-8'))
today = int(datetime.date.today().strftime('%Y%m%d'))
checks = [
  ('Correo de contacto en privacidad.html', 'CORREO-DE-CONTACTO' not in priv),
  ('Correo de contacto en la app (CONTACT)', not re.search(r"const CONTACT='';", html)),
  ('Dirección de privacidad en la app (PRIVACY_URL)', not re.search(r"const PRIVACY_URL='';", html)),
  ('Dirección de horarios actualizados (meta bp-data)', 'name="bp-data" content=""' not in html),
  ('Horarios incluidos vigentes hoy', data['dates'][0] <= today <= data['dates'][-1]),
  ('Horarios incluidos con al menos 7 días por delante', data['dates'][-1] >= int((datetime.date.today()+datetime.timedelta(7)).strftime('%Y%m%d'))),
  ('Iconos generados en assets/', (root/'assets/icon-only.png').exists()),
]
bad = 0
for name, ok in checks:
    print(('  OK   ' if ok else '  FALTA') + '  ' + name); bad += not ok
print('\nLista para publicar.' if not bad else f'\nQuedan {bad} puntos pendientes.'); sys.exit(1 if bad else 0)

# Traspaso del proyecto: app de autobuses de Pontevedra (v3.13.0)

## Qué es
App de horarios de autobús de Pontevedra (español y gallego) para publicar en Play Store y App Store.
Un solo archivo `www/index.html` (JavaScript sin framework) empaquetado con Capacitor 7.
Datos: GTFS de la Xunta de Galicia convertido a `www/pontevedra.json` con `scripts/build_data.py`.
Solo horarios programados: no hay tiempo real. Primero solo Pontevedra; Caldas y Barro desde la 3.14 y Vilagarcía desde la 3.17, Vilanova y A Illa desde la 3.18; después Sanxenxo y Cambados (preparadas en `scripts/zonas.json`, inactivas).
Contacto: rumbogalicia@outlook.com. Nombre definitivo: "Rumbo Galicia" (constante `APP`). Eslogan: "Pon rumbo sin preocupaciones".

## Estado
Hecho: pestañas Inicio · Rutas · Mapa · Explorar, buscador "¿A dónde vas?", Rutas origen/destino/día/hora, transbordos (1 cambio), "Salir ahora", sitios habituales, favoritos y avisos 5 min antes, compartir viaje, aviso de bajada (app abierta), texto grande, avisos de servicio reducido (automático + `www/avisos.json`), modo oscuro, autobús animado en la barra inferior, cabecera que se compacta al bajar, mapa con líneas L1/L2 destacadas y el resto suaves.
Colores: "Nube e Ría" (fondo claro, azul ría #0E6B78, amarillo toxo #F4C54A). El usuario rechazó varias paletas; no cambiarla sin preguntar.

## Mapa con calles sin conexión (hecho, pendiente del visto bueno del usuario)
- Orden: OpenFreeMap → si no carga (8 s) o el móvil está sin red, plano guardado `www/mapa-offline.json` → si no hay WebGL, plano SVG.
  Si OpenFreeMap falla con el mapa ya abierto (3 teselas), cambia solo al plano guardado (`toOffline`) y conserva paradas, ubicación y ruta a pie.
- Estilo del plano: `offStyle()` en index.html, usa la misma paleta `pal()` que `restyle()` (claro/oscuro). Letras propias en `www/lib/glyphs/` (Overpass).
- Datos: overpass-api.de cortaba la conexión desde el entorno en la nube (aunque estaba permitido), así que el script usa
  Overture Maps (copia de OpenStreetMap en S3). Regenerar: `npm run mapa` (ver README).
- `#test` expone también `gl` y `offMap`.

## Reglas del usuario
- Responder siempre en español. Enseñar una vista previa y pedir autorización antes de cambios grandes de aspecto.
- La app debe quedar "ready" antes de subirla a ningún sitio. Mapa claro y poco cargado, no saturado de puntos ni etiquetas.
- Al hablar de la vista previa: "he creado/actualizado el artefacto", nunca "publicado".

## Cómo se prueba
- Servidor: `cd www && python3 -m http.server 8767` (se cae entre llamadas: relanzarlo con `nohup ... &`).
- Playwright (Chromium) con reloj fijo `2026-12-17T08:12 Europe/Madrid`; las pruebas bloquean `tiles.openfreemap.org` para forzar el plano de respaldo.
- Abrir con `index.html#test` expone `window.__bp` (planDay, planX, names, dayIndex, openRoutes, render...). Todo el JS está dentro de una función, no hay globales.
- Cuidado: un botón con `data-x` activa el manejador global de navegación; usar otros nombres.
- `python3 scripts/check_release.py` lista lo pendiente (URL de privacidad y meta `bp-data`, ambos necesitan el usuario de GitHub).

## Pendiente (no es de esta conversación)
Alojamiento elegido: GitHub Pages (diciembre 2026). Usuario de GitHub: RumboGalicia, repositorio `rumbo-galicia`, dirección https://rumbogalicia.github.io/rumbo-galicia/ (ya puesta en `PRIVACY_URL`, `bp-data` y `bp-avisos`). Falta crear el repositorio (público) y subir la carpeta.
Probar compilación Android/iOS (`npm install`, `npx cap add android`, `npx cap sync`); los horarios incluidos caducan el 05/01/2027, regenerarlos antes de enviar.
Redactar `store/FICHA-TIENDA.md` y `store/WIDGET.md` (no existen todavía) y las capturas; selector de zona; ampliar a otras comarcas.

## Cambios de diciembre 2026
- El workflow debe estar en `.github/workflows/horarios.yml`; hay que moverlo a mano desde `github-workflows/` (las herramientas remotas no pueden escribir en `.github`).
- La versión web instalable que solo estaba en el zip de Netlify (`manifest.json`, `sw.js`, etiquetas en `<head>`) está ahora en `www/`. El service worker no se registra dentro de Capacitor.
  Corregido en `sw.js`: en GitHub Pages (ruta `/repo/...`) los horarios se servían siempre de la caché; ahora van primero a la red. Caché `rg-v2`.
- Documentos puestos al día con la versión real (3.13.0).

## Avisos que se abren (3.18.1, 31/12/2026)
- La app detecta sola los días especiales (hoy y dos días más) con los horarios oficiales: «pocos» (menos del 65 % de los buses del mismo día de otra semana) y «antes» (la mayoría de las líneas frecuentes acaba 45 min antes o más). Funciones `diaEspecial`, `autoDias`, `renderAviso` en index.html. No se cuentan las líneas escolares.
- `www/avisos.json` es una lista de avisos escritos a mano. Campos: `id`, `tipo` (obra, retraso, cambio, info), `es` y `gl` (texto corto, obligatorios), y opcionales `titulo` y `detalle` (`{"es":…,"gl":…}`; el detalle puede ser una lista de párrafos), `enlace` (solo https), `desde`, `hasta`, `dia` (AAAAMMDD: se abre con los horarios de ese día y sustituye al aviso automático), `lineas`, `paradas`.
- `www/lib/maplibre-gl.js` 4.7.1 lleva un parche propio (`rgLimpia`) en los créditos del mapa. Al actualizar la librería, usar 6.4.1 o posterior (CVE-2026-85061) y quitarlo.

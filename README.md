# Rumbo Galicia

App de horarios programados de los autobuses urbanos (L1, L2), de parroquias y escolares de Pontevedra, y de Caldas, Barro, Vilagarcía, Vilanova y A Illa, en español y gallego.
Hecha con HTML + Capacitor para Google Play y App Store, y también como web instalable. Versión 3.17.0.

## Cambiar el nombre de la app
El nombre definitivo es «Rumbo Galicia». Si algún día cambia: `const APP` y `<title>`/`#appname` en `www/index.html`,
`appName` en `capacitor.config.json`, el título de `www/privacidad.html` y `store/FICHA-TIENDA.md` (pendiente de redactar).

## Zonas (expansión por las Rías Baixas)
`scripts/zonas.json` define las zonas. Cada una genera `www/<id>.json`:
- `pontevedra` (activa): concesión XG628 completa (urbanas L1/L2, parroquias y escolares) más las líneas que la unen con los
  concellos de `cercanias` (Caldas, Barro y Vilagarcía). `extension` añade todas las líneas de Vilagarcía y de Vilanova, con el recorrido hasta
  Vilanova, A Illa y Catoira. Si dos paradas de sitios distintos se llaman igual, la de fuera de Pontevedra lleva el concello detrás.
- `sanxenxo`, `cambados` (preparadas, `"activa": false`): todas las líneas que paran en esos concellos.
Para probar una: `python3 scripts/build_data.py feed.zip sanxenxo`. Para activarla, pon `"activa": true`
(GitHub Actions genera todas las activas). Falta añadir el selector de zona en la app y revisar los nombres de líneas.

## Qué hay en cada carpeta
- `www/` — la app: `index.html`, horarios (`pontevedra.json`), política de privacidad (`privacidad.html`), mapa y tipografía incluidos en `lib/`.
  También la versión web instalable: `manifest.json` y `sw.js` (funciona sin conexión; el service worker solo se activa en el navegador, no dentro de la app nativa).
- `scripts/build_data.py` — genera los horarios desde el GTFS de la Xunta.
- `scripts/check_release.py` — comprueba que todo está listo antes de enviar a las tiendas.
- `scripts/configurar-nativo.sh` — añade los permisos de ubicación a los proyectos Android/iOS.
- `scripts/make_icon.py` — regenera el icono y la pantalla de arranque.
- `scripts/galicia/` — (1 a 3, en orden) genera `www/galicia.json`, Galicia entera por concellos.
- `scripts/build_mapa.py` — genera el plano de calles sin conexión (`www/mapa-offline.json`). `npm run mapa`.
- `scripts/make_glyphs.mjs` — genera las letras del plano sin conexión (`www/lib/glyphs/`) a partir de Overpass. `npm run letras`.
- `assets/` — icono y pantalla de arranque.
- `store/` — logotipo en SVG (`logo-rumbo-galicia.svg`), del que salen los iconos. `FICHA-TIENDA.md` (textos, privacidad, clasificación), `WIDGET.md` y capturas en `capturas/`.
- `.github/workflows/horarios.yml` — actualización automática de horarios.

## 1. Rellenar lo pendiente
Ejecuta `python3 scripts/check_release.py`. Te dirá qué falta:
- Correo de contacto: ya está puesto en `www/privacidad.html` y en `www/index.html` (`const CONTACT`).
- Tu dirección de GitHub Pages, cuando exista: en `www/index.html` (`const PRIVACY_URL` y `<meta name="bp-data">`).

## 2. Actualización automática de horarios (GitHub)
El feed de la Xunta solo cubre unas 3–4 semanas, así que los horarios se regeneran solos:
1. Crea un repositorio en GitHub (por ejemplo `rumbo-galicia`) y sube esta carpeta. El workflow tiene que estar en `.github/workflows/horarios.yml`: GitHub no lee otra ruta.
2. **Settings → Pages → Source: GitHub Actions**.
3. **Actions → «Actualizar horarios y publicar» → Run workflow**.

Cada lunes y jueves GitHub descarga el último GTFS, genera `pontevedra.json` y publica la web en
`https://rumbogalicia.github.io/rumbo-galicia/` (con la política en `/privacidad.html`).
Si los datos llegan incompletos, el proceso falla y se mantiene la versión anterior.
La app instalada usa siempre los horarios más recientes que tenga: descargados, guardados o incluidos.

Opcional: si la copia de MobilityDatabase fallase, el proceso usa el Punto de Acceso Nacional.
Regístrate gratis en https://nap.transportes.gob.es y guarda tu clave como secreto `NAP_API_KEY`.

### «Pide tu zona» (votación automática)
Cada voto llega al formulario de Google de Rumbo como «Concello #código». `.github/workflows/votos.yml` los cuenta cada noche con
`scripts/contar_votos.py` (un voto por móvil, vale el último), guarda `www/votos.json` y publica la web. Los días 1 y 15 cierra la ronda y marca la ganadora, si llega a 25 votos.
Preparación, una sola vez: desactivar «Limitar a 1 respuesta» en el formulario, vincularlo a una hoja de cálculo, publicar esa hoja
en la web como CSV y guardar el enlace en el secreto `VOTOS_CSV` del repositorio.
Al añadir una zona, actualiza `OZ_ON` en `www/index.html`: el recuento la quita solo de la clasificación.

## 3. Compilar las apps
Necesitas Node 20+, Android Studio (para Android) y un Mac con Xcode (para iOS).
```
npm install
npx cap add android
npx cap add ios            # solo en Mac
npm run assets             # iconos y pantalla de arranque
npm run native             # permisos de ubicación
npx cap sync
npx cap open android       # o: npx cap open ios
```
Antes de cada versión nueva: actualiza los horarios incluidos (`python3 scripts/build_data.py feed.zip`),
sube `VERSION` en `www/index.html` y `version` en `package.json`, y ejecuta `npx cap sync`.

## 4. Enviar a las tiendas
Textos, palabras clave, respuestas de privacidad y capturas en `store/`.
- **Google Play:** cuenta de desarrollador (pago único). Las cuentas personales nuevas deben hacer una prueba cerrada
  con testers antes de publicar: revisa los requisitos actuales en Play Console.
- **App Store:** Apple Developer Program (cuota anual) y un Mac. Lee la nota sobre la directriz 4.2 en `store/FICHA-TIENDA.md`.

## Datos y licencias
- Horarios: Transporte Público de Galicia (Xunta) vía Punto de Acceso Nacional de Transporte Multimodal, bajo la
  [licencia de datos abiertos del MITRAMS](https://nap.transportes.gob.es/licencia-datos): permite uso comercial; exige
  citar la fuente, indicar que los datos están procesados, mostrar «Powered by MITRAMS» con enlace y no sugerir respaldo oficial.
  La app lo hace en la pantalla de Información.
- Mapa: © colaboradores de OpenStreetMap, teselas de OpenFreeMap / OpenMapTiles. MapLibre GL (BSD-3). Overpass (SIL OFL).
- Plano sin conexión (`www/mapa-offline.json`, 4,2 MB): calles, ría y ríos, zonas verdes, edificios (todos en el centro,
  solo los grandes fuera) y barrios de tres cajas, Pontevedra, Vilagarcía y Vilanova-A Illa (`ZONAS` en el script). Datos de OpenStreetMap (ODbL) tal como los
  publica Overture Maps (versión indicada en `RELEASE` dentro del script). Se usa si OpenFreeMap no carga o si falla
  con el mapa abierto (3 teselas fallidas). Para regenerarlo:
  `pip install duckdb==2.0.0 duckdb-extension-httpfs==2.0.0 duckdb-extension-spatial==2.0.0 shapely && npm run mapa`.
  Las letras (`www/lib/glyphs/`, 0,8 MB) solo hay que regenerarlas si cambia la fuente:
  `npm i --no-save playwright-core @mapbox/tiny-sdf && CHROME=/ruta/a/chrome npm run letras`.
- Rutas a pie: servidor OSRM gratuito de FOSSGIS (`const ROUTER` en `www/index.html`). Sus condiciones: mostrar la
  atribución y el enlace «corregir el mapa» (la app lo hace bajo las instrucciones), máximo 1 petición por segundo y nada de
  uso intensivo. Si la app crece mucho, cambia `ROUTER` por un OSRM propio o un proveedor de pago (misma API).
- El texto del permiso de ubicación de iOS ha cambiado (ahora menciona la ruta a pie). Si ya tenías la carpeta `ios/`,
  cambia `NSLocationWhenInUseUsageDescription` en `ios/App/App/Info.plist`; si no, lo pone `npm run native`.

## Qué hace la app
- Barra inferior: Inicio · Rutas · Mapa · Explorar (Líneas y Paradas), con el bus que recorre la barra.
- Cabecera dinámica: hora de Pontevedra, tira con tu próximo bus y silueta de la ciudad. Al bajar se encoge a una
  barra fina con el título de la pantalla, la píldora del próximo bus y, en una parada, la estrella de favorita;
  al subir vuelve a aparecer. En el mapa queda siempre fina. Sin animación si el móvil tiene «reducir movimiento».
- Rutas: origen (o tu ubicación) y destino, tira de días y calendario, «Salir desde» / «Llegar antes de» con hora,
  todas las salidas directas del día con salida, llegada, duración y paradas; resumen del día, «Último» bus,
  guardar trayecto (aparece en Inicio) y ver vuelta.
- Detalle del viaje: recorrido dibujado, paradas con su hora, aviso 5 min antes, cómo llegar andando a la parada,
  horario de la línea y ver en el mapa.
- Próximos autobuses por parada (por línea o por hora), avisos, cómo llegar a pie, ubicación en directo.
- Español y gallego; tema claro/oscuro/automático; sin conexión; lectores de pantalla; sin datos personales.

/* Rumbo Galicia: service worker para que la app funcione sin conexión una vez instalada.
   - Páginas y horarios (index.html, pontevedra.json, avisos.json, votos.json): primero red, y si no hay conexión, la copia guardada.
   - Resto de archivos propios (librerías, fuentes, mapa sin conexión, iconos): primero la copia guardada.
   - Los mapas en línea (OpenFreeMap) y las rutas a pie (OSRM) no se guardan: siempre van a la red. */

const VERSION = 'rg-v6';
const SHELL = [
  './',
  'index.html',
  'privacidad.html',
  'pontevedra.json',
  'avisos.json',
  'mapa-offline.json',
  'galicia.json',
  'icon.png',
  'lib/maplibre-gl.js',
  'lib/maplibre-gl.css'
];
const NETWORK_FIRST = ['index.html', 'pontevedra.json', 'avisos.json', 'votos.json', 'privacidad.html'];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  /* solo guardamos los archivos de esta misma web; mapas y rutas van directos a la red */
  if (url.origin !== self.location.origin) return;

  const name = url.pathname.replace(/^\/+/, '').replace(/\/$/, '') || 'index.html';
  const base = name.split('/').pop() || 'index.html';   /* nombre del archivo, también dentro de /repo/ en GitHub Pages */
  const isNet = NETWORK_FIRST.includes(base) || NETWORK_FIRST.includes(name) || url.pathname.endsWith('/');

  if (isNet) {
    e.respondWith(
      fetch(req).then((res) => {
        if (res.ok) { const copia = res.clone(); e.waitUntil(caches.open(VERSION).then((c) => c.put(req, copia))); }
        return res;
      }).catch(() => caches.match(req).then((r) => r || caches.match('index.html')))
    );
  } else {
    e.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        if (res.ok) { const copia = res.clone(); e.waitUntil(caches.open(VERSION).then((c) => c.put(req, copia))); }
        return res;
      }))
    );
  }
});

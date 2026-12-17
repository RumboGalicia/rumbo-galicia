// Genera las letras del mapa sin conexión (www/lib/glyphs/<fuente>/<rango>.pbf) a partir de
// las fuentes Overpass que ya lleva la app, con el mismo formato SDF que usa MapLibre.
// Uso: npm i --no-save playwright-core @mapbox/tiny-sdf && CHROME=/ruta/a/chrome node scripts/make_glyphs.mjs
import {chromium} from 'playwright-core';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
const require = createRequire(import.meta.url);
const WWW = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..', 'www');
const sdfSrc = fs.readFileSync(require.resolve('@mapbox/tiny-sdf'), 'utf8').replace('export default class', 'class');
const STACKS = {'Overpass Regular': 400, 'Overpass SemiBold': 600, 'Overpass Bold': 800};
const RANGES = [0, 256, 8192];  // latín básico, latín ampliado (gallego), comillas y guiones

const srv = http.createServer((q, r) => {
  const f = path.join(WWW, decodeURIComponent(q.url.split('?')[0]));
  if (q.url === '/') { r.end('<!doctype html><meta charset=utf-8>'); return; }
  fs.readFile(f, (e, d) => { if (e) { r.statusCode = 404; r.end(); } else r.end(d); });
}).listen(0);
const browser = await chromium.launch({executablePath: process.env.CHROME || undefined});
const page = await browser.newPage();
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
const out = await page.evaluate(async ({sdfSrc, STACKS, RANGES}) => {
  eval(sdfSrc + ';window.TinySDF=TinySDF');
  for (const w of [400, 600, 800]) for (const sub of ['latin', 'latin-ext']) {
    const f = new FontFace('Overpass', `url(lib/fonts/overpass-${sub}-${w}-normal.woff2)`, {weight: String(w)});
    await f.load(); document.fonts.add(f);
  }
  // codificador protobuf mínimo (formato glyphs.proto de Mapbox/MapLibre)
  const enc = () => { const b = []; const o = {
    varint(v) { while (v > 127) { b.push((v & 127) | 128); v = Math.floor(v / 128); } b.push(v); return o; },
    key(n, t) { return o.varint(n * 8 + t); },
    uint(n, v) { return o.key(n, 0).varint(v); },
    sint(n, v) { return o.key(n, 0).varint(v < 0 ? -2 * v - 1 : 2 * v); },
    bytes(n, a) { o.key(n, 2).varint(a.length); for (const x of a) b.push(x); return o; },
    str(n, s) { return o.bytes(n, new TextEncoder().encode(s)); },
    get b() { return b; } }; return o; };
  const res = {};
  for (const [name, w] of Object.entries(STACKS)) {
    const sdf = new TinySDF({fontSize: 24, buffer: 3, radius: 8, cutoff: 0.25, fontFamily: 'Overpass', fontWeight: w});
    for (const start of RANGES) {
      const stack = enc().str(1, name).str(2, `${start}-${start + 255}`);
      for (let id = start; id < start + 256; id++) {
        const ch = String.fromCharCode(id);
        if (id < 32 || (id > 591 && id < 8192) || id > 8303 || (id > 126 && id < 160)) continue;  // solo lo que cubre Overpass
        const g = sdf.draw(ch);
        const gl = enc().uint(1, id);
        if (g.glyphWidth && g.glyphHeight) gl.bytes(2, g.data);
        gl.uint(3, g.glyphWidth).uint(4, g.glyphHeight).sint(5, g.glyphLeft).sint(6, g.glyphTop - 26).uint(7, Math.round(g.glyphAdvance));
        stack.bytes(3, gl.b);
      }
      res[`${name}/${start}-${start + 255}.pbf`] = Array.from(enc().bytes(1, stack.b).b);
    }
  }
  return res;
}, {sdfSrc, STACKS, RANGES});
for (const [f, a] of Object.entries(out)) {
  const p = path.join(WWW, 'lib', 'glyphs', f);
  fs.mkdirSync(path.dirname(p), {recursive: true});
  fs.writeFileSync(p, Buffer.from(a));
  console.log(p, a.length);
}
await browser.close(); srv.close();

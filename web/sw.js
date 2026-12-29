// Guarda la app para abrir sin internet. Los datos se piden siempre a la red y la copia queda de respaldo.
const CAJA = 'futbol-ml-v2';
const BASE = ['/', '/estilo.css', '/app.js', '/cupon.js', '/apuestas.js', '/ojo.js', '/manifest.webmanifest', '/fuentes/inter-tight.woff2', '/iconos/icono.svg', '/iconos/qr.svg'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CAJA).then(c => c.addAll(BASE))); self.skipWaiting(); });
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== CAJA).map(x => caches.delete(x)))).then(() => clients.claim())));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copia = r.clone(); e.waitUntil(caches.open(CAJA).then(c => c.put(e.request, copia))); }
    return r;
  }).catch(async () => (await caches.match(e.request)) || (e.request.mode === 'navigate' ? caches.match('/') : Response.error())));
});

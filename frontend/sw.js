/* Echo Trail service worker — offline support.
 * - App shell is pre-cached on install and refreshed from the network when online.
 * - GET /api/* is network-first; the last good response is cached and served
 *   offline with header X-Echo-Cache: offline (the UI labels it as saved info).
 * - POST requests (bookings, questions) are never cached; the app queues
 *   bookings itself and never shows them as confirmed until the server says so.
 */
const VERSION = 'echotrail-v4';
const SHELL = ['/', '/index.html', '/styles.css', '/app.js', '/manifest.webmanifest',
  '/icons/icon.svg', '/icons/icon-192.png', '/icons/icon-512.png'];
const API_CACHE = VERSION + '-api';

self.addEventListener('install', event => {
  event.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(
    keys.filter(k => !k.startsWith(VERSION)).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

async function markOffline(response) {
  const headers = new Headers(response.headers);
  headers.set('X-Echo-Cache', 'offline');
  const body = await response.blob();
  return new Response(body, { status: response.status, statusText: response.statusText, headers });
}

self.addEventListener('fetch', event => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/admin') || url.pathname.startsWith('/dashboard') || url.pathname.startsWith('/at/')) return;

  if (url.pathname.startsWith('/api/')) {
    if (url.pathname.startsWith('/api/stats') || url.pathname.startsWith('/api/bookings')) return; // always live
    event.respondWith((async () => {
      const cache = await caches.open(API_CACHE);
      try {
        const res = await fetch(req);
        if (res.ok) cache.put(req, res.clone());
        return res;
      } catch (err) {
        const hit = await cache.match(req);
        if (hit) return markOffline(hit);
        return new Response(JSON.stringify({ error: 'offline' }), { status: 503, headers: { 'Content-Type': 'application/json' } });
      }
    })());
    return;
  }

  // App shell: network-first (always the latest code when online), cache when offline.
  event.respondWith((async () => {
    try {
      const res = await fetch(req);
      if (res.ok && (url.pathname === '/' || url.pathname.match(/\.(html|css|js|svg|png|jpe?g|webp|json|webmanifest)$/))) {
        (await caches.open(VERSION)).put(req, res.clone());
      }
      return res;
    } catch {
      return (await caches.match(req)) || (await caches.match('/index.html')) || Response.error();
    }
  })());
});

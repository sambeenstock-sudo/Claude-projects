// Offline support: cache the app shell on install, serve it cache-first, and
// keep a runtime copy of the Google Fonts files after the first visit.
const VERSION = 'cnc-v7';
const SHELL = [
  './',
  'index.html',
  'manifest.webmanifest',
  'css/style.css',
  'js/rng.js',
  'js/names.js',
  'js/world.js',
  'js/engine.js',
  'js/events.js',
  'js/powers.js',
  'js/origins.js',
  'js/stories.js',
  'js/worldevents.js',
  'js/sagas.js',
  'js/sagas2.js',
  'js/cast.js',
  'js/city.js',
  'js/genres.js',
  'js/lives.js',
  'js/games.js',
  'js/press.js',
  'js/obituary.js',
  'js/meta.js',
  'js/art.js',
  'js/portraits.js',
  'js/share.js',
  'js/ai.js',
  'js/ui.js',
  'icons/icon-192.png',
  'icons/icon-512.png',
  'icons/apple-touch-icon.png',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.hostname === 'api.anthropic.com') return;
  const isFont = url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com';
  if (url.origin !== location.origin && !isFont) return;
  e.respondWith(
    caches.match(e.request).then((hit) => {
      const net = fetch(e.request)
        .then((res) => {
          if (res && (res.ok || res.type === 'opaque')) {
            const copy = res.clone();
            caches.open(VERSION).then((c) => c.put(e.request, copy));
          }
          return res;
        })
        .catch(() => hit);
      // Fonts and shell: serve cached copy immediately, refresh in background.
      return hit || net;
    })
  );
});

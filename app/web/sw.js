const CACHE = 'nazzel-v4';
const SHELL = [
  '/', '/index.html', '/style.css', '/i18n.js', '/app.js', '/manifest.webmanifest',
  '/img/hero.jpg', '/img/quran.jpg', '/img/music.jpg', '/img/bg.jpg',
  '/img/icon-192.png', '/img/icon-512.png', '/img/apple-touch-icon.png',
  '/img/icon-maskable-512.png', '/img/favicon-32.png', '/img/icon-152.png',
  '/img/icon-1024.png',
  '/fonts/cairo-arabic.woff2', '/fonts/cairo-latin.woff2',
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))
  ).then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (url.pathname.startsWith('/api/')) return;           // never cache API
  if (e.request.method !== 'GET') return;
  e.respondWith(
    fetch(e.request).then(res => {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(e.request, copy)).catch(() => {});
      return res;
    }).catch(() => caches.match(e.request).then(r => r || caches.match('/index.html')))
  );
});

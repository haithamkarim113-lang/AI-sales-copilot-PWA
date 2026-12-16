// Only the public shell may go offline. Never cache requests to the API.
const cacheName = 'lam3i-private-v1';
const shell = ['/', '/client.js', '/manifest.json', '/icon-192.png', '/icon-512.png',
  '/LAM3I_Mobile_Icon_1024.png', '/LAM3I_App_Logo.png'];
self.addEventListener('install', event => event.waitUntil(
  caches.open(cacheName).then(cache => cache.addAll(shell)).then(() => self.skipWaiting())
));
self.addEventListener('activate', event => event.waitUntil((async () => {
  for (const key of await caches.keys()) {
    if (key.startsWith('lam3i-private-') && key !== cacheName) await caches.delete(key);
  }
  await self.clients.claim();
})()));
self.addEventListener('fetch', event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin ||
      url.search || !shell.includes(url.pathname)) return;
  event.respondWith(fetch(request).catch(async () => (await caches.open(cacheName)).match(request)));
});

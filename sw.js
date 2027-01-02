// Uygulama olarak çalışsın: önce internet (hep güncel veri); internet yoksa son görülen kopya.
const AD = 'pusula-2';
const KABUK = ['./', 'manifest.webmanifest', 'ikon.png', 'ikon-192.png'];
self.addEventListener('install', e => e.waitUntil(caches.open(AD).then(o => o.addAll(KABUK)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys()
  .then(a => Promise.all(a.filter(k => k !== AD).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const sayfa = e.request.mode === 'navigate';
  e.respondWith(fetch(e.request).then(c => {
    if (c.ok) {
      const k = c.clone();
      caches.open(AD).then(async o => {
        await o.delete(sayfa ? './' : e.request, {ignoreSearch: true});   // eski sürümler birikmesin
        await o.put(sayfa ? './' : e.request, k);
      });
    }
    return c;
  }).catch(() => caches.match(sayfa ? './' : e.request)));
});

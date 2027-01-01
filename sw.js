// Önce internet; yoksa son görülen kopya.
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then(c => {
    if (c.ok) { const k = c.clone(); caches.open('pusula').then(o => o.put(e.request, k)); }
    return c;
  }).catch(() => caches.match(e.request, {ignoreSearch: true})));
});

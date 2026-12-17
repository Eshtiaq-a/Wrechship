// Service Worker for Wreckship
const CACHE_NAME = 'wreckship-v1797534117462';
const PRECACHE = [
  {
    "url": "/"
  },
  {
    "url": "/globe/"
  },
  {
    "url": "/worker.js"
  },
  {
    "url": "/assets/assets/system.css"
  },
  {
    "url": "/assets/assets/layout/layout.css"
  },
  {
    "url": "/assets/assets/layout/layout.js"
  },
  {
    "url": "/assets/assets/system.js"
  }
];

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE_NAME).then(cache => 
      Promise.all(PRECACHE.map(({url}) => 
        cache.add(new Request(url, {cache: 'reload'})).catch(() => {})
      ))
    )
  );
  self.skipWaiting();
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(keys => 
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  
  // Skip cross-origin
  if (url.origin !== location.origin) return;
  
  // Network-first for API and data
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/data/')) {
    e.respondWith(
      fetch(e.request).then(r => {
        const copy = r.clone();
        caches.open(CACHE_NAME).then(c => c.put(e.request, copy));
        return r;
      }).catch(() => caches.match(e.request))
    );
    return;
  }
  
  // Stale-while-revalidate for static assets
  if (url.pathname.match(/\.(js|css|png|jpg|jpeg|webp|svg|woff2|woff)$/)) {
    e.respondWith(
      caches.match(e.request).then(cached => {
        const fetchPromise = fetch(e.request).then(r => {
          if (r.ok) {
            const copy = r.clone();
            caches.open(CACHE_NAME).then(c => c.put(e.request, copy));
          }
          return r;
        }).catch(() => cached);
        return cached || fetchPromise;
      })
    );
    return;
  }
  
  // Network-first for HTML
  e.respondWith(
    fetch(e.request).then(r => {
      const copy = r.clone();
      caches.open(CACHE_NAME).then(c => c.put(e.request, copy));
      return r;
    }).catch(() => caches.match(e.request))
  );
});

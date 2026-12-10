// Natpakker service worker: lets the app open and show the last forecast without a connection.
const V = 'np-v3';
const SHELL = ['./', './index.html', './manifest.json', './icon-192.png', './icon-512.png', './icon.svg', './privacy.html', './faq.html'];
const DATA_HOSTS = ['raw.githubusercontent.com', 'api.open-meteo.com'];
const TILE_HOST = 'service.pdok.nl';
const LIMITS = { [`${V}-data`]: 120, [`${V}-tiles`]: 600 };

self.addEventListener('install', e => {
  e.waitUntil(caches.open(`${V}-shell`).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => !k.startsWith(V)).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const timeout = (p, ms) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), ms))]);

async function trim(name) {
  const c = await caches.open(name), keys = await c.keys(), max = LIMITS[name];
  for (let i = 0; i < keys.length - max; i++) await c.delete(keys[i]);
}

// Network first; on failure serve the stored copy, marked with the time it was fetched.
async function networkFirst(req, cacheName, ms, mark) {
  const c = await caches.open(cacheName);
  try {
    const res = await timeout(fetch(req), ms);
    if (res.ok) {
      const h = new Headers(res.headers); h.set('x-np-fetched', String(Date.now()));
      const body = await res.clone().blob();
      await c.put(req, new Response(body, { status: res.status, statusText: res.statusText, headers: h }));
      if (LIMITS[cacheName]) trim(cacheName);
    }
    return res;
  } catch (err) {
    const hit = await c.match(req, { ignoreVary: true });
    if (!hit) throw err;
    if (!mark) return hit;
    const h = new Headers(hit.headers); h.set('x-np-offline', h.get('x-np-fetched') || '1');
    return new Response(await hit.blob(), { status: 200, headers: h });
  }
}

async function cacheFirst(req, cacheName) {
  const c = await caches.open(cacheName), hit = await c.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === 'opaque') { await c.put(req, res.clone()); trim(cacheName); }
  return res;
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin === location.origin) {
    e.respondWith(networkFirst(req, `${V}-shell`, 4000, false).catch(() => caches.match('./index.html')));
  } else if (DATA_HOSTS.includes(url.hostname)) {
    e.respondWith(networkFirst(req, `${V}-data`, 8000, true));
  } else if (url.hostname === TILE_HOST) {
    e.respondWith(cacheFirst(req, `${V}-tiles`).catch(() => new Response('', { status: 504 })));
  }
  // everything else (address search, routing) goes straight to the network
});

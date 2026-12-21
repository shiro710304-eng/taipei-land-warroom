/* 臺北市政府地政局 智慧輿情戰情室 PWA Service Worker (v4.8)
 * 原則：僅快取本地靜態套件與圖示；HTML、config.js 與 GAS API 一律走網路優先（絕不快取機敏與即時資料）
 */
const STATIC_CACHE = 'taipei-land-warroom-static-v4-8';
const PRECACHE_ASSETS = [
  './vendor/bootstrap/bootstrap.min.css',
  './vendor/bootstrap/bootstrap.bundle.min.js'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE)
      .then((cache) => cache.addAll(PRECACHE_ASSETS))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== STATIC_CACHE).map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  // 跨網域（含 GAS API、Drive、新聞連結）完全不攔截、不快取
  if (url.origin !== self.location.origin) return;

  // 僅對本地靜態資源（vendor/ 與 icons/）啟用快取加速
  const isStaticAsset = url.pathname.includes('/vendor/') || url.pathname.includes('/icons/');
  if (isStaticAsset) {
    event.respondWith(
      caches.match(req).then((cached) => {
        if (cached) return cached;
        return fetch(req).then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(STATIC_CACHE).then((c) => c.put(req, copy)).catch(() => {});
          }
          return res;
        });
      })
    );
    return;
  }

  // HTML 與 config.js 一律直連網路（確保更新與即時資料不被舊快取卡住）
  event.respondWith(fetch(req));
});

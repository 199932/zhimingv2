<<<<<<< HEAD
const CACHE = 'zhiming_v2_4d4039995ff4';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './assets/app.22fca5a0.js', './assets/mod-health.fb9307db.js', './assets/mod-chart.d61f2260.js', './assets/mod-cities.0508c575.js', './assets/mod-zh.5f8ea942.js', './assets/mod-strokes.86f24d39.js', './assets/mod-extra.aac1e2d1.js', './assets/mod-tarot.fb636863.js', './assets/mod-liuyao.721715af.js', './assets/mod-mingpan.f137aa13.js', './assets/mod-jiugong.afa613b0.js', './assets/style.ce25a1d0.css'];
=======
const CACHE = 'zhiming_v2_040a6fc58d8b';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './assets/app.14e9690e.js', './assets/mod-health.fb9307db.js', './assets/mod-chart.d61f2260.js', './assets/mod-cities.0508c575.js', './assets/mod-zh.5f8ea942.js', './assets/mod-strokes.86f24d39.js', './assets/mod-extra.aac1e2d1.js', './assets/mod-tarot.fb636863.js', './assets/mod-liuyao.721715af.js', './assets/mod-mingpan.f137aa13.js', './assets/mod-jiugong.afa613b0.js', './assets/style.e795ace8.css'];
>>>>>>> a4e5932 (v2.293.1 九宫遁甲增强：十二时辰横滑换局 + 点宫看宫义；修 package.json 钉版本；视觉基线加固)

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE)
      // 非 hash 资源（HTML/manifest 等）预缓存强制 cache:'reload'，防止把浏览器 HTTP 缓存里 max-age=600 的旧 HTML 装进新 CACHE（坑222）
      .then(c => c.addAll(PRECACHE.map(u => new Request(u, { cache: /\/assets\/.*\.[0-9a-f]{8}\.(js|css)$/.test(u) ? 'default' : 'reload' }))))
      .catch(() => {})          // 预缓存失败不阻塞安装（网络首次访问时兜底缓存）
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // sw.js 绝不走 SW 缓存：让浏览器直接走网络检查更新（坑222）
  if (url.pathname.endsWith('/sw.js')) return;

  // 策略（坑222 修订）：HTML/导航 network-first（cache:'no-cache' 走 ETag 协商，秒回 304 或拿最新 200），离线/超时回退缓存；
  // 哈希资源（URL 即版本）cache-first 纯秒回；其余静态只查当前 CACHE（不跨旧 CACHE 取残留条目）。
  const isHashed = /\/assets\/(app|mod-[a-z]+)\.[0-9a-f]{8}\.js$/.test(url.pathname) || /\/assets\/style\.[0-9a-f]{8}\.css$/.test(url.pathname); // v2.186.2: CSS 也 hash 化 → 一并 cache-first 秒回
  const isLegacyApp = url.pathname.endsWith('/assets/app.js'); // 坑96退场：旧缓存设备裸名请求 → 重定向到当前 hash 版
  const isPage = req.mode === 'navigate' || url.pathname.endsWith('/') || url.pathname.endsWith('.html');

  if (isLegacyApp) {
    e.respondWith((async () => {
      const all = await caches.open(CACHE);
      const keys = await all.keys();
      const hashed = keys.map(k => k.url).find(u => /\/assets\/app\.[0-9a-f]{8}\.js$/.test(u));
      if (hashed) {
        const res = await all.match(hashed);
        if (res) return res;
      }
      return fetch(req);
    })());
    return;
  }

  e.respondWith((async () => {
    const all = await caches.open(CACHE);

    if (isPage) {
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => { try { ctrl.abort(); } catch (_) {} }, 6000);
        let fresh = null;
        try {
          fresh = await fetch(new Request(req, { cache: 'no-cache', signal: ctrl.signal }));
        } finally {
          clearTimeout(timer);
        }
        if (fresh && fresh.ok) {
          await all.put(req, fresh.clone()).catch(() => {});
          return fresh;
        }
      } catch (_) { /* 网络慢/离线 → 走下方当前版本缓存兜底 */ }
      const cached = await all.match(req);
      if (cached) return cached;
      const pageFallback = (await all.match('./index.html')) || (await all.match('./'));
      if (pageFallback) return pageFallback;
      return fetch(req);
    }

    if (isHashed) {
      const hit = await all.match(req);
      if (hit) return hit;
    }

    try {
      const res = await fetch(isHashed ? req : new Request(req, { cache: 'no-cache' }));
      if (res && res.ok) {
        all.put(req, res.clone()).catch(() => {});
      }
      return res;
    } catch (err) {
      const hit = await all.match(req);
      if (hit) return hit;
      throw err;
    }
  })());
});

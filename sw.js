<<<<<<< HEAD
const CACHE = 'zhiming_v2_b9e099b04a2d';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './og-card.png', './assets/app.af5808f8.js', './assets/mod-health.c7cda66d.js', './assets/mod-chart.425ebae4.js', './assets/mod-cities.0508c575.js', './assets/mod-zh.ee1bd7ea.js', './assets/mod-extra.3295e963.js', './assets/style.cbe2c034.css'];
=======
const CACHE = 'zhiming_v2_0f6823d2219c';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './og-card.png', './assets/app.71a19c27.js', './assets/mod-health.c7cda66d.js', './assets/mod-chart.425ebae4.js', './assets/mod-cities.0508c575.js', './assets/mod-zh.ee1bd7ea.js', './assets/mod-extra.3295e963.js', './assets/style.cbe2c034.css'];
>>>>>>> d95e8e9 (v2.217.1 skyDome深天底文字可见性修（CI contrast门红——坑125镜像版）：SVG text用fill硬编码浅色但扫描器读CSS color继承浅色主题深字——根svg style同步color:#C9CEDF（渲染不变+扫描过）——深底卡字色=坑125「浅底卡深字色」镜像规则入账)

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE)
      .then(c => c.addAll(PRECACHE))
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

  // 2026-11-09 重写（坑93）：旧实现缓存命中也 await 一次网络往返，弱网等满全程——注释与实现不一致。
  // 现策略：哈希资源（URL即版本）cache-first 纯秒回；其余（页面/静态）SWR——缓存命中立即返回+后台刷新，离线兜底保留。
  const isHashed = /\/assets\/(app|mod-[a-z]+)\.[0-9a-f]{8}\.js$/.test(url.pathname) || /\/assets\/style\.[0-9a-f]{8}\.css$/.test(url.pathname); // v2.186.2: CSS 也 hash 化 → 一并 cache-first 秒回
  const isLegacyApp = url.pathname.endsWith('/assets/app.js'); // 坑96退场：旧缓存设备裸名请求 → 重定向到当前 hash 版
  const isPage = url.pathname.endsWith('/') || url.pathname.endsWith('.html');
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
    const cached = await caches.match(req);
    if (cached) {
      if (!isHashed) {
        fetch(req).then(res => {
          if (res && res.ok) caches.open(CACHE).then(c => c.put(req, res.clone())).catch(() => {});
        }).catch(() => {});
      }
      return cached;
    }
    try {
      const res = await fetch(req);
      if (res && res.ok) {
        const clone = res.clone();
        caches.open(CACHE).then(c => c.put(req, clone)).catch(() => {});
      }
      return res;
    } catch (err) {
      if (isPage) {
        const pageFallback = await caches.match('./index.html');
        if (pageFallback) return pageFallback;
      }
      // 非页面资源离线且无缓存：让请求自然失败由浏览器处理
      throw err;
    }
  })());
});
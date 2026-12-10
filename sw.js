<<<<<<< HEAD
<<<<<<< HEAD
const CACHE = 'zhiming_v2_14264f6fd363';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './assets/app.c0bf874f.js', './assets/style.cbe2c034.css', './og-card.png'];
=======
<<<<<<< HEAD
const CACHE = 'zhiming_v2_64daad871bf9';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './assets/app.d0b643b5.js', './assets/style.31e43c33.css', './og-card.png'];
=======
const CACHE = 'zhiming_v2_3cafd31fc85d';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './assets/app.685706fc.js', './assets/mod-health.f3a07588.js', './assets/mod-chart.5e471372.js', './assets/mod-cities.0508c575.js', './assets/mod-zh.0e3bd378.js', './assets/mod-extra.5483640d.js', './assets/style.css', './og-card.png'];
>>>>>>> 9858759 (v2.186.2 排版体系竖线化（TA深夜吐槽「排版太垃」当日闭环）：卡内条目全去圆角盒——统一 .dp-item 左竖线（2px主题色+留白+行高1.8）+dpgreen/dpwarn重定义为竖线风+每日一柱去渐变底——15处条目盒清零（保留SVG弧线图/引导虚线条2处功能形态）；暗色自动兼容；E2E三页截图确认视觉轻60%)
>>>>>>> 18d5520 (v2.191.0 🧰全部功能·目录（对标测测「更多」页——TA命题「比测测好，逐项对比」）：①逐项对比表交付（15维度：知命胜8/平2/测测胜2——测测胜在20种盘型+社区真人，知命胜在合参/对账/人话词典/纯本地/免费）；②全站23功能分组直达目录弹层（核心5+命理9+西玄8+养生2——switchTab+switchSec直达+esc栈自动覆盖+mask点击关）+今日页/黄历页双入口按钮——「打开产品一眼就懂」收口落地；③发现wu5/wu6决策币重复section（历史遗留，目录只收一处）)
=======
<<<<<<< HEAD
const CACHE = 'zhiming_v2_459c4a13d903';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './assets/app.aa8b39d8.js', './assets/style.css', './og-card.png'];
=======
const CACHE = 'zhiming_v2_b25e22485e9e';
const PRECACHE = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png', './assets/app.f7fbecdf.js', './assets/style.css', './og-card.png'];
>>>>>>> be7af20 (v2.185.0 🗓每日一柱：四柱轮播×三视角12天循环（天干十神主题/纳音意象/今日流日关系）——黄历页十神日记行后同款插值；今日干支×柱干支合克冲同四态人话+行动句；zhiming_dailyzhu_v1天数计数（同日不重复）；无档案诚实降级；修ssGod字符串相减NaN（数值五行表W5）)
>>>>>>> c4a7627 (v2.186.0 🌟📐西玄深读双卡（主轴第8次敲打·点名西玄）：①行星逐星落宫——内5星60条实文案（太阳=发光的主场/月亮=安全感/水星=思考/金星=审美/火星=行动×12宫）+外5星动词模板+四轴三段（天顶事业/天底家的根/下降吸引的人——整宫制宫头近似诚实标注）；②相位逐相人话——5性质模板+星义拼装+高频星对实文案（日月/月土/金火/日土/水木）；全走ch.houses/ch.aspects实数+HOUSE_MEAN复用；mod-chart懒加载主包零成本；E2E实数全对（TA盘太阳水瓶10宫/水星摩羯9宫/日月合相PAIR命中）)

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
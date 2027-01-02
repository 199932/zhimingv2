/* 知命V2 构建脚本：src/index.html → 根产物（index.html + assets/app.js + assets/style.css）
 * 用法：node build.js
 * 维护流：改 src/index.html → node build.js → 提交（产物自动生成，勿手改根产物）
 * 2026-10-18: app.js 输出带 defer（性能优化 v2.34.0），产物后处理兜底防漏
 */
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const ROOT = __dirname;
const SRC = path.join(ROOT, 'src', 'index.html');
const ASSETS = path.join(ROOT, 'assets');
let src = fs.readFileSync(SRC, 'utf8');
// [v2.169.1] ZHIMING_BUILD 从 banner 版本号自动派生，根治硬编码漂移。
// 历史 bug：源码常量停在 v2.167.3，导致用户异常报告谎报旧版本、误导排障。
{
  const bm = src.match(/class="brand">知命 V2<span[^>]*>(v\d+\.\d+\.\d+)<\/span>/);
  const cm = src.match(/const ZHIMING_BUILD = '[^']*';/);
  if (!bm || !cm) { console.error('ZHIMING_BUILD/banner version not found'); process.exit(1); }
  const dateStamp = new Date(Date.now() + 8 * 3600 * 1000).toISOString().slice(0, 10).replace(/-/g, '');
  const stamp = bm[1] + '-' + dateStamp;
  src = src.replace(cm[0], "const ZHIMING_BUILD = '" + stamp + "';");
  console.log('ZHIMING_BUILD:', stamp);
}
const lines = src.split('\n');

// ---------- 1. 提取主样式块（行首 <style> 到缩进 </style>，跳过 boot 内联样式） ----------
let styleStart = -1, styleEnd = -1;
for (let i = 0; i < lines.length; i++) {
  if (lines[i].trim() === '<style>' && styleStart < 0 && i > 30) { styleStart = i; break; }
}
for (let i = styleStart + 1; i < lines.length; i++) {
  if (lines[i].trim() === '</style>') { styleEnd = i; break; }
}
if (styleStart < 0 || styleEnd < 0) { console.error('style block not found'); process.exit(1); }
const styleBlock = lines.slice(styleStart, styleEnd + 1).join('\n');
const styleInner = styleBlock.replace(/^\s*<style>/, '').replace(/<\/style>\s*$/, '');

// ---------- 2. 提取两个主 script 块（按行号锚：块1 常量区起、块2 Phase3 起） ----------
// 块定位：找行内容完全等于 '<script>' 的行（主块），及缩进 '  <script>'（Phase3 块）
const scriptBlocks = [];
for (let i = 0; i < lines.length; i++) {
  const t = lines[i].trim();
  if (t === '<script>' || t === '<script type="text/javascript">') {
    // 找闭合
    for (let j = i + 1; j < lines.length; j++) {
      if (lines[j].trim() === '</script>') {
        scriptBlocks.push({ start: i, end: j });
        i = j;
        break;
      }
    }
  }
}
if (scriptBlocks.length < 3) { console.error('expect >=3 main script blocks (主逻辑/Phase3/养生/星盘...), got', scriptBlocks.length); process.exit(1); }
const jsParts = scriptBlocks.map(b => lines.slice(b.start + 1, b.end).join('\n'));

// [v2.168.0] 语义块锚点：每个 script 块首行 /* @BUILD:role */ 声明角色。
// 优先按标记定位，增删顶层 script 块不会再造成角色静默错位；无标记时回退旧序号（向后兼容）。
const roleParts = {};
jsParts.forEach(function(part){
  var m = part.match(/^\s*\/\*\s*@BUILD:([a-z0-9_]+)\s*\*\//);
  if (m) (roleParts[m[1]] = roleParts[m[1]] || []).push(part);
});
function partOf(role, fallbackIdx){
  if (roleParts[role] && roleParts[role].length === 1) return roleParts[role][0];
  return fallbackIdx != null ? jsParts[fallbackIdx] : '';
}
function partsOf(role, fallbackStart, fallbackEnd){
  if (roleParts[role] && roleParts[role].length) return roleParts[role];
  return jsParts.slice(fallbackStart, fallbackEnd);
}

// ---------- 3. 组装 app.js（Block1+2 核心；health/chart/cities/zh/extra 按需加载） ----------
const MODS = [
  ['health', 3, '/* 知命V2 养生调理模块（懒加载，勿手改） */\n'],
  ['chart',  4, '/* 知命V2 星盘模块（懒加载，勿手改） */\n'],
  ['cities', 13, '/* 知命V2 城市库模块（懒加载，勿手改） */\n'],
  ['zh', 14, '/* 知命V2 中式解读群模块（紫微/解梦/问命/点按，懒加载，勿手改） */\n'],
  ['strokes', 99, '/* 知命V2 康熙笔画表模块（两万余字，姓名五格与测字用，懒加载，勿手改） */\n'],
  ['extra', null, '/* 知命V2 附加模块合集（食单/睡前/合盘/小卡，懒加载，勿手改） */\n'],
  /* v2.287.0 星穹牌殿：沉浸式 3D 塔罗，按需加载（点「进入星穹牌殿」才拉） */
  ['tarot', 99, '/* 知命V2 星穹牌殿·沉浸式塔罗模块（懒加载，勿手改） */\n'],
  /* v2.291.0 玄机卦庭：沉浸式六爻摇卦，按需加载（点「入庭」才拉） */
  ['liuyao', 99, '/* 知命V2 玄机卦庭·沉浸式六爻模块（懒加载，勿手改） */\n'],
  /* v2.292.0 星枢命盘：沉浸式四柱八字，按需加载（点「入盘」才拉） */
  ['mingpan', 99, '/* 知命V2 星枢命盘·沉浸式四柱八字模块（懒加载，勿手改） */\n'],
  /* v2.293.0 九宫遁甲：沉浸式奇门排局，按需加载（点「入局」才拉） */
  ['jiugong', 99, '/* 知命V2 九宫遁甲·沉浸式奇门模块（懒加载，勿手改） */\n'],
  /* v2.294.0 知命日记 v3：统一按篇日记，独立懒加载（勿手改） */
  ['diary', 99, '/* 知命V2 日记模块（懒加载，勿手改） */\n']
];
const appJs = '/* 知命V2 应用脚本（由 build.js 从 src/index.html 生成，勿手改） */\n'
  + '/* ==== Block 1: 主逻辑 ==== */\n' + partOf('core', 0)
  + '\n/* ==== Block 2: Phase3 注入 & boot 移除 ==== */\n' + partOf('phase3', 1) + '\n';
fs.mkdirSync(ASSETS, { recursive: true });

// ---------- 4. 压缩 app.js（terser compress，不 mangle 保 onclick/全局名）——fail-fast：压缩失败=构建失败，绝不让 1.4MB 裸包静默上线 ----------
let appOut = appJs;
{
  const tmp = path.join(ROOT, 'assets', '.app.tmp.js');
  const outT = path.join(ROOT, 'assets', '.app.out.tmp.js');
  fs.writeFileSync(tmp, appJs);
  const TERSER = path.join(ROOT, 'node_modules', '.bin', 'terser'); /* lockfile钉版本,离线可构建 */
  try {
    execSync(TERSER + ' ' + tmp + ' -c passes=2 --ecma 2017 -o ' + outT + ' 2>&1', { cwd: ROOT, stdio: 'pipe' });
  } catch (e) {
    fs.rmSync(outT, { force: true });
    if (process.env.ALLOW_RAW === '1') { console.warn('ALLOW_RAW=1: 本地调试用未压缩产物继续'); appOut = appJs; }
    else {
      console.error('FATAL: terser 主包压缩失败——拒绝裸包上线: ' + String(e.message).slice(0, 300));
      console.error('修法: npm ci 后重跑；临时绕过请显式 ALLOW_RAW=1（仅限本地调试）');
      process.exit(1);
    }
  }
  appOut = fs.readFileSync(outT, 'utf8');
  fs.unlinkSync(tmp);
  fs.unlinkSync(outT);
  console.log('terser ok:', (appJs.length / 1024).toFixed(0) + 'KB ->', (appOut.length / 1024).toFixed(0) + 'KB');
}

// ---------- 4b. 内容哈希产物 + mod 分块 + SW 注入 + sitemap lastmod（漏升版本号物理不可能） ----------
// mod 分块产物（各自 terser+hash）
const MOD_URLS = {};
for (const [mname, bidx, header] of MODS) {
  const src = header + (bidx ? partOf(mname, bidx-1) : partsOf('extra', 4, 12).map((p,i)=>'\n/* ==== Block '+(i+5)+': 附加 ==== */\n'+p).join(''));
  const tmpM = path.join(ROOT, 'assets', '.mod.tmp.js');
  fs.writeFileSync(tmpM, src);
  const mh = path.join(ASSETS, 'mod-' + mname + '.js');
  try {
    const TERSER2 = path.join(ROOT, 'node_modules', '.bin', 'terser');
    execSync(TERSER2 + ' ' + tmpM + ' -c passes=2 --ecma 2017 -o ' + mh + ' 2>&1', { cwd: ROOT, stdio: 'pipe' });
  } catch (e) {
    fs.rmSync(mh, { force: true });
    if (process.env.ALLOW_RAW === '1') { console.warn('ALLOW_RAW=1: mod-' + mname + ' 用未压缩产物继续'); fs.copyFileSync(tmpM, mh); }
    else {
      console.error('FATAL: terser mod-' + mname + ' 压缩失败——拒绝裸包上线: ' + String(e.message).slice(0, 300));
      console.error('修法: npm ci 后重跑；临时绕过请显式 ALLOW_RAW=1（仅限本地调试）');
      process.exit(1);
    }
  }
  fs.unlinkSync(tmpM);
  const mtxt = fs.readFileSync(mh, 'utf8');
  const mhash = crypto.createHash('sha256').update(mtxt).digest('hex').slice(0, 8);
  const mout = 'assets/mod-' + mname + '.' + mhash + '.js';
  fs.writeFileSync(path.join(ROOT, mout), mtxt);
  fs.unlinkSync(mh);
  MOD_URLS[mname] = mout;
  console.log(mout + ':', (mtxt.length / 1024).toFixed(0) + 'KB');
}
// 清理旧 mod 哈希产物
fs.readdirSync(ASSETS).filter(f => /^mod-[a-z]+\.[0-9a-f]{8}\.js$/.test(f) && !Object.values(MOD_URLS).includes('assets/' + f)).forEach(f => fs.unlinkSync(path.join(ASSETS, f)));

// loader 注入 app.js（__ensureMod + MOD_URLS）
const loaderJs = '\n/* ==== 模块懒加载器（build 注入） ==== */\n'
  + 'window.__MOD_URLS=' + JSON.stringify(MOD_URLS) + ';\n'
  + 'window.__mods={};\n'
  + 'window.__ensureMod=function(n){ return window.__mods[n]||(window.__mods[n]=new Promise(function(res,rej){ var sc=document.createElement("script"); sc.src=window.__MOD_URLS[n]; sc.onload=function(){res()}; sc.onerror=function(){ delete window.__mods[n]; rej(new Error("mod load fail: "+n)); }; document.head.appendChild(sc); })); };\n';
/* v2.167.2 修复：APPHASH 原只基于 appOut，但写入的是 appOut+loaderJs（含 MOD_URLS）。
   纯模块改动时 MOD_URLS 变→app.js 内容变但 hash 不变→同名文件覆盖、老用户缓存拿到旧内容。
   现改为对最终写入内容 appFinal 取 hash，文件名随任何产物变化而变。 */
const appFinal = appOut + loaderJs;
const APPHASH = crypto.createHash('sha256').update(appFinal).digest('hex').slice(0, 8);
const appHashed = 'app.' + APPHASH + '.js';
/* 坑96清账：兼容产物 assets/app.js 停止生成（SW legacy 映射先行，仓库不再双份 2.89MB） */
fs.writeFileSync(path.join(ASSETS, appHashed), appFinal);
console.log('assets/' + appHashed + ':', ((appOut.length + loaderJs.length) / 1024).toFixed(0) + 'KB (hash=' + APPHASH + ')');

// ---------- 4c. 体积预算（gzip 口径）——超限即失败,功能债的代价必须当场可见 ----------
const gz = b => require('zlib').gzipSync(Buffer.from(b, 'utf8')).length;
const appGz = gz(appOut + loaderJs);
const BUDGET_APP_GZ = 502 * 1024; /* v2.251.0 496→502：五款独立牌背画面+三角洲式检视动画 */
/* v2.252.0 抽卡式检视：先清 21 段不会执行的旧牌面代码(−5.1KB)再加功能(+2.5KB)，预算未调，实测 495.8KB */
/* v2.250.4 494→496：宫廷牌16张全换代——78张塔罗全精细 */
/* v2.250.3 492→494：宫廷批1 */
/* v2.250.2 488→492：三期6张（16-21）收官——22张大牌全换代 */
/* v2.250.1 484→488：二期8张（8-15） */
/* v2.249.0 480→484：一期8张（0-7） */
/* v2.249.0 480→484：一期8张（0-7） */
/* v2.235.0 476→480：爻辞词典四期铺完+迁mod-zh */ /* v2.231.0 470→476：中式解命四刀（体检卡/通根/日柱互动/神煞组合）——终局=排盘页文案迁mod */ /* v2.227.0 465→470：运化学反应十神表——终局=灵数/解命文案迁mod */ /* v2.221.0 460→465：灵数九宫纵深+缺数解读——终局=灵数迁mod */ /* v2.212.0 456→460：解梦叙事引擎+塔罗故事引擎落地——终局=解梦/塔罗迁mod */ /* v2.198.0 452→456：问答引擎(v199-201)+卦象引擎落地记账——终局=问答引擎迁mod */ /* v2.182.0 450→452：三解读卡(日柱/四幕/格局)真实成本记账，终局=迁mod-chart；v2.147.2 Step3文案外置成果锁死(原400.8,余49KB) */
if (appGz > BUDGET_APP_GZ) {
  console.error('FATAL: 主包 gzip ' + (appGz / 1024).toFixed(1) + 'KB 超预算 ' + (BUDGET_APP_GZ / 1024) + 'KB——先做文案外置/分块,再谈新功能');
  process.exit(1);
}
console.log('体积预算: app gzip ' + (appGz / 1024).toFixed(1) + 'KB / ' + (BUDGET_APP_GZ / 1024) + 'KB OK');

// ---------- 5. 压缩 style.css（去块注释+行尾空白+压缩空行） ----------
const css = styleInner
  .replace(/\/\*[\s\S]*?\*\//g, '')
  .split('\n').map(l => l.replace(/\s+$/, '')).filter(l => l.trim() !== '').join('\n');
const cssHash = crypto.createHash('sha256').update(css).digest('hex').slice(0, 8);
const cssHashed = 'style.' + cssHash + '.css';
fs.writeFileSync(path.join(ASSETS, cssHashed), '/* 知命V2 样式（由 build.js 生成，勿手改） */\n' + css + '\n');
fs.readdirSync(ASSETS).filter(f => /^style\.[0-9a-f]{8}\.css$/.test(f) && f !== cssHashed).forEach(f => fs.unlinkSync(path.join(ASSETS, f)));
console.log('style.css hash:', cssHashed, (css.length / 1024).toFixed(0) + 'KB');

// sw.js：CACHE 版本=全产物哈希、PRECACHE 注入哈希文件名（sw.js 字节随构建变化 → 浏览器自动检测更新）
// v2.167.2 修复：原 CACHE 名只用 APPHASH，纯模块改动（如 v2.167.1 只改 mod-extra）时
// app.js hash 不变 → CACHE 名不变 → 老用户 SW 缓存不清理 → 一直拿旧 mod，新功能永远不生效。
// 现改为 app hash + 所有 mod hash 拼串再取短 hash，任一产物变化都会换缓存名、强制刷新。
const SWP = path.join(ROOT, 'sw.js');
let swTxt = fs.readFileSync(SWP, 'utf8');
const CACHE_SEED = APPHASH + '|' + Object.values(MOD_URLS).map(u => u.split('.').slice(-2)[0]).join('|');
const CACHE_SEED_FULL = CACHE_SEED + '|' + cssHash;
const CACHE_HASH = crypto.createHash('sha256').update(CACHE_SEED_FULL).digest('hex').slice(0, 12);
const CACHE_NAME = 'zhiming_v2_' + CACHE_HASH;
swTxt = swTxt.replace(/const CACHE = '[^']+';/, "const CACHE = '" + CACHE_NAME + "';");
if (!swTxt.includes(CACHE_NAME)) { console.error('sw CACHE inject miss'); process.exit(1); }
console.log('SW CACHE:', CACHE_NAME, '(all-artifact hash)');
// v2.194.1 PRECACHE rebuild
/* v2.281.0: og-card.png 仅社交爬虫读取 meta 用（站内 UI 从不展示），从预缓存剔除——每次 SW 换版全用户少下 62KB */
const PRECACHE_STATIC = ['./', './index.html', './widget.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './donate-qr.png'];
const precacheURLs = PRECACHE_STATIC.concat(['./assets/' + appHashed])
  .concat(Object.values(MOD_URLS).map(u => './' + u))
  .concat(['./assets/' + cssHashed]);
swTxt = swTxt.replace(/const PRECACHE = \[[^\]]*\];/, 'const PRECACHE = [' + precacheURLs.map(u => "'" + u + "'").join(', ') + '];');
if (!swTxt.includes(cssHashed) || !swTxt.includes(appHashed)) { console.error('sw PRECACHE inject miss'); process.exit(1); }
if (!swTxt.includes(appHashed)) { console.error('sw PRECACHE inject miss'); process.exit(1); }
fs.writeFileSync(SWP, swTxt);
// 清理旧哈希产物 + 兼容产物 app.js（SW legacy 映射已上线,离线旧设备经 SW 接住）
fs.readdirSync(ASSETS).filter(f => /^app\.[0-9a-f]{8}\.js$/.test(f) && f !== appHashed).forEach(f => fs.unlinkSync(path.join(ASSETS, f)));
const legacyApp = path.join(ASSETS, 'app.js');
if (fs.existsSync(legacyApp)) fs.unlinkSync(legacyApp);

// sitemap lastmod = 构建日（防过期）
const SMP = path.join(ROOT, 'sitemap.xml');
if (fs.existsSync(SMP)) {
  const today = new Date(Date.now() + 8 * 3600 * 1000).toISOString().slice(0, 10); // 上海时区
  let sm = fs.readFileSync(SMP, 'utf8');
  sm = sm.replace(/<lastmod>[^<]+<\/lastmod>/g, '<lastmod>' + today + '</lastmod>');
  fs.writeFileSync(SMP, sm);
}


// ---------- 6. 改写 HTML ----------
let html = src.split('\n').join('\n');
html = html.split('assets/app.js').join('assets/' + appHashed);
// 6a. 主样式块 → link（保留行首缩进位置）
const styleLines = lines.slice(styleStart, styleEnd + 1);
html = html.replace(styleBlock, '<link rel="stylesheet" href="assets/' + cssHashed + '">');
// 6b. 全部主 script 块：块1 位置放 app.js 引用，其余块全部删除（合并进 app.js，消双份执行+瘦身HTML）
const b1full = lines.slice(scriptBlocks[0].start, scriptBlocks[0].end + 1).join('\n');
if (html.indexOf(b1full) < 0) { console.error('block1 replace miss'); process.exit(1); }
html = html.replace(b1full, '<script src="assets/' + appHashed + '" defer></script>');
for (let k = 1; k < scriptBlocks.length; k++) {
  const bkFull = lines.slice(scriptBlocks[k].start, scriptBlocks[k].end + 1).join('\n');
  if (html.indexOf(bkFull) < 0) { console.error('block' + (k + 1) + ' replace miss'); process.exit(1); }
  html = html.replace(bkFull, '<!-- Block' + (k + 1) + ' 已合并进 assets/app.js -->');
}

fs.writeFileSync(path.join(ROOT, 'index.html'), html);
console.log('index.html:', (html.length / 1024).toFixed(0) + 'KB');
console.log('BUILD OK');

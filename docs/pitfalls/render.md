# 渲染与 DOM

> 本文件为分域账本，索引与必读集见 [docs/pitfalls.md](../pitfalls.md)。新坑追加到末尾，编号递增。

- **坑51** renderGrow 双分支渲染（无档案/有档案）改一支 = 另一支全红，两支各接一次。
- **坑52** 嵌套 span 父元素禁 textContent 整写（吞子元素）。
- **坑53** JS 字符串拼 HTML 的属性闭合无编译期检查——patch 后 rg 引号自查写进习惯（style 引号未闭合吞后续 DOM）。
- **坑54** details 折叠子元素带 display 值（如 display:grid）会覆盖 UA 收起隐藏——收起态照样可见，必须配对写 `.fold:not([open])>.child{display:none}`。
- **坑55** flex 容器里 `.btn-primary{width:100%}` 强制独占一行（按钮组 104px 元凶）——内联 width:auto + flex 覆写。
- **坑56** grid 全宽卡（grid-column:1/-1）切断 auto-flow 配对——排布先看谁占整行，相邻半宽卡配对 + 全宽殿后。
- **坑57** 裸 fixed div 弹层是 esc 栈/mask 类/已知弹窗三管兜底的盲区（breath-ov 全屏孤岛）——弹层家族盘点要含「无类名裸 div」，新弹层必须在 esc + 切页两处显式注册。
- **坑58** 跨模块双数据源只在单点写入 = 切档/改档后滞留旧值（zhiming_bazi_v1 副本洞）——副本类存储必须挂主档变更双钩同步。
- **坑59** 容器 id 与 JS 查询名不一致 = getElementById null 静默 return 空卡。
- **坑60** 挂载链 patch 会挤丢既有调用——挂载后 rg 逐调用计数核验（musicRender 丢失险）。
- **坑61** 行级 patch 模式：多行 fallback 形态不一时 python 行定位 + 对调 > 字符串 replace。
- **坑62** 多行 try 结构的 patch 锚必须含 catch 闭合整段——esc 锚拆走原行 catch = try 无 catch，node --check 才炸。先读真实字节再 patch。

**坑154·replaceChild(pan.firstElementChild) 的挂载点假设**（v2.157.1 封印坛）：刷新卡用「替换面板第一张卡」写法——但新卡挂载在第三位（Jiri/People 之后），实际替换对象=吉日启动器卡：既有功能被顶掉+旧卡残留翻倍，**不报错**。首轮 E2E 全假绿的根因=双卡内容一致、断言只读「第一张匹配卡」。修法=按标题 indexOf 精确定位 replaceChild；断言必须含「卡片总数恒定+既有卡健在」两条，只验目标卡内容=假绿。

**坑202·换肤「只换叠层不换图」= 功能存在但视觉为零**（v2.251.0 牌背主题）：5 个主题共用同一张不透明 SVG，所谓切换只是加 `theme-*` 类叠 4%~12% 淡色层+换边框色——类名切换成功、存档成功、页签高亮成功，**肉眼看五款一样**。用户原话「我想要多主题牌背」（其实早有此功能）。教训：换肤类验收标准必须是「切换前后画面内容标记不同」（各款只含自身标记），禁止用「class 已切换」当证据。修法=渲染函数接收主题参数、画面各款独立、切换时重绘真实节点。

**坑212·calc 里「时间 × 时间」无效，整条动画被静默丢弃**（v2.252.0）：延时写成 `calc(var(--dur)*1.1s)`（应为无单位的 1.1），浏览器视为非法值，animation 整条不生效且不报错——解读文字于是全程可见，测试数据全绿，只有看截图才发现。写 calc 先查量纲（坑65 同族）；动效类改动必须截动画中途的图。
**坑221·全局 `.section.active` 会命中隐藏页里残留的 active 子区块**（2026-12-29 大六壬复制链路）：`switchTab` 切顶层 Tab 只隐藏 `.page`、不清子页 `.active`（实测同时存在 `sec-today1/sec-today2/sec-wu1/sec-cn7d…` 8 个 active），因此 `document.querySelector('.section.active')` 与测试里同名查询恒先命中隐藏的 `#sec-today1`——`copyResult` 据此判 `isTarotActive` 恒 false，一度让塔罗复制优先级判断形同虚设。修法：先取 `getComputedStyle(p).display!=='none'` 的可见 `.page`，再在其内部查 `.section.active`；测试断言当前子签也应限定在可见页内或用元素自身 id/display。
**坑222·PWA「线上已发新版但用户长期停在旧版号」三连环**（v2.268.1，用户截图卡 v2.265.0 跨三次发版 24h 不变）：①SW 对 HTML 用 SWR 先秒回旧缓存，新 SW 装完 `clients.claim()` 后页面也没监听 `controllerchange` 重载，驻留页/后台恢复页一直跑旧 DOM；②旧自检把 `sw.js` 里 12 位全产物 `CACHE` 哈希与页面 `app.<8位hash>.js` 硬比（恒不等），每会话 120ms 盲刷一次，此时新预缓存往往未完成，刷完仍拿旧 HTML 且 `sessionStorage.__swReloaded` 阻止再试；③`fetch('sw.js')` 与预缓存 `addAll` 都走默认缓存，被旧 SW 拦截或 GitHub Pages `max-age=600` HTTP 缓存喂回旧内容。修法：`sw.js` 请求直接放行不拦截；HTML/导航改 `cache:'no-cache'` network-first（6s 超时/失败回退当前 CACHE 的 `./index.html`，哈希资源仍 cache-first 但只查当前 `CACHE`）；预缓存非哈希资源用 `{cache:'reload'}` 的 Request 绕过 HTTP 缓存；页面 `register(...,{updateViaCache:'none'})`、切回前台节流 `reg.update()`、每 30 分钟轮询，并监听 `controllerchange`（仅 `window.__swHadController` 原本为 true 时才 `location.reload()` 一次，首次安装 claim 不刷新）。回归 T144 在服务端 `Cache-Control: max-age=600` 下实测 A→B 免手动清缓存自动升级、首装不刷新、不循环刷、离线回退 B。

**坑223·全局皮肤/令牌类改动必须先查消费方矩阵**（2026-12-30 v2.271.0 新春皮肤）：叠加层令牌（`body.skin-cny --pri`）最初全主题生效，打破了国风/星夜的「深底浅字」配对（T31）和今日页 `theme-today` 不被覆盖断言（T32）——既有测试是免费的需求文档，全量跑一遍比推理快。修法：令牌限定基础主题（`body.theme-light.skin-cny` / `body.theme-dark.skin-cny` 二段组合），页面级主题保持各自配色；T147 量对比度前先 `setTheme('light'/'dark')` 回基础主题，否则页面停在国风/星夜会量错值。

**坑225·皮肤背景别挂在 body 上，会让对比度扫描整页静默跳过**（2026-12-31 v2.273.0 新春皮肤完整版）：给皮肤加纸纹底时最顺手的写法是 `body.skin-cny{background-image:...}`——但 `tests/contrast.py` 的 `bgOf(el)` 逐层向上找背景，**任一祖先有 `background-image` 就直接返回 'IMG' 跳过**；body 是所有文字的祖先，于是整站文字可见性扫描全绿且零覆盖（坑216「从未成功过的检查等于没有检查」的变体：不红，但等于没跑）。修法：装饰背景走**独立固定层**（`.cny-bg{position:fixed;inset:0;z-index:-1;pointer-events:none}`，是兄弟节点不进祖先链），body 背景保持 `var(--bg)`；同理挂饰/水印用独立元素而非 `.card::after` 之类会与既有伪元素撞车的写法，页面皮肤（cn/wu/al）用 `display:none` 整体退场。验收加 T148：装饰件在场/国风页隐藏/关闭即移除三态。


**坑228·懒加载模块想拦截内部子弹层（Sheet/抽屉）的 Esc，挂在 `document` 捕获阶段永远抢不过先注册的全局监听**（2027-01-01 v2.279.0）：全局 Esc 在 `core` 启动时就注册在 `document` 捕获（`addEventListener('keydown', fn, true)`）并直接调 `__closeTopModal()`；懒加载的 `mod-extra` 晚加载，即便也挂在 `document` 捕获，同一目标同一阶段严格按注册先后执行——全局监听先执行关掉主弹窗并 `preventDefault`，我们的子弹层关闭逻辑根本轮不到（表现为：按一次 Esc 关小面板，主写作台也跟着消失）。修法：把弹窗内部的 Esc 优先级拦截挂在**更上游的 `window` 捕获阶段**（`window` 捕获严格早于 `document` 捕获），处理内部 Sheet/抽屉/心情栏/选中项时 `e.preventDefault(); e.stopPropagation();` 拦住下传；内部没有待关子层时再放行给全局 `__closeTopModal()` 关主窗，并顺手 `flushDraft()` 保存草稿。

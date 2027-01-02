# 构建与发布（SW/CDN/账本/文案外置）

> 本文件为分域账本，索引与必读集见 [docs/pitfalls.md](../pitfalls.md)。新坑追加到末尾，编号递增。

- **坑86** Pages 部署队列卡死（push 后 25 分钟不出、last-modified 停旧版）——空 commit kick 两次 3 分钟生效，已成标准动作。
- **坑87** 升版三件套断言对象 = sw.js(CACHE) / app.js(BUILD) / index.html(徽章) 各验各的。
- **坑88** CDN 边缘可能 index 新 / 旧文件交错——关键符号在哪个产物文件就验哪个文件。
- **坑89** python re.search 读真实字节判别，完全绕开 rg 显示层吞字符（坑31 判别法升级版）。
- **坑90** 升级已存在注入块时 already 检测必须用块级唯一特征（块头注释/init 函数名），用新增内容特征 = 旧块漏检重复注入。
- **坑91** 验证正则按实际分支文案写，断言前先看被测字符串本身。
- **坑92** terser 引号统一（产物断言单引号 0 命中 ≠ 没落盘——先看双引号转写形态再判，假阴性不慌）。
- **坑93** 「注释与实现不一致」是独立债种：SW 注释写 network-first/SWR 实为「缓存命中也 await 一次网络往返」（2026-11-09 外测实锤）——复核代码路径，永远不信注释。
- **坑94** 知识必须在仓库内：账本/build 脚本在仓库外 = agent 每轮开局失忆，修过的 bug 复发（本条即本文件存在的原因）。

**坑138·账本腐烂是元坑**：pitfalls.md 13天零更新期间33个提交里出现城市线5天9提交、弹层层级问题两次复发（坑57写过但没被读到）——「知识在仓库里」只是第一步，坑必须进入迭代回路：每轮交付自查「本轮有没有该记的坑」+修bug前先rg账本关键词。

**坑139·section孤魂**：插入section后必须跑「全section容器归属普查」（找page配对区间+逐section定位归属,28个全绿才算过）——单点验证会漏：sec-cn8漂在page容器外两天，子签高亮但内容空白（switchSec只toggle page内section）。

**坑140·版本号断言污染**：裸版本号count('vX.Y.Z')会被注释/文案污染——v2.142的bump被引擎注释字串骗过跳过,v2.143/144的old串不匹配replace静默无效,线上BUILD停在v2.141三版——版本断言只用「ZHIMING_BUILD = 'vX'」专属前缀串,且先bump后build（terser时值定格）。

**坑141·SW自检强刷副作用**：本地headless验证时unregister SW+caches.clear是必须动作,否则拉旧包假阴性；但线上验证反而要等SW接管（legacy映射等新逻辑只有SW激活后才生效）——本地与线上验证策略相反。

**坑142·城市选择器验收清单**：城市线5天9提交返工密度=验收清单缺失——新弹层/选择器上线必查五件:①容器归属(page内)②z-index走统一通道(不走自开)③叉弹层连带关子弹层+断点续填④搜索词≠数据键(输省名出全省)⑤坐标回填cityName精确优先。

**坑143·审计对账口径**：外测报告数字先实测复核再动手（13天后数字仍全部实锤——但pitfalls时间戳差8小时,总要对一遍）；CI可复现检查必须排除sitemap.xml（lastmod写构建当天,与提交日必然异日,不排除则每次必红）；兼容产物删除=两步（先SW legacy映射上线→隔次部署再删文件）。

**坑142b·文案外置≠函数深拆（防误否）**：坑100量化否决的是Block1函数深拆(617函数长尾/聚类外部引用47~163处)——**拆数据是另一回事**：文案是叶子节点无反向调用,拆出去零耦合成本（TAROT_DATA/词典/解梦表/话术库→assets/data/*.json+__loadData同构加载器）。下一轮agent读到「深拆已否决」不要连带否掉数据外置。量化口径：汉字独占gzip字节=把汉字替换占位符后重gzip的差值（当前212KB/34.9%——压缩包三分之一是写死的文案）。Step2别忘了：紫微/解梦/问命/合参四新模块全在主包,__MOD_URLS自11-09零新增。

**坑144·多步patch中断=后续步骤全未执行**：v2.147.1的patch里剪块assert炸在中段——build.js的MODS条目从未落盘——mod-zh块被build静默丢弃不进任何产物（app假性瘦身36KB,mod清单少一条,看起来一切正常）——**比失败更危险的是"成功的丢失"**。铁律:①多步patch每步独立验证+每步rg读回②产物断言必须逐mod验（ls assets/mod-*清单+__MOD_URLS逐键比对）③patch中断后恢复git基线整套重写,不续跑。
**坑145·write在assert前=脏盘风险**：patch脚本先write后跑断言——断言炸时文件已是坏的——write永远放断言全过后,或write前先在内存态跑完全部assert。
**坑146·文案外置收益递减线**：量化口径(汉字→占位符重gzip差值)两刀实测——自成一体的数据块(CITIES 202KB/紫微解梦群36KB)是甜区,函数级模板散布几十个同步消费点(一页纸/性格四段/流月四段)改造成本指数级——137.8KB剩余汉字里甜区已挖空,继续外置=高风险低收益。合参块23处消费跨boot/switchTab/西玄/八字四区域联动——测量否决,不动。

## 2026-11-25 账本分层日（第7份外测审计）

**坑147·CI的branches字段也会被吞字**：`branches: [main]` 的 `[m` 被显示层吞成 `ain]`（坑31/101同族），YAML仍是合法的（branches解析成on的兄弟key）——workflow照跑但push触发失效+run name显示文件名。判别法：run的name字段显示`.github/workflows/ci.yml`而非`name:`定义值=顶层结构坏。修后必须python yaml.safe_load断言结构。

**坑148·基线截图必须时间冻结**：视觉基线含时段内容（深夜横幅/日期数字/日期哈希分数）=CI任意时间跑必红——mock Date固定（addInit_script FREEZE_JS），基线与时间解耦；连跑两次零差异才算幂等。

**坑149·视觉基线阈值=环境噪声+布局崩的中间地带**：CI与本地字体渲染差2.3~3.3%是环境噪声（fonts-noto-cjk同族仍有hinting差）——阈值5%挡布局崩（白底白字/竖排挤压差异远超5%），低于此值全是假红。

**坑150·patch三连咬的活化石**：①init_script塞进DOMContentLoaded回调尾=JS语法坏但init script抛错不影响页面（静默失效）②python heredoc内嵌三引号=闭合被吞（chr(34)*3拼接避开）③root属主文件rm权限卡（python os.remove绕过）——patch工具链的三类经典死法一次全踩。

## 2026-11-26 护栏补丁三日（第8份外测审计·施工任务书）

**坑151·city 预取无业务门**：idle 预取无条件=每个首访者3秒后仍拉70KB城市库——城市只在八字/奇门/共振/档案四处用，纯今日页访客永不需要。__shouldPrefetchCities()（profiles非空或bazi_v1存在）做业务门；switchTab触发与直调自愈是用户意图不能加门。判别：验收必须「全新context 8s内零请求」+「预置档案idle后允许出现」双case。

**坑152·像素diff与文字隐形的分辨率差**：5%阈值=65832px≈128×128 CSS方块——罩得住整卡崩坏、罩不住单行隐形（0.03~0.3%）。文字可见性必须独立扫描（tests/contrast.py——fg与逐层alpha复合bg的WCAG对比度<1.5）；半透明背景不与底板复合会与fg同RGB假报（rgba(...,0.12)首扫38条全为此类）。

**坑153·时段类产品的视觉基线必须多时点**：单点冻结等于时段UI零覆盖——深夜横幅/日期哈希分数/节气倒计时都随时间漂移，CI跑的时刻≠基线时刻必红或漏覆盖。today三时点(0800/1200/0130窗口内)+cn=4基线；0200整点横幅刚结束（22:30-2:00边界），窗口内时点要选横幅确定在场的时刻。

**坑207·升版本必须断言「旧版本串全文件计数 == 已知处数」**（坑199 入账，v2.250.0/251.0）：逐锚 replace 时锚没命中会静默跳过，导致品牌栏/源码/产物三处版本不一致（T14a 才抓到）；今晚又遇变体——两个锚互相包含（`>vX</span></div>` 是品牌栏串的子串），第二个锚已替换、第三个必然扑空。正确做法：replace 前断言 `count(旧串)==已知处数`（当前为 2：品牌栏 + 源码 BUILD 占位，后者由 build.js 派生覆盖），replace 后断言旧串残留为 0；不要用「新串计数」判断（会被注释污染，坑140）。

**坑209·隔夜推送 = 「产物可复现」步骤假红**（v2.251.0，19e4b48）：产物内嵌构建日期（`ZHIMING_BUILD = 'vX-YYYYMMDD'`）。23 点构建、次日中午才推送，CI 在次日重建 → 日期串差一个字符 → app 内容哈希变（文件名 67523887→52b7695a）→ index.html 的引用与 sw.js 的缓存名连带变 → `git diff --exit-code` 红。**判别法**：看日志里是否只有 app 哈希不同、各 mod-* 哈希两边一致；再本地重建比对，应只差日期串（本次 126 万字符仅 1 个字符不同，且本地与 CI 重建哈希一致）。**修法**=推送当日重建并提交产物，不要去改检查标准排除日期。**预防**=构建→测试→提交→推送在同一自然日内完成；隔夜未推送的提交，推送前先重建。另：取凭证用 `printf 'url=https://github.com\n' | git credential fill`，`echo` 不解析 `\n` 会拿到空凭证（表现为 401，误判成 token 失效）。

**坑210·分批重绘时「插入新分支」而不是「替换旧分支」= 旧代码永久留在包里**（v2.252.0 清理）：大牌 1~20 号牌各有 2~3 段同名 case，新的先命中并 return，旧的成了不会执行的死代码——21 段、3.1 万字符、约 5KB gzip，带着上线了四天。改 switch/if 分支后必须 rg 同名标签数==1；要给体积找空间，先查这种死代码。

**坑214·GitHub 的巡检环境里没有 ripgrep**（v2.252.1 后修 live-check）：脚本用 `rg` 提取版本号，环境里没有这个命令，管道静默输出空值，被旧逻辑误报成「线上拉取失败」——定时巡检因此连续 40 次全红（至少自 12-05 起无一成功）。命令不存在不会报错，只会让结果为空。在别人的环境里跑脚本，只用系统自带的工具（grep/awk/sed），用前先确认存在。

**坑215·内部凭证不会自动变成命令里的变量**（同上）：脚本里直接写 `$GITHUB_TOKEN`，实测长度为 0，调用接口一律 401。必须在步骤上显式声明 `env: GITHUB_TOKEN: ${{ github.token }}`，并给任务声明所需的最小权限（如 `permissions: contents/actions/pages: read`）。排查凭证问题时只输出长度和状态码，绝不输出凭证本身。

**坑216·从未成功过的检查等于没有检查**：一个长期全红的检查不仅没用，还会掩盖真正的回归，并且让「它为什么红」变成没人知道的事。修复顺序是先加诊断（HTTP 状态码、字节数、响应开头、凭证长度），跑一次看证据，再改逻辑——这次我先凭日志里一句「拉取失败」判断是网络问题，加了诊断后被实测推翻，真因是上面两条加一处比较口径写错（拿 sw 缓存名去比 app 哈希，二者本就不等）。

**坑224·SVG 标记复用进 JS 字符串必须加引号**（2026-12-30 v2.271.0 灯笼 SVG）：把 SVG path 原样拼进 JS 字符串没加引号（模板串里是标记形态）→ terser FATAL 拒绝裸包上线（fail-fast 立功——拦截即修复信号不是障碍）。同一段 SVG 在 HTML 里是标记、在 JS 里必须是完整字符串字面量；插入后先 `node --check`，构建器 FATAL 时按行号回看拼接处。

**坑230·`html,body{height:100%;overflow-x:hidden}` 下 body 是滚动容器：末尾 margin 与 body 内 padding 不进滚动区**（2027-01-01 v2.284.0 视觉精修实测）：给 `.disclaimer` 改静态流式布局后想靠 `body` 的 `padding-bottom` 或子元素 `margin-bottom` 躲开 fixed 底栏——实测滚到最底（scrollY=max）时免责行底边仍落在底栏里。根因是 `body` 高 100vh 且 `overflow-x:hidden`（`overflow-y` 被规范算成 `auto`），body 盒底在文档流中段，末子元素底 margin 在 Chromium 滚动区里被折掉。**修法**：把避让空间写进该元素自身的 `padding-bottom`（内边距在元素盒内必计入 scrollHeight），用 `(rect.bottom - computedPaddingBottom)` 对比底栏 `rect.top` 断言。**另两条视觉改版规矩**：①并行发 `edit` 和 `node build.js` 会让构建读到写入前的旧源码（曾导致产物 CSS 是旧 padding 假阴性），构建必须串行在全部 edit 之后；②故意改版走 `python3 tests/visual.py --refresh` 重生成 `tests/baseline/*.png`，紧接着再跑一次普通 `visual.py` 验证 0.00% 像素差（幂等）再提交。

**坑229·懒加载包装器被首屏定时器/恒真守卫调用 = 假懒加载（且旧预载会掩盖缺包装器的真 bug）**（2027-01-01 v2.281.0）：①`sec-cn9`/`sec-cn10` 内联 DOMContentLoaded 300ms 定时器调 `_mengTimeHint`/`_zwFillHours`——核心包里它们是 `__ensureMod('zh')` 包装器，`if(window._mengTimeHint)` 永远为真 → 纯今日页访客每次冷启动白拉 mod-zh（~64KB gzip）。②`renderZodiac` 写 `typeof window._zxChartIntro==='function'` 守卫去 `__ensureMod('chart')`，但 `_zxChartIntro` 定义在主包 → 隐藏星座子签初始化必拉 mod-chart；守卫要看真正只在 mod-chart 里的 `_chartCalc`，且限制在用户可见子页+确有星盘存档时。③启动自检 `runInlineSelfCheck` 只验塔罗牌面含 `<svg`（占位 SVG 已满足），调 `renderTarotFaceSVG` 却顺带触发 `__tarotArtWant()` 把 mod-extra 拉进启动同步段。④**隐藏副作用**：旧代码全靠解梦定时器提前把 mod-zh 拉好，掩盖了 `_wenMark`/`_wenTimingHTML`/`_wenSS` 在 mod-zh 却无核心懒包装器的问题——一去掉预载 T34 立刻抓到。凡被主包 innerHTML onclick 直调的 mod 内 window 函数，一律补齐 `_zh_*` 别名包装器，不能靠碰巧预载。**验收**：新 context 记录 `/assets/mod-` 请求，首屏 1.2s 内零 `mod-zh`/`mod-cities`（固化 T154）。另：`PRECACHE_STATIC` 只放站内离线真正用到的静态资源，`og-card.png` 仅供社交爬虫读 meta 标签，放预缓存等于每次 SW 换版全用户白下 62KB。

**坑231·自定义皮肤必须挂 `body[data-skin]` + 内联 `setProperty` 变量，且弹窗 DOM 必须懒创建**（2027-01-01 v2.286.0 多皮肤系统「皮肤衣橱」）：①`switchTab`/`applyThemeClass` 每次切页都会重写 `body.className` 里的 `theme-*`，若把 6 套自定义皮肤做成新主题类会被瞬间冲掉；改由 `setSkin()` 把 `--bg/--pri/--radius…` 逐个 `body.style.setProperty`（内联声明优先级高于任何类选择器）并留 `data-skin` 属性做组件样式作用域，切页与刷新（`localStorage: zhiming_skin_v1`）都不丢。②衣橱弹窗（约 90 个节点）必须懒创建，用户点开才 `createElement` 挂 body，首屏 DOM 节点数保持 2958 不破 T12a 的 3100 预算。③**深浅自定义皮肤不能只靠 body 原有 `theme-*` 类走暗色分支**：今日一签 `#5a4632`、成长引导 `--card-bg` 兜底 `#fff`、塔罗正/逆位徽章、健康页 `#FDF8EE` 食单卡、`background:var(--pri);color:#fff` 的 20+ 处主色按钮/徽章，在亮色金/青主色皮肤（dunhuang/obsidian/cyber）上全部变成白字压亮底（实测对比度低至 1.1）。修法：在皮肤 CSS 末尾统一用 `body[data-skin] :is(...)` 把主色底文字改 `var(--on-pri)`，内联写死浅底的卡片/徽章逐个用皮肤变量覆写，内联色相类文本（五行字/运势等级）用 `filter:brightness()` 按皮肤明暗压暗/提亮保留色相；并跑了「6 皮肤 × 7 页」真实浏览器文字巡检（忽略渐变底与背景图，只判纯色底）确认零 <3.0 对比项，避免像坑225那样被 `background-image` 整页跳过造成假绿。

**坑232·「皮肤」必须是版式系统而不是配色表；且 `background:` 简写会让 `backgroundColor` 变透明**（2027-01-01 v2.288.0 结构级皮肤 2.0）：用户一句「你不觉得就是换了个颜色吗」点破 v1 的根因——6 套皮肤只换了 CSS 变量与圆角/边框，DOM 版式完全一致，第一眼就是「同一个站换滤镜」。重做时按「设计语言」逐套重写版式而不是换色：天青汝窑=居中报头+发丝线菜单+去盒留白、青花钴蓝=中轴对称+四联竖签+双线框瓷盘主卡、森屿苔绿=胶带贴纸标题+漂浮圆角坞+斜贴入口、敦煌藻井=藻井纹带标题+方砖坛城+纹样顶条、墨玉描金=三行中轴碑额+对称碑面主卡、赛博天机=切角面板+HUD 等宽+反色导航；连衣橱里的 6 张缩略预览也各用一套独立版式样张（`.pv-*` 而非同模板换色）。**三个踩坑**：①`background:linear-gradient(...)` 会把 `background-color` 重置为透明，T159b 用 `getComputedStyle(card).backgroundColor` 抽底色算对比度，拿到 `rgba(0,0,0,0)` 直接判黑底失败——渐变底必须写成 `background-color:实色;background-image:linear-gradient(...)` 两行（vh 记录 0.01% 内可接受）。②居中标题若用 `display:flex` + `::before/::after` 画线，长标题的匿名文本 flex item 会被两侧伪元素挤到折行（「今日一 / 签」）；中文居中标题一律 `display:block;text-align:center` + 伪元素 `inline-block;vertical-align:middle` 才稳（右侧只留短横线的赛博风可 flex+nowrap）。③源码里「今日一签」卡内联米黄渐变底+棕色字，暗色皮肤下必须连卡底一起接管（`#dailyStickCard{background:var(--card)!important}` + 文字变量化），只改字色会出现浅底浅字或白卡突兀。验收照旧：6 皮肤×7 页文字巡检 4→0 项、163/163、默认皮肤视觉 0.01%。

**坑233·皮肤主题里「主色变黑」会连带打翻所有继承主色/提示色的子元素，必须按父容器批量反白**（2027-01-01 v2.290.0 第 7 套「铅字朱批」活字印刷皮肤）：这版把 `--pri` 设成墨黑（`#16130F`）走单色铅印+朱红批注，`--text-hint` 仍为深褐，结果三处「父容器已反成黑底、子元素还继承深色变量」直接隐形：①顶栏整条改成黑墨报头后，`.today` 里的 `庚辰日` 是 `<span style="color:var(--pri)">`、提示小字是 `var(--text-hint)`，黑底黑字对比度 1.0（7 个页面全中）；②卡标题改成黑带反白后，标题里内联 `color:var(--text-hint)` 的副标（天文实算/月度复盘）仍是深褐压在黑底上 2.21；③刷卡/复制栏：`copy-btn` 被通用收口规则 `body[data-skin] :is(#compareModal ... .copy-btn)` 以 ID 级特异性锁成 `var(--on-pri)`（米白），而本皮肤又把它底改成纸色 → 米白压米白整颗按钮空白；普通 `body[data-skin="x"][class] .copy-bar .copy-btn`（0,4,1）打不过带 `#compareModal` 的 `:is()`（1,3,2），必须补 `#copyBtn` 这种 ID 级选择器（1,4,1）。修法：凡是「整块反色」的父容器（黑报头 / 黑带标题 / 黑底栏），用 `父容器 *{color:浅色!important}` 一次性兜住所有后代，再单独给需要强调的 span 提亮（如朱红浅字）；并跑「7 皮肤 × 7 页」真实浏览器巡检确认 0 项 <3.0（此版首测 9 项→0 项）。另：新增第 7 张皮肤后 T159 的 `keys158`/`cards==7`/`distinct_bg==7` 要同步，且把 cyber 留在数组末尾复用原「跨 Tab 持久化」断言，衣橱里第 7 张用 `grid-column:1/-1` 做宽幅主推卡避免 2 列栅格落单。

**坑234·`npm install --save-dev` 会把钉死的精确版本改成 `^`（2027-01-02 v2.293.0 收尾实测）**：装依赖时用了 `npm install --save-dev terser@5.51.4`，npm 顺手把 `package.json` 的 `"terser": "5.51.4"` 改成 `"terser": "^5.51.4"` 并随提交一起推了上去——**lockfile 没跟着变，CI 的 `npm ci` 会因 package.json 与 lockfile 不一致直接失败**，而且 `^` 让 terser 小版本漂移会改输出字节→内容哈希变化→全体用户白下一轮主包（本项目钉版本的初衷正是为此）。**修法**：装依赖只用 `npm ci`（或 `npm install --no-save`），装完必须 `git diff package.json package-lock.json` 确认零变化；提交前若看到 `^` 出现，先改回精确版本再推。

**坑235·视觉基线的「固定等待」会被模块到货时序打穿（2027-01-02 v2.293.1）**：`tests/visual.py` 截图前只固定等 `4200ms + 2600ms`，而今日页的内容依赖懒加载模块（mod-health/mod-extra）到货——同一份产物在本地连跑两次，today 三个时点一次 1.06% 通过、一次 6.04~7.39% 假红（cn 页 2.66% 始终过）。这正是坑216「时红时绿的检查等于没有检查」的形态：真回归会被当成噪声放过，假红又消耗排查时间。**修法**：截图前先 `wait_for_load_state('networkidle')`，再固定等；并**连拍两张做稳定性校验**（像素差 <0.3% 才认，否则再等 1.2s 重拍，最多 3 轮），把「环境时序」与「布局真的变了」分开。

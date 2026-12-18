# 数据与天文

> 本文件为分域账本，索引与必读集见 [docs/pitfalls.md](../pitfalls.md)。新坑追加到末尾，编号递增。

- **坑79** 天文/数值内核上线必须逐天体对照权威星历——物理不变量（金星距日≤47°/水星≤28°）是免费单测（planetGeo 减号 = 内行星错 11 天）。
- **坑80** 外网星历下载失败时 web_search 权威换座表 + python 复刻双符号对比定案。
- **坑81** mock 档案 ≠ 排盘表单值（fillFormWithProfile 时序）——排盘类验证显式 set 表单再 calc。
- **坑82** 虚岁/周岁/年三元转换点显式注释（startYear=PY+虚岁 = 整体后移 1 年的 off-by-one 源）。
- **坑83** 跨模块星座名统一去「座」尾再比较。
- **坑84** REINJ 断言计数先 rg 实测（想当然计数 = false 吓人但无害）。
- **坑85** 命名 def/call 成对断言（_koujiRender ≠ _kjRender 笔误 rg 计数当场抓）。

**坑155·存档动作的「存了又删」链**（v2.157.2 封印坛归档）：_ftNext 先 _ftSave(d)（hist 已入）再 removeItem 整键——历史归档从未真正留存，终验读回 hist=0 才暴露。链路中间动作全「成功」（save 不抛错、remove 也不抛错）。教训：多步写档链只验「最终读回状态」，每步单独 typeof/不抛错断言都会绿；涉及 remove 的必须带「删前数据去哪了」审计。

**坑156·`tz||8` falsy 陷阱**（v2.160.0 天空档案）：dateJd(y,mo,d,hr,0) 传 UTC 偏移 0 → `tz||8` 把 0 当 falsy 回退东八 8 → 太阳高度错 8 小时（杭州深夜 -82° 算成 13°）。修法=`(tz==null?8:tz)` 显式 null 判定；所有「默认值 ||」模式传 0 时都要过一遍这个坑。
**坑157·`__planetGeo(p,jd)` 的 p 是 PL 元素对象不是数字索引**：传 0 → planetHelio 里 p.a undefined → `reading '0'`，错被引擎 catch 吞成「加载失败」。PL 元素走 `window.__PL[索引]`（调试钩子已挂）；批量黄经优先看有没有现成挂载接口（calcChart 未挂 window，`_chartCalc` 挂了但绑死出生时刻，逐日行星黄经只能 `__planetGeo(__PL[i], jd)`）。
**坑158·回归/周期扫描的「多谷漏采+滚窗雪球」**：粗步长跨过真谷（木星 30 天步把 2032 真谷漏采、误选 2044 假谷 1.2°）；fine 段循环边界用被更新的 best.i → 边界随 best 前进滚窗 55 天假象。修法=**首过检测**：diff 首次 <4° 即进回归带→带内 ±20 天 2 天步粗扫+±2.5 天 0.25 步细扫，两段边界用固定局部变量不回写；短周期天体（月亮 13°/天）首过步长必须 ≤1 天，15 天步必漏。物理锚：朔差 1.8°/土星回归 2038-09/木星逆行回归 2032-05 全对账。
**坑159·并行会话撞仓库**：push rejected 才发现远端有另一条会话的 commit（版本号还撞车）。处置=rebase（不覆盖别人工作）+我方版本号顺延到 160+commit 消息 amend 对齐；**push 前先 fetch 看远端最新版本号再 bump**，撞号检查进习惯。

**坑160·城市 idx 双表错位**（v2.165.0 一致性互验抓出）：看星卡 cityOf 用自维护 53 城 _SKY_CITIES 旧顺序表，select/chart_v1/排盘全是 CITIES（226 城）idx 语义——v2.129.3 城市库重做后 50/226 错位（杭州 idx7 读到武汉），alt/az 可差 9°，存活 4 个月无人察觉（视觉合理不报错）。根修=删 _SKY_CITIES、cityOf 改走 window._chartCities 单源（坑107 铁律再证）；**同 idx 多表并存=定时炸弹**，新卡要城市一律 _chartCities。互验手法：源码 python 两表逐城对账（顺序+坐标）+运行时三方对账（手工复算公式/卡A显示/卡B视角）。

## 坑175~177（2026-12-18 解命增强双刀日）
- **坑175 字段语义同名异义**：大运 list 的 `ganShi` 字段是**十神名**（"偏印"）不是干支——取运干必须用 `cur.gz.charAt(0)`。教训：复用既有数据字段前 rg 构建行确认语义，别按字段名望文生义
- **坑176 顶层 const 未挂 window**：`WUXING_GAN` 是顶层 const（非 window 属性）——`window.WUXING_GAN` = undefined，条件 `window.X&&window.Y` 静默 false →整段功能无渲染零报错。教训：跨函数用顶层常量直接裸标识符引用（同文件同作用域），别加 window. 前缀；条件判断只依赖真正用到的变量
- **坑177 python 拼接点分号误停**：往 JS 行尾插 `+_chem`，kend=find(';') 停在 style 属性字符串内的分号（`font-size:12px;+_chemline-height` →串断+未定义变量）。教训：往模板串行内插值时锚定「行尾完整字面」（如 `'+opp;\n`）而非 find 分号；patch 后产物 rg 插值串上下文核对。另：python 修块只 print 没写盘=修一半（assert 过≠落盘，替换块必须以 write 收尾）

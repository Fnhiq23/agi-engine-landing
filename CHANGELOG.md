# 变更记录（CHANGELOG）

格式遵循 Keep a Changelog 精神；版本为参考实现版本，协议版本独立（`MEM/1.0`）。

## v5.46 — 六西格玛人性化测试优化：DMAIC 量化 CTQ / 触控人体工学 / 最小字号下限

### 方法（DMAIC）
新增 `internal/e2e/v546-sixsigma-ux.py`，把「首次进入 → 20000 字长文 → 10 套办公模板 → 书影深度广度 → 14 tab 全组件 → 接口契约 → 生产产物」映射为 10 项 CTQ，逐机会统计缺陷数、DPU、DPMO 与 σ 水平（含 1.5σ 偏移），输出帕累托排序，纳入 CI 作为控制阶段。

### 基线 → 改善（移动 390×844 DPR3 + PC 1440×900）
- **总体**：104 缺陷 / 1100 机会，DPMO 94,545.5，**σ 2.813** → 0 缺陷，**σ 6.0**
- **CTQ-02 触控人体工学**（55→0，σ 2.693→6.0）：社交 50 个官方文档链接仅 12px 高、治理「授权/撤销」宽 30px、官网链接高 14px、「我已按官方流程连上」按钮不足 36px，统一抬到 ≥36×36px 可点区
- **CTQ-03 文字可读性**（41→0，σ 2.86→6.0）：移动端 9px/9.5px/10px 极小字（含 SVG 文本、内联 10px 声明、本机目标面板继承字号）统一抬到 ≥10.5px
- CTQ-01/04/05/06/07/08/09/10 全程 0 缺陷、σ 6.0：首屏 ≤2 点击 / ≤2s、零溢出与零浮球重叠、键盘态单行无裁、长文进度/停止/检查点、PPT 模板 SHA 区分与尾部覆盖、书影 120 上限 12 分页、14 tab 交互、接口与生产构建证明 37 产物哈希一致 + Ed25519 验签

### 口径校正
`v544-ai-engine-audit.py` 补记 `.chat-longform-progress` 进度提示；`v546` 沿用 mock 合成正文不判 `no-anchor`、Excel 结构化矩阵不适用顺序正文尾部覆盖、成书字段 `bodyChars` 的既有口径。

## v5.45 — 产品负责人全平台深度广度验收：生产可验证性 / 接口契约 / 应用页面 / 全组件交互

### 方法
新增 `internal/e2e/v545-product-fullchain.py`，把「首次进入 → 20000 字人工智能整体解决方案 → 10 套办公模板 → 书影深度广度 → 14 tab 全组件交互 → 接口契约 → 应用页面 → 生产产物」串成一次可复现验收，移动 390×844 DPR3 与 PC 1440×900 双端同步跑；生产基准覆盖 18 个静态/元数据端点、32 个只读 GET 契约、2 个 POST 语义路由、37 个构建证明产物哈希与 Ed25519 签名验签。

### 发现的问题与修复
1. **生产可验证性缺口：`platform/index.mjs` 源码根落后于实际运行产物**：运行时包含 v5.30 进程级 SLO 指标（uptime/RSS/heap/事件循环延迟），源码根缺少实现，导致 `/build-attestation.json`（对源码根签名）不覆盖真实运行的控制面代码。把运行时实现同步回源码根，两者 SHA 一致，构建证明覆盖真实运行代码。
2. **推广页 `/promo.html` 每次打开都产生 `/api/event` 404 console.error**：推广页把匿名埋点直接 POST 到同源 `/api/event`，而自托管运行时不提供远端聚合网关接口。改为本地/自托管演示门控，同源静默跳过；显式配置 `AGI_BACKEND_BASE` 或 `AGI_REMOTE_PROBE=true` 时恢复上报到聚合网关。同步运行时副本。
3. **静态站点源码与线上 SEO 元数据漂移**：`faq/pricing/privacy/refund/terms/transparency/verify.html` 运行时版含 `theme-color`、`og:*`、`description` 增量，源码根缺失；`llms.txt` 相反（根新增 MEM/1.0 规范链接而运行时缺失）。双向同步，源码与运行时静态页面一致（`index.html` 保持 GitHub Pages 官网首页与自托管应用入口的部署形态差异，非缺陷）。

### 验证
- `v545-product-fullchain.py` 移动/PC 均 **0 问题**：18 静态端点 200、32 GET + 2 POST 契约合规、37 产物哈希 0 漂移、Ed25519 验签通过、三份 HTML 同步、14 tab 展开态真实交互 0 失败、静态页 0 横向溢出 / 0 pageerror / 0 console.error、平台控制面 4 个生产入口可用。
- 20000 字全链路双端同步复测：21866 字 / 11 轮、10 套模板（PPT 138 vs 149 页、尾部覆盖 100%）、由长文成书 1245 字、120 部上限 / 12 张每页、localStorage 243KB、0 运行时错误。
- 新增 `v545-product-fullchain.py --skip-chain` 纳入 `ci-all.sh`（20000 字全链路由 `v544-ai-engine-audit.py` 覆盖）。

## v5.43.2 — 大厂 AI 工程师全链路审计：导出保真度 / 算力大脑遥测 / 漂移判定口径

### 方法
以「首次进入 → 20000 字人工智能整体解决方案 → 10 套办公模板 → 书影深度广度」为路径，新增 `internal/e2e/v544-ai-engine-audit.py`（移动 390×844 DPR3 + PC 1440×900），从 AI 工程视角验证：主题锚定注入覆盖、NCB 任务分类/扇出/胜出节点/在线学习步数、低信息查询检索守卫、OOXML 合法性与尾部内容保真、长文成书/高清书影内容承载、120 部上限与 localStorage 体积、零 pageerror/console error。

### 发现的问题与修复
1. **PPT 两个模板产出字节完全相同（模板选择无效）**：`brief` 与 `sectioned` 在 21866 字长文下产出同一 SHA `6346239c...`、同为 60 页。根因是无 Markdown 标题时 `sectioned` 不插入过渡页，且 60 页硬上限静默截断约一半正文。修复：无标题时按每 6 段合成「第 N 部分」过渡页；上限提到 240 页并在超限时显式提示，不再静默丢内容。修复后 `brief` 138 页、`sectioned` 149 页，SHA 不同，尾部内容覆盖 100%。
2. **Excel 章节矩阵 / 统计总览在无标题长文下退化为单行「正文」**：按每 6 段合成逻辑章节，分布统计不再塌缩。
3. **主题漂移判定对未完稿误报**：真实免费池 2293 字正文 6/6 要点覆盖、0 偏题窗口、0 复述，却因末尾聚焦单一章节被判 `drift-visible`。`topic-drift-lib.py` 判定改为长度感知：尾部锚点稀疏只在完整长文（≥8000 字）或伴随偏题窗口时判漂移；完整长文仍按原严格阈值。

### 验证
- 新增 `v544-ai-engine-audit.py` 已纳入 `ci-all.sh`，移动/PC 均 **0 AI 问题**：21866 字 / 11 轮 / 锚定注入全覆盖 / NCB `segment`+`fanout`+`pTop`+学习步数增长 / 低信息查询 0 次检索而时效查询正常 / 10 套模板 OOXML 全合法且尾部覆盖 / book 1245 字 / 120 部上限 / localStorage 243KB / 0 pageerror。
- 真实免费池 6000 字目标探针：2293 字 / 53.8s / 6/6 要点覆盖 / 0 偏题 / 0 复述 / `stable`（免费池供给波动属上游限制，完整 20000 字仍依赖检查点续写）。
- `v541-office-export.py`、`v542-ui-audit.py` 等既有关键回归保持通过。

## v5.43.1 — 真机截图反馈定点修复：悬浮球遮挡 / 页脚底栏重叠 / 键盘输入裁切 / 会话列表 / 联网检索相关性

### 真机截图复现并修复
1. **「继续对话」胶囊 + 后台任务 ◷ 圆形按钮遮挡「发送」**：复现测得 `#csRestoreFab` 与 `#chatSendBtn` 重叠 1820px²、`#bgtFab` 重叠 1221px²。新增 `positionFloatingFabs()` 动态把两枚悬浮球抬到输入行上方并垂直错开 54px；键盘弹起时自动隐藏，核心输入/发送控件零遮挡。
2. **页脚与固定底栏重叠 / 输入行被底栏盖住**：`footer` 与 `.bottom-nav` 重叠 68px×375px；隐藏页脚后暴露出输入行落入底栏的问题，改由 `#screen-app` 底部预留 80px 安全区，三者互不重叠。
3. **键盘弹起时输入框 placeholder 换行被裁**：`html.kb-open` 下隐藏低频工具按钮、收紧按钮与内边距，textarea 可用宽度 117→159px，单行完整显示「问我任何问题…」，垂直零溢出。
4. **会话列表彩色 emoji「⬇」与空会话堆积**：导出箭头改线性 SVG；`.sess-act` 触控 ≥36px；`sessNew()` 复用空会话并清理历史空会话，列表不再刷屏「新对话 · 0 轮」；选中态由红改冷蓝。
5. **联网搜索把「您是谁 / 你」当检索词导致答非所问**：服务端新增 `isLowInfoQuery()` 跳过无检索价值短句/代词/寒暄/身份问句，`webQueryOf()` 剥离指令前缀，`relevantWebResults()` 按二元词gram剔除「你 (nǐ) _百度百科」等与提问无关的词典条目；实机不再出现拼音词典垃圾来源。

### 验证
- 移动 375×812 DPR3 定点复现：悬浮球/底栏/页脚/输入行重叠 **0**，键盘弹起态 textarea 单行无裁切，0 pageerror。
- 三份 HTML 同步闸门 S1–S5 通过；`node --check` 服务端语法通过。

## v5.43 — 产品负责人全组件走查：14 tab / Safari 内核 / 像素级对比度 / 长文抗抖 / 零控制台噪声

### 方法
以「首次进入 → 引导 → 14 个 tab 每个组件 → 20000 字长文 → 分页 → 10 套办公模板 → 剧场书影深度/广度」为路径，新增三套可复跑闸门：
- `internal/e2e/v543-component-walk.py`：14 个 tab 全量审计 + 顶栏抽屉/找功能/语言/底栏/折叠/断点续写提示条/剧场详情栅格逐组件交互；复用 v542 同一套触控/对比度/溢出/截断判定，支持 `--engine chromium|webkit`。
- `internal/e2e/v543-pixel-contrast.py`：真实截图逐字像素采样（前景取字形核心 2%、背景取裁剪区主色），按 WCAG AA 大字/小字阈值判定，替代 CSS 近似。
- `internal/e2e/v543-real-upstream.py`：真实免费聚合池 20000 字端到端实测（字数、首字、轮次、分页、检查点清理、0 pageerror）。
- `v542-ui-audit.py` 扩展 `--engine webkit`（Safari 27.2 内核）与 `--out`；沙箱内安装 WebKit 系统依赖后真机模拟可跑。

### 解决 v5.42 的 5 条诚实边界
1. **免费池高峰抖动 / 长任务需留前台**：新增 `LongformGuard`——生成期间 Screen Wake Lock 屏幕常亮（不支持静默降级）、每轮落盘 `localStorage` 检查点（刷新后可一键「继续续写」，完成自动清理）、标题栏实时字数/轮次进度、轮级失败 3 次指数退避换道重试。
2. **Playwright Chromium 非真 Safari / iOS 聚焦放大未测**：启用 Playwright WebKit（Safari 27.2 内核）跑 14 tab 组件走查；各页可见输入框计算字号均 ≥16px，无 iOS 聚焦放大风险；发现并修复 Safari 独有背景色 bug（见下）。
3. **对比度为自动近似**：改为真实截图逐字像素采样，初始检出 114 处被 `opacity` 叠暗的 CSS 近似漏检项；加 `ui543fix` 像素修复层后 **304 项全过、0 违规、0 console error**。
4. **5 条后台探活 console error**：新增 `__AGI_NO_REMOTE_PROBE__` 本地/离线演示门控（localhost/127.0.0.1/file: 且未显式指定后端时生效），覆盖支付链接/埋点/订阅/推荐/模型状态/结算能力/算力网络排行榜/平台控制面 3 个需鉴权接口 + 静态跨域 preconnect 改为条件注入；首屏与 14 tab 全程 console error = 0。显式设置 `AGI_BACKEND_BASE` 或 `AGI_REMOTE_PROBE=true` 恢复全部远端探活。
5. **剧场详情按钮自然换行 3+2+1**：移动端改 2 行 × 3 列等宽栅格（105×42，零溢出），PC 保持自然弹性。

### 全组件新发现并修复
- **知识库 Safari 独有对比度 bug**：未激活的 `.kb-seg-btn` 在 WebKit 下回退到 `ButtonFace rgb(192,192,192)`，白字对比度 1.82:1（Chromium 无此问题）→ 显式深色背景 + 亮字，双引擎一致。
- **首页 10 个 28px 小按钮**：`复制进度` / `打开完整清单` / `新对话` / `保存记忆` / `升级 Pro` / `积分商城` / `算力网络` / `神经织物` / 治理关闭 `×` → 移动 ≥36px、PC ≥26px（含高优先级 `#screen-app` 规则覆盖）。
- **Pro 页 6 个 12–14px 高法律/支付链接**：Privacy Policy / Terms / Refund / FAQ / PayPal.Me / Claim → 改为 inline-flex ≥36px（移动）/≥26px（PC）。
- **平台控制面 `/metrics` 链接 12px 高** → ≥36px（移动）/≥26px（PC）。
- **断点续写提示条**：新增 `#longformResumeHost`，续写按钮 36px、关闭 × 36px，移动端 toast 不遮挡。
- **真实上游 20000 字抖动中断**：免费聚合池连续多轮全失败时 `drive()` 立即 break 且无条件清空检查点，导致 4954 字进度丢失。→ 增加连续失败轮 3 次冷却续轮（每次 4s 换道），且未达目标 85% 时保留检查点并显示「继续续写」提示条，达标才清理。
- **本地演示门控与平台鉴权冲突**：拦截 `/api/cp/*` 时未放行携带 `x-agi-admin-token` / `x-agi-admin-session` / `Authorization` 的请求，导致平台控制面填令牌后 F8–F13 回归（58 PASS / 8 FAIL）→ 带凭据请求一律放行，v518 恢复 66 PASS / 0 FAIL。

### 验证（CI-ALL-PASS）
- 组件走查：Chromium 移动 0 / PC 0；WebKit（Safari 27.2）移动 0（14 tab 全量）。
- 像素级对比度：304 项 0 违规、0 console error；JS 语法与三份 HTML 同步闸门通过。
- 完整链路：移动/PC 20000 字 → 21 页分页 → 10 套模板真 OOXML 下载校验 → ZIP → 剧场 120 部广度与影厅；详见 `internal/reports/v543-ui-pass.md`。

## v5.42 — 大厂 UI 走查：首屏 CTA / 触控标准 / 对比度 / 导出面板 / 书影空态

### 方法
新增 `internal/e2e/v542-ui-audit.py`（移动 390×844 DPR3 + PC 1440×900，真实落地页路径）：自动审计对比度（WCAG 相对亮度，含渐变背景取色）、触控目标（移动 ≥36 / 桌面 ≥26）、横向溢出、无省略号硬截断、文本对比、pageerror / 失败请求；串起首次进入 → 4 个核心 tab → 20000 字 → 分页阅读 → 导出面板 10 套模板逐个下载校验 → 剧场深度（成书/章节展开/搜索/筛选/高清书/影厅）→ 广度（120 部 / 分页 / 末页）。

### 发现并修复（12 项）
1. **移动端落地页主 CTA 掉出首屏**：路线图排在 CTA 之前，CTA 在 y=1057（视口 844），首次进入看不到「开始试用」。→ CTA 组上移到价值胶囊之后、路线图之前；移动端 hero 紧凑化（logo 64 / 标题 24 / 胶囊更小），CTA 现在 y=257 首屏正中；PC 同时受益。
2. **PC 落地页页脚与构建徽标重叠**：`.landing-footer` 绝对定位 bottom:24px → 改文档流 `margin-top:12px`。
3. **导出面板输入框深色白字**：全局暗色 `input` 样式穿透白底弹层（bg rgb(59,59,59) / 白字 / 16px）。→ `.oe-box .oe-input` 强制白底深字；并保留 16px 防 iOS 聚焦放大（记为已知设计取舍）。
4. **剧场详情 emoji 豆腐块**：`📖 高清书` 在无 emoji 字体环境渲染成 □。→ 换几何符号 `◈ 高清书 / ▶ 高清电影 / ↓ 导出成书 / ▣`。
5. **高清电影分镜帧文字压住页脚免责声明**：framePng 允许 12 行（y=1002）压到 1020 的免责行。→ 上限 10 行 + 末行省略号（长章节以书为准）。
6. **空书架首屏被无效控件占满**：0 部作品时仍渲染搜索框 + 8 格分类宫格 + 筛选折叠，空态 CTA 被挤到第三屏。→ 无作品时隐藏筛选栏；首屏直接给「＋ 创建第一部作品 / ✦ 从最近对话生成一部书」（CTA 在 y=351）。
7. **quickbook 直接用指令当书名**：标题「请写一篇20000字的人工智能整体解决方案…」、封面字「请写」。→ 清洗写作指令前缀并按首句截取，标题变「人工智能整体解决方案」，封面「人工」。
8. **顶栏触控目标 26-34px**：☰ / ＋ 28px、找功能 32px、⋯ 34px（含 chat-view 压到 26-28px 的规则）。→ 移动端统一 40×40 圆形。
9. **聊天输入行图标 32×36 / 快捷胶囊 30px / 长文分页按钮 30px / 消息操作条 30px / 反馈 👍👎 33px / 导出关闭 31px**：→ 图标 36×40、胶囊与操作条 ≥36、分页器 40、关闭 40。
10. **剧场筛选 26px、分页器 28px、下拉 28px、章节 summary 28px、checkbox 行 17px**：→ 筛选/下拉 ≥36、分页器 36、章节标题 40、checkbox 行 36。
11. **对比度不足**：`当前阶段·已交付` 白字/亮蓝 2.14、`↓ 回到底部` 白字/亮蓝 2.14 → 深色字 `#04121d`（10.4:1）。
12. **toast 遮挡顶栏**：移动端 `.ui-toast-wrap` 固定在 top:14px 覆盖顶栏/搜索 4 秒 → 移动端移到底部导航上方（bottom:86px）；关闭按钮 36×36。
+ 章节阅读正文 12.5px → 14px / 行高 1.9；Excel「统计总览」章节数与明细表口径统一（无标题正文计 1 章）。

### 真实上游验证（免费聚合池）
- 移动 390×844：21,736 字 / 16 轮 / 326s / 首字 19.5s / 分页 21 页 / 0 pageerror / longtask 3 次 max 348ms。
- PC 1440×900：22,034 字 / 89s / 首字 9.6s / 分页 21 页 / 0 pageerror / 0 console error。
- `v542-ui-audit.py` 双端 problems 0（PC 0 / 移动 0）；10 套模板下载全通过（Word 5 / Excel 3 / PPT 2，docx 46 段 80KB、xlsx 45 行、pptx 60 页）+ ZIP 8 文件；120 部广度 12/页、末页可翻。
- 全量回归 `internal/tools/ci-all.sh` → **CI-ALL-PASS**（含 v542-ui-audit）。顺带修掉 4 个 e2e 的稳定性问题（内部测试脚本，不入库）：v532/v533 上游 `relay-unavailable` 瞬时失败加一次重试；v534/v533 固定端口改为避开 32768-60999 ephemeral 范围的动态探测；v536-mock-pool 的正文由「同句 repeat」改为 60 句独立句按段错位取用，避免被 v5.41 复读守卫判成原地绕圈而重试（v538 分段计数由 [4,4,4] 恢复为 [2,2,2]，guardRetries=0）。

### 诚实边界
- 免费池在高峰期时延抖动大（同日移动 326s vs PC 89s，首字 9.6-19.5s），长任务需保持页面在前台。
- 移动真机走查为 Playwright Chromium（iPhone UA/DPR3/触屏），非真实 Safari；iOS 输入聚焦放大、Safari 15 以下特性未测。
- 对比度为自动近似（渐变取首个色标、半透明按合成色），非像素级截图取色；west 徽章等人工复核。
- 沙箱内 `agi-gateway.gewu-quote.workers.dev` 证书校验失败导致 5 条后台探活 console error（真实网络环境视 DNS/证书而定），不影响主链路。
- 剧场详情按钮仍按自然换行（3+2+1），未做两行栅格重排；分类宫格在非空书架仍占首屏 ~240px（有内容时属主交互）。

## v5.41 — 跨轮主题锚定 + 复读守卫 + 办公导出中心 + 书影首次体验

### 发现的问题（真机 / 浏览器实测）
1. **跨轮接力的主题漂移**：v5.40 的 20000 字基线（6 轮 × 4 段，21,826 字）实测尾部锚点密度 0.0、anchorLost（章节锚点丢失率）1.0、近重复 64.8%、重复句 45.7%、主题相似度斜率 -0.0026 → drift-visible。原因：段级有章节提示，但跨轮重新开始时模型只看到「上文结尾 600 字 + 原始要求」，全文主题/章节骨架/已写章节丢失，越写越像另一篇。
2. **章节映射跨轮回退**：`chatRelaySegmented` 用上一轮结尾 600 字当偏移基数 → 第 2 轮起始终映射到第 1 章，导致回写已写章节、章节顺序打乱。
3. **模型原地复读**：单段内 16-gram 自重复率高（同一句反复），或段落大量复述已写内容，v5.40 直接拼接交付。
4. **Excel 导出字符串单元格为空**：xlsx 的 inline string 缺 `t="inlineStr"`，Excel/openpyxl 读到空文本（实测 rows 有、章节/内容全空）。
5. **剧场首次进入空书架无入口**：空状态文案说「或从对话生成章节」，但「从对话生成」按钮藏在新建后的管理折叠里，用户点不到；新建作品后详情在长 hero 之下不在视野内；无章节时续写区默认折叠。
6. **高清电影只静默下载**：剧场点「🎬 高清电影」只下载 HTML 文件，页面无播放器、无可见反馈（用户以为没反应）；高清书同样无可见提示。

### 修复
- **跨轮主题锚定**（前端 `drive()` + 服务端分段锚定）：round>0 注入【主题锚定】（全文主题 + 必须覆盖的要点）、【章节骨架】（按已写进度映射当前章节 + 已写/待写章节 + 下一章节）、【写作约束】（不复述、每段 2 个具体场景/数据/步骤、非末章不写收尾语）；服务端透传 `writtenChars` 并按已写字数映射章节（修复回退），抽主题前剥离 `[系统时钟…]` 前缀，接力轮只投喂【原始要求】。
- **复读守卫**：`segSelfDup`（段内 16-gram 自重复率 > 0.25）与 `segDupRatio`（与已写内容重复 > 0.40）触发一次换角度重写（anti-repeat note），`segments.guardRetries/dupPeak/selfPeak` 可观测；最多每段多 1 次调用。
- **办公导出中心**（消息操作条「⬇ 导出」）：9 格式 × 模板——Word 5（研究报告/商务方案/简洁文档/学术论文/备忘录·周报）、Excel 3（逐段清单/章节矩阵/统计总览）、PowerPoint 2（标题要点/分章过渡）、PDF（打印另存，不伪造字节）、Markdown/HTML/TXT/CSV/JSON；新增「打包全部格式 ZIP」（8 文件）；xlsx 补 `t="inlineStr"` 修复空单元格；导出文件全部本机生成、零上传。
- **剧场首次体验**：空状态给两个可点入口（＋创建第一部作品 / ✦从最近对话生成一部书，标题取最近提问、章节取最近问答）；新建作品后自动滚到详情；无章节时管理区默认展开，空章节提示直接给「从对话生成章节」「写第一幕」按钮；点「高清电影」立即在本页弹出高清影厅（可切幕/自动播放/保存帧/录 WebM）并同时下载影厅 HTML；高清书下载时给出可见 toast 反馈。

### 验证
- `v541-theater-ux.py`（移动 390×844 + PC 1440×900，真实落地页路径 → 对话 → 剧场）：空状态 CTA、从对话成书、续写、新建、搜索命中/无结果、17 部作品分页（12 条/页）/末页/题材筛选、详情、高清书（HTML ~2.5MB 下载）、高清电影（影厅弹出 + HTML ~2.6MB）全部通过，0 problems、0 pageerror、0 横向溢出。
- `v541-longform-flow.py`（移动 + PC，mock 上游确定性）：20000 字 11 轮多轮接力 21,866 字完成；消息操作条出现「⬇ 导出」→ 面板 → Word「学术论文」模板 46 段 80KB → 全格式 ZIP 8 文件 726KB；240/240 请求带 `[主题锚定]` + 章节骨架，7 个章节全部出现（引言→现状→架构→落地路径→风险→治理→结论）。
- `v541-office-export.py`：16/16（5 Word + 3 Excel + 2 PPT + 5 文本 + ZIP），全部为真 OOXML/真 ZIP。
- 版本串升级 `rust-core-v5.41-anchor-guard`（13 处 e2e 断言同步）。

### 诚实边界
- 匿名免费池每日 30 条回复（UTC 00:00 重置）；UTC 23:38 时额度已用尽，真实 20000 字复测需等 08:00 CST 后复采（v5.40 已在真实上游跑通 22,087/23,083 字，本轮锚定机制由确定性 mock 协议断言 + 真实基线对照验证）。
- 跨轮锚定仍依赖每轮「上文结尾 600 字 + 原始要求 + 骨架」，不是全文重喂；模型对约束的遵守程度需真实上游指标复核。
- 书影「广度」本机上限 120 部（localStorage 防爆）；百万级目录需接服务端分片 provider（契约已有，未内置真实海量数据，不伪造）。
- 录制 WebM 依赖浏览器 MediaRecorder（Chromium 支持）；iOS Safari 不支持则退回「下载高清帧」。

## v5.40 — 长文接力（Long-form relay）：真机 2 万字一次跑通 + 分页阅读

### 发现的问题（真机 20000 字「人工智能整体解决方案」实测）
1. **20000 字在 v5.39 直接断在 1/4 段**：`chatSegPlan` 把 20000 字压成 4 段、每段 5000 字 → 段需求 `needTok=7064` 无任何节点能接（maxOut≤4096），且 5000 字远超单段 10.5s 时限 → 实测 27s 只吐 792 字、`segments.completed=1/4`、`shortSuspect=true`。
2. **前端拿不到分段元数据**：`SelfLLM.chatStream` 返回对象丢弃了 done 帧的 `segments` / `longform` / `finishReason`，来源卡「分段续写 x/y 段」永远不显示。
3. **>2 万字虚拟块嵌套滚动**：旧虚拟滚动每块 2000 字塞进 320px 高、`overflow:auto` → 实测块内容高 2124px，外层滚到块即被内层滚动卡住（移动端几乎不可读）。

### 修复（第一性原理：单次请求有时限 → 长文是多个可交付单元的流水线）
- **服务端定长分段**：`per` 固定 450（不再随目标膨胀）、单次最多 `segMax=4` 段，`total=ceil(raw/per)`、`more=max(0, raw - n*per)`；`done.segments` 增 `total/raw/more/partial`，`done.longform{targetRaw,totalSegs,deliveredChars,moreChars,partial}`；部分交付不误报 `shortSuspect`；段预算 `per×2+160`（450→1060，留余量）。
- **请求扩展 `targetChars`**（50–20000，优先于 prompt 正则；接入缓存键与 `chatBoostMaxTokens`）：续写轮由前端显式给剩余目标，避免提示词里的历史数字污染。
- **前端多轮接力**：`done.longform.partial && moreChars>0` 时自动续写下一轮（每轮独立请求，带「上文尾 600 字 + 原始要求 + 剩余目标」），最多 24 轮；单轮失败重试 1 次；停止即固化；进度行 `.chat-longform-progress` 实时显示「第 k 轮 · 已写 X / 约 Y 字」；完成后来源卡标注「长文接力 N 轮」；`chatStream` 透传 `segments/longform/finishReason/cached/brain`。
- **分页阅读**（`LongContext.virtualHtml`）：>2 万字改为 `.lc-paged` 每页约 1200 字（按换行回退切页）、高度自适应、上下翻页按钮；无嵌套滚动；旧 `lc-window` 结构保留兼容既有测试。

### 真机实测（本地 3000 发布版 v5.40，真实上游）
- 移动端（390×844 / iPhone UA / touch）：输入「请写一篇20000字的人工智能整体解决方案」→ **6 轮 / 23,087 字 / 84s**，首字 1.4s，0 pageerror，长任务 2 个（≤~350ms），落盘一致；>2 万字自动进入分页阅读（21 页）。
- PC（1440×900）：同题 → **6 轮 / 22,833 字 / 109s**，首字 1.4s，0 pageerror，UI 复位正常。
- 停止路径（真机 7s 点停止）：保留 1,177 字并落盘，不再增长，按钮复位；来源卡/内容无丢失。

### 验证
- 新增 `internal/e2e/e2e-round-v540-longform-relay.py` **30 项 ×3**（API：20000 字第 1 轮 4×450 / 总 45 段 / more=18200；targetChars 优先；800 边界 partial=false；500 单段；缓存隔离；全失败诚实；浏览器：20000 字 11 轮 21,866 字达标、进度轮次≥5、落盘一致、分页无嵌套滚动且可翻页、停止固化不再增长）
- 回归：v534 13、v535、v536 21、v537 18、v538 11、v538-single 28、v539 26、round54 37 全绿；`ci-all.sh` 纳入 v540。

## v5.39 — 神经网络算力大脑（Neural Compute Brain · 统一所有算力问题/供给/免费池）

### 第一性原理
- 算力的本质不是「有多少台机器」，而是**在时限内把任务特征匹配到能完整交付的节点**。
- 慢、失败、429、闲置、长文截断、配额耗尽、排队、恢复、分层/并行/兜底/分段——都是同一个**预测-决策-反馈回路**的不同侧面：`任务特征 × 节点状态 → 注意力概率 p（能否按时完整交付）→ 执行器反射 → 结果反馈 → 在线更新权重`。
- 因此把「算力问题、算力供给、免费算力池」统一进一个可解释、可学习、可观测的模型，而不是各自打补丁。

### 模型（server.mjs `NCB` / `ncb*`）
- **输入层**：任务画像 `chatTaskProfile`（cls=short|standard|longform|segment；wantChars/needTok）。
- **键/值（节点状态特征 7 维）**：`capacity / speed / stability / quota / fresh / fit / role`（由既有 EWMA、成功率、令牌桶、冷却、适配度实时派生）。
- **注意力输出**：`logit_i = log(v5.36/v5.37 先验得分_i × 适配度_i) + residual_i` → softmax 概率 `p_i`、熵 `entropy{bits,norm}`、预测 `predLatMs / predOk`、首选 `winner`、路由 `route(fanout|layered|single)`。
- **在线学习（确定性、可塑性）**：每次结果反馈 `ncbObserve` 以 `target−p` 的梯度更新 `weights[cls][feature]`（7 维）与节点级 `bias[cls][node]`（`lr=0.06`，`±residualCap=0.35` 封顶）；成功提升、失败/截断/短输出惩罚、冷却节点退出概率集、恢复后回升。先验为行为克隆教师，初始权重全 0 → 未学习时排序/结构**与 v5.36/v5.37 完全一致**（向后兼容）。
- **执行器反射（安全反射，学习不可关闭）**：v5.37 fan-out + 令牌桶、v5.36 分层/兜底/永不停补、v5.38 分段续写全部保留；大脑不改 capable 集合、不改令牌/冷却/兜底语义，只做残差修正、预测、可解释与前端统一输出。
- **诚实边界**：感知机级小型注意力打分网络 + 确定性在线梯度，**不是 LLM/AGI/自主意识**；不创造算力、不增加免费配额、不绕过限流；`honesty` 字段随接口自描述。

### 观测与前端（为前端解决所有算力问题）
- `GET /api/chat/stream` 新增 `brain`：`dims / weights / bias / learning{steps,outcomes,top1Hits,accuracy,lossEwma,latencyErrEwma,decisions} / decision{cls,entropy,route,winner,probs[]} / lastTrace / lastObs / recent[]`；`pools[]` 每节点新增 `brain{p,score,residual,predLatMs,predOk}`；`done` 帧新增 `brain` 快照。全部匿名 `n1..nN`，脱敏 `lastTrace`（内部池 id 绝不外泄）。
- 前端「算力大脑」面板（`cortexCompute`）：本机超图离线候选 + 后端 NCB 实时态（决策任务类/路由/熵/首选、每节点概率/预测时延/预测成功率/残差、学习步数/loss/命中率、执行器并行/分层/兜底/就绪/闲置），并渲染纯 SVG DOM 大脑拓扑（输入层 → 节点神经元 → 执行器反射，无 innerHTML）。修复前端异步取址作用域缺陷（`base()` 不在作用域导致旧追加静默失败 → `typeof` 守护 + 相对路径）。

### 专项验证（internal/e2e/e2e-round-v539-neural-compute-brain.py，25 项 ×3 全绿 + 并入 ci-all）
- 结构：model/dims/初始权重 0/统计 0；概率 Σp=1 且 熵=−Σp ln p 一致；每节点预测与 7 维特征齐全；路由 fanout/首选可解释；无内部 id/品牌泄露
- 闭环：done.brain（node=n1/pTop/route/cls）；学习 steps/loss/权重偏置非零；top1 命中；lastTrace 已脱敏
- 协同：800 字分段 → done.brain.cls=segment + weights.segment 独立更新（weights.longform 保持 0）；关闭分段单段 800 字 → cls=longform + 长文预测 1.25× 外推
- 可塑性：p1 失败 → bias.n1<0 且冷却时退出概率集；冷却恢复后再成功 → bias.n1 由负转正（双向可塑性）；loss/latErr 统计递增
- 前端：版本串/面板容器/顶部文案/SVG 构建/安全取址；Playwright 实测面板渲染（19 text/10 circle、无 pageerror）
- 回归：v534 13 / v535 11 / v536 21 / v537 18 / v538 11 / v538-single 28 全绿；CI-ALL-PASS

### 线上实测（本地 3000 发布版 v5.39，真实上游）
- 短问 738ms ok=true：winner=n2，steps=1，loss=0.09；550 字长文 4.87s ok=true 1093 字 segments=null：cls=longform、winner=n2、pTop=true、steps=2、loss 0.0825、latencyErr 0.377；6 池 probs 归一（0.258/0.25/0.153/0.127/0.112/0.101），无 addr/key/brand 泄露；前端面板异步追加成功并渲染大脑 SVG。

## v5.38 — 分段续写入池（长文根治 · 与常态并行扩容协同）

### 根因与做法
- 长文失败根因（v5.36 实测）：免费上游单节点 8~9s 内吐不完 800 字以上，单次请求超时前拿不齐 → 无论怎么调度单点都接不住。
- **分段续写（v534 方案 P2 落地）**：`chatSegPlan()` 从字数要求取原始字数，≥`segTrigger=600` 时拆段（每段 `segChars=450` 字，最多 `segMax=4` 段），**每段作为独立任务入聚合算力池**（`chatRelaySegmented` 逐段调用 `chatRelayRace`）——自动复用 v5.37 常态并行扩容、令牌桶护栏、冷却/429 降级、fallback 兜底。
- **段间连贯**：第 k 段 prompt 带「第 k/n 段 + 原始要求 + 前文结尾 240 字」，只输出本段正文；段间 `\n\n` 拼接；每段完成即推 SSE delta（前端流式/守卫照常），done 帧带 `segments{count,completed,per,failed}`。
- **与闲置算力协同**：段任务负载小（`segOf` → needTok = per×1.4+64，例 400 字段 624），v5.36 长文门槛下被排除的 900/1024 档小容量节点（poll/horde）也能参与长文生产；段仍在 t=0 全池并行发起（令牌桶限速）。
- **失败语义**：每段最多重试 2 次；首段全失败 → `done ok:false, error:relay-unavailable`（不假装成功、不吐半截）；部分段失败 → 返回已得段并如实 `segments.failed` + `shortSuspect/outputBudget` 标注。
- **诚实边界**：串行链式（第 k 段等第 k−1 段完成才开工），总时延 ≈ 段数 × 单段时延（800 字 2 段约 8-10s）；段间衔接依赖 prompt 尾部 240 字，可能不如一次性生成自然；最多 4 段（≈1800 字需求封顶），更大需求按 4 段均分。
- 配置：`RELAY_TUNE.segChars/segTrigger/segMax`；env `AGI_SEG_CHARS` / `AGI_SEG_TRIGGER` 可调，用于 e2e 与调参。

### 专项验证（internal/e2e/e2e-round-v538-segmented-longform.py，11 项 ×3 全绿）
- R1 800 字 → 2 段：3 池各收 2 次段请求（含 900 档小池，fanoutUsed=2）、done.segments{count:2,completed:2}、正文 882 字、outputBudget 一致、shortSuspect=false
- R2 500 字（<600）不分段：segments=null、单请求；900 档按长文门槛不 capable
- R3 2000 字 → 4 段（segMax 封顶）：令牌（6/分）在 4 段前耗尽 → 自动降级时序补位完成；拼接 2206 字
- R4 段顺序与分隔正确（段首文本在开头、空行分隔）
- R5 段任务全失败 → ok=false + relay-unavailable，不吐假成功
- v537（18 项）并行扩容、v536（21 项）分层两套件回归全绿；CI-ALL-PASS。

### 追加：单段长文回归（internal/e2e/e2e-round-v538-single-segment-longform.py，28 项 ×3 全绿）
- 钉住 v5.38 对「一次成文」路径的零回归：<600 字（550/599）单段直出（segments=null、capable 池各 1 次、900 档 0 次、预算提升 1160、outputBudget 如实）；600 字边界跳变 2 段（per=300、每池 +2 含 900 档、段预算 578）
- 关闭分段（`AGI_SEG_TRIGGER=99999`）下 800 字单段一次成文：segments=null、单池 1 次、880 字、预算 1628、缓存命中、全失败 `ok=false/relay-unavailable` 不吐假成功且失败不入缓存（恢复后同请求真实成功）
- 单段长文短输出守卫：shortSuspect=true、ok=true、finishReason=stop、不缓存
- 诚实边界逐条断言：配额对照 550 字单段 2 次 vs 600 字 2 段 6 次（段数×N 池）；第 2 段 prompt 含 `[分段续写 2/2]` + 前文尾 240 字；3000 字封顶 4 段、per=750、段预算 1253（段变大→更易撞超时）
- mock v536-mock-pool 增记 `stats[pool].lastPrompt`（仅观测，不改行为）；测试加端口释放等待避免背靠背重跑偶发连到旧实例；`ci-all.sh` 已纳入，CI-ALL-PASS

## v5.37 — 常态并行扩容（闲置渠道从保险丝变为常态算力）

### 调度语义升级
- **常态并行扩容（fan-out）**：capable 节点中持有并行令牌的全部在 **t=0 同时并发发起**（不再等 hedge/backupAt）——闲置渠道成为常态算力，首答即最快者，P99 由最慢变最快，且每次请求都会真实调用各渠道（闲置可归零）。
- **配额护栏（每节点令牌桶）**：`RELAY_TUNE.fanoutPerMin=6`（每节点每分钟 6 次并行发起，60s/6 回填 1 个，容量 6；env `CHAT_POOL_N_FANOUT` 逐节点覆写，0=禁用并行）。令牌耗尽自动降级回 v5.36 的 core/burst 时序补位（永不停补），主层正常完成时定时器仍被清除——**并行扩容与分层补位正交共存**。
- **429/403 自动清空令牌**：限流立即 `fanoutDrain`（令牌归零回补位档），冷却到期后也不立刻并行回归，等令牌慢慢回填再渐进恢复常态并行——不被限流打死、也不需要重启。
- **长文能力分级在并行下继续生效**：并行只扩 capable（`maxOut×0.8 ≥ needTok`），接不住长文的小池不会进并行层（仍作 fallback 兜底）。
- **兜底不抢跑**：fanout 在跑时，无令牌的时序节点从 hedgeMs 起补位（不抢先），fallbackAtMs 仅在无 fanout 且单层 capable 时定时；fanout 节点 settle 仍触发 fallback（永不停补不变）。

### 观测补数
- `GET /api/chat/stream`：每节点新增 `fanoutUsed / fanoutTokens / fanoutPerMin`，顶层新增 `fanout`（当前可并行节点数）与 `fanoutPerMin`。前端「算力调度」实时态显示「常态并行 N（每节点 M 次/分）」。

### 专项验证（internal/e2e/e2e-round-v537-parallel-fanout.py，18 项 ×3 全绿）
- R1 短问 4 池全部真实发起且 firstAt 极差 1ms（同刻并发，非分波）、最快者 201ms 胜出、fanout=4、每节点 fanoutUsed=1、令牌 5/6
- R2 长文 800 字：只有 capable 三池并行（小容量池 0 新增）、shortSuspect=false、观测 used 计数正确
- R3 令牌桶护栏（FANOUT=1）：首次并行，第二次该节点令牌耗尽不再并行（fanoutUsed 保持 1），另一节点继续并行（=2），整体仍 ok
- R4 429 降级：限流节点令牌立即归零 + 冷却；冷却恢复后仍不并行（等回填），另一节点正常兜底完成
- v536 套件显式 `CHAT_POOL_N_FANOUT=0` 固定验证分层路径（21/21）；v536-mock 修复 `fail=429` 规则带空格解析 bug。CI-ALL-PASS。

## v5.36 — 超图算力池化 · 永不停补（分层竞速 + 观测补数 + P1 修复）

### 修复（真实缺陷，此前 e2e 假阳性）
- **`chatRelayPlan` 传参 bug**：v5.34 起 `chatRelayPlan(t)` 把时间戳当 payload 传给 `chatExpectedChars`，`wantChars` 恒为 0 → **P1 能力分级（长文不路由给小容量节点）在线上从未生效**。v5.36 改为 `chatRelayPlan(payload, t)`，并按 payload 正确取字数要求；新 e2e 用「大池慢 3s」让分级若失效小池必被调用，杜绝假阳性。

### 超图算力池化（后端真实调度）
- **任务画像 × 节点能力向量**：`chatTaskProfile(payload)` 由字数要求派生需求向量（capacity/speed/stability），`chatPoolCaps(pool)` 由实测 EWMA + 成功率 + `maxOut` 标称派生能力向量，适配度内积加权进排序（`chatPoolScore × (0.7 + 0.6×fit)`）；非前端静态查表，非学习型模型。
- **分层竞速（core / burst / fallback 三层，永不停补）**：`role:'core'`（cf-70b、cf-8b）主层按 hedgeMs 依次加开；`role:'burst'`（cf-mistral、kilo、poll、horde、或 `CHAT_POOL_N_ROLE=burst`）弹性层在 `backupAtMs`（主层预计完成时间：`hedgeMs×(len-1)+主层预期时延+250`）**一次性全开接管**——此前 `min(hedgeMs×idx, 3200ms)` 硬顶使后 3 路几乎永远轮不到真实发起，现在只要主层慢/失败/截断，闲置渠道必被调起；`fallback` 层＝长文下被能力分级判定接不住的节点，**仅在 capable 层全部 settle 仍未完成时立刻全开兜底**（有半成品好过整轮失败，done 如实标 `shortSuspect`）。主层正常完成（<2s）时定时器被清除，不烧配额。
- **线上实测校正的两处**：① `backupAt` 旧公式 `hedgeMs×len+150` 会在主层 1.6s 正常完成前误触发 4 路 burst（白耗配额）→ 改为基于主层预期完成时间；② P1 分级修复后 800 字长文只判 70B 单个 capable，70B 超时即整轮失败（7454ms ok=false）→ 引入 fallback 层后同场景改为兜底接管成功。
- **观测补数**：`GET /api/chat/stream` 每节点新增 `role / maxOut / calls / ok / fail / lastAtAgoMs`，顶层新增 `idle`（进程启动以来从未被调用节点数）、`layers`（主层/弹性层节点数）、`backupAtMs`；仍匿名 n1..nN，零端点/密钥/品牌。前端「算力调度」面板异步追加「聚合池实时态」（不阻塞、失败静默）。
- **可测通道**：新增 `CHAT_POOL_N_ROLE`（core/burst）用于 e2e 确定性构造分层；`AGI_CHAT_POOLS_BUILTIN_OFF=1` 语义不变。

### 专项验证（internal/e2e/e2e-round-v536-hyper-pool.py，21 项）
多池 mock（按池配置 delay/fail）：R1 能力分级真生效（大池慢 3s 时小池 0 请求）、R2 观测计数（launched/calls/ok/idle/role/layers）、R3 快路径弹性层 0 调用、R4 主层全失败→弹性层接管、R5 长文只走 capable 层、R6 长文 capable 唯一且失败→fallback 兜底接管（669ms，不等 deadline）。CI-ALL-PASS。

## v5.35 — 500 万字长文全链路（自适应分片 + 渲染守卫）

### 基线实测（优化前）
mock 超长上游 54,000 字样本：固定 18 字/12ms 分片 → 3,000 帧 / 39.0s / **1,383 字/s**，服务端 RSS 77MB；外推 500 万字需 **60.3 分钟、277,777 帧**。前端逐帧 `esc(acc)` 全量重绘与 `chatAnswerHtml` 全量解析同理构成 O(N²) 卡死点。

### 服务端深度优化
- **自适应分片**：`emit()` 短回答（≤21,600 字）保持 18 字/12ms 打字机手感；超长回答按总量把帧数收敛到 ≤600 帧、单帧 1-16KB、间隔 0-4ms（索引切片替代 `match` 预分配数组）。
- **缓存守卫**：>12 万字回答不写 90s 答案缓存（避免 5M 字 × 60 条撑爆内存）。

### 前端深度优化
- `chatStreamPaint()`：流式期间 >2 万字节流 250ms 重绘、>12 万字仅展示末段 4,000 字 + 诚实进度提示，`dataset.raw` 始终保留完整正文；主在线路径与 `chatStreamRender` 复用。
- `renderDone` 成稿 >12 万字改为首尾节选渲染 + 诚实说明，避免 5M 字 markdown 解析冻死页面。

### 诚实边界
- 超长回答页面仅节选显示，完整正文保留在对话数据中（停止/续写/导出链路不受影响）；localStorage 超配额时静默失败不崩溃，历史持久化可能不完整。


### 缘起
线上长对话压测（v5.33c 后）：8 条流全部有终局帧、无静默挂断，但正文普遍偏短——请求 800-2000 字实际收到 17-320 字，done 帧 `truncated=false, finishReason=unknown`，不完整输出被当完整透传甚至写入缓存。根因三层：①候选池各节点 `max_tokens` 被节点能力 clamp（poll 1024 / horde 900 且为 3B 小模型）；②截断判定只认 `finish_reason=length` 或「顶到预算 92%」，对「输出几百字就停还报 stop」的短输出盲区；③竞速首个 ≥2 字正文即获胜，3B 快节点系统性抢赢。

### P0 短输出检测
- `chatExpectedChars()`：从最后一轮 user 问题提取字数要求（仅当含 写/续写/创作/作文/散文/文章/故事/报告/诗/小说 等写作指令时启用，防误伤普通提问），命中 `\d+字` 取值 ×1.25 容差。
- 竞速内判定：`content.length < 期望×0.35 且 finishReason !== 'length'` → `shortSuspect=true`，复用 v5.10 截断候补通道——不立即获胜，继续等其余节点；全链路皆短回退最长候补；`shortSuspect` 一律不写 90s 答案缓存。

### P1 请求侧预算匹配与能力分级选路
- 池节点增 `maxOut` 标称输出上限（cf-70b 4096 / cf-8b·mistral·kilo 2048 / poll 1024 / horde 900；ext 注入池默认 2048，可经 `CHAT_POOL_N_MAXOUT` 覆写）。
- `chatBoostMaxTokens()`：字数要求 → `max_tokens = max(用户值, 期望字数×2+128)`（硬顶 4096），请求意图先于节点 clamp 落地。
- `chatRelayPlan` 能力分级：期望 token 需求 > 节点 `maxOut×0.8` 的节点不参与该轮竞速（长文不发给注定接不住的小容量节点）；过滤后为空回退全量 ready（有半成品好过没有，done 如实标注）。

### 协议与前端
- done 帧新增 `shortSuspect` 与 `outputBudget:{expectedChars,actualChars,shortSuspect}`；审计日志按 `SHORT(期望>实际)` 标注。
- 前端完成态元信息行新增橙色「回答偏短·疑似上游截断（要求约N字/实际M字）」。
- 测试通道：`CHAT_POOL_N_URL/KEY/MODEL/MAXOUT` 支持 env 直读（优先级高于 chat.env 文件）；`AGI_CHAT_POOLS_BUILTIN_OFF=1` 供 e2e 剔除内置公开池做确定性验证。

### 诚实边界
- 字数提取为启发式（仅写作指令场景启用）；免费端点截断率随时漂移，方案不承诺上游 SLA；shortSuspect 是「疑似」而非断言，标注用橙色提醒而非报错。

## v5.33 — 检索与正文真并行 + 来源自动轮播

### 后端（SSE 双帧并行）
- **响应头不再被检索阻塞**：旧实现 `await Promise.all([kbP, webP])` 把 SSE 开流拖到检索结束（最长 4s）；改为**流立即打开**，联网时第一帧即推 `web:{requested,pending:true}`（前端实时条先亮「全网检索中」）。
- **快窗注入**：流内 600ms 快窗——检索出结果即注入模型上下文并推「带结果早帧」（实测 180-410ms 覆盖绝大多数请求）；超窗正文**立即开跑不等检索**。
- **晚到补帧**：超窗时检索继续后台跑，出结果即在流中补推 `web:{late:true}` 帧（正文已在生成也不冲突），done 帧如实标注 `webLate`（晚到来源本次回答未引用，仅展示）。
- **测试通道**：`AGI_WEBSEARCH_MOCK_URL` env 注入时检索指向本地 mock 搜索引擎（仅回归测试存在），复用 b_algo 解析器，可精确控制时延验证晚到路径。

### 前端（实时条三态 + 轮播）
- 实时条三态：**pending（全网检索中·脉冲）→ 结果（单条来源自动轮播）→ 晚到（橙色「晚到·本次未引用」标注）**。
- **按来源自动切换**：每 2.6s 轮换高亮一条来源（标题可点、`[i/N]` 进度），比一排 [1][2][3] 编号更读得清；对话结束/条被移除时自动停表，无定时器泄漏。
- done 路径 `webLate` 透传，完成态来源卡对晚到来源如实标注。

### 诚实边界
- 超窗（>600ms）时正文由不含检索结果的上游生成，晚到来源仅展示不参与引用——条目上如实标注，绝不假装引用。

### v5.33b — 晚到通道终局兜底
- 检索真超时（6.5s 有界）/引擎失败/无结果时，晚到通道不再静默 return，而是推终局 `web:{failed:true,used:0}` 帧：前端实时条明确落到橙色「检索未果（引擎超时或无结果）· 本次未联网引用」，绝不吊死在「⏳ 检索中」直到流关闭；done 帧新增 `webFailed`，完成态元信息行同步标注。
- 实测：mock 8s 慢检索 + 长文生成保持流打开 → 6.5s 终局帧先于 done，条状态迁移 pending→检索未果。

### v5.33c — 静默返回审计 + 端点整体上界
- **全服务端超时/静默审计**：对话竞速（单节点 2.5-9s、总死线 11-12s、失败必落 relay-unavailable 终态）✅；对话检索 6.5s 有界 + 终局兜底帧 ✅；知识库扫描 4.5s 有界 ✅；ModelHub 代理 AbortSignal 30s + problem 502 ✅；本地服务均为 localhost 快速失败 ✅。唯一缺口：`/api/websearch` 端点无整体上界（cookie 预热 6s + bing 7s + baidu 7s 最坏 ~20s 静默等待）。
- **修复**：`/api/websearch` 加 9s 总有界竞速，超时/失败返回 RFC 9457 problem+json 503（type=search-timeout，detail 如实交代有界值）。
- **测试确定性工程**：mock 测试模式跳过百度兜底（隔离真实引擎偶发可达）；mock 引擎 fetch 上界放宽到 30s（让外层有界成为唯一裁决者）；R8 兜底专项改为「引擎快速全失败」路径（死端口秒拒，failed 帧时序与 LLM 生成快慢无关）；R8e 新增 done.cached=False 断言（兜底测试绝不被 90s 答案缓存污染）；R9 新增端点上界专项（9s 必出 503）。

## v5.32 — 全网检索（对话联网扫描）

### 后端（检索引擎层）
- **对话联网扫描**：`/api/chat/stream` 新增 `web` 参数（前端 🌐 开关强制开启）；同时按意图词自动判定（最新/新闻/今天/价格/搜索…），时效问题无需开关也会自动联网。
- **固定白名单双引擎**：Bing 中国站（Cookie 预热解析 b_algo）为主、百度（cosc-card/dataUrl 解析）兜底；失败自动降级为无检索作答并如实说明。
- **独立端点 `/api/websearch`**：限流 20 次/分/IP、5min 缓存（容量 200）、参数校验（q ≤120 字、n 1-10 否则 400）、RFC 9110 方法语义（POST → 405 + Allow）、OpenAPI 3.1 已收录。
- **上下文注入协议**：检索结果（标题/摘要/链接，≤6 条）以 user 角色不可信数据块紧贴最后一轮问题注入，要求模型标注来源编号 [1]，与本体知识库扫描并行执行（各有界 6.5s/4.5s，绝不拖垮对话时延）。
- **来源回传**：SSE done 帧新增 `webUsed/webItems/webEngines/webRequested`，前端可渲染来源链接。
- **实时搜索（v5.32b）**：联网开启时不再阻塞等待本体知识库扫描（旧实现最长拖满 4.5s+6.5s 才开流）——只同步等待实时搜索（实测 ~180-410ms，硬顶 4s），知识库全量扫描转后台 fire-and-forget（结果仍入库供后续召回）；流一开即推送检索结果**早帧**（先于任何正文 delta），前端以渲染器无关的兄弟节点方式置顶显示「🌐 已实时检索 N 条 · 引擎 · 耗时 · 来源[1][2][3]」，正文边流边看，完成后由正式来源卡替换。
- **防 SSRF/防泄露**：只接受固定引擎、绝不抓取用户传入 URL；查询词只发往搜索引擎，不落盘、不进访问日志；仅返回标题/摘要/链接，不抓第三方正文。

### 前端（对话交互层）
- 输入栏新增 **🌐 联网搜索开关**（记忆本机偏好 localStorage `agi_web_search_v1`，开启态高亮 + 角标）。
- 联网开启时气泡先显示「🌐 全网检索中…」，完成后展示「全网检索 N 条 · 引擎」与**可点击来源链接 [1]-[5]**（`rel="noopener noreferrer"`）。
- 流式/非流式两条链路均携带 `web` 标志；done 帧 webItems 同步进对话元数据。

### 诚实边界
- 免费搜索引擎随时可能改版限流；结果为引擎摘要，可能过时或有误，重要事实请点来源核实；沙箱网络环境仅 Bing 中国站与百度可达（DDG/Brave/搜狗/360 不可达），引擎清单为运行时实测并非永久承诺。

## v5.31 — 全球基础设施协议标准 + ModelHub 国内免费配额智能通道

### 后端（协议标准层）
- **RFC 9457 Problem Details**：结构化错误统一 `application/problem+json`（type/title/status/instance/requestId，instance 仅 pathname 绝不回显 query/正文）。
- **RFC 9110 方法语义**：已知路径 method 不匹配返回 405 + `Allow` 头（此前误导为 404）；路由方法表声明式管理。
- **OpenAPI 3.1**：`/openapi.json` 机器可读文档（11 条路径 + Problem schema + ModelHub 全参数 schema），协议即文档。
- **版本协商**：全 API 响应统一 `x-api-version` 头。
- **备份清单标准化**：`manifest.json` 带 schemaVersion/createdAt(RFC 3339)/逐文件 SHA-256，恢复前可独立校验完整性。

### ModelHub：国内大模型商免费配额通道（自配用户单账号）
- **目录权威**：`GET /api/modelhub/channels` — 10 家厂商白名单端点 + 免费层级（permanent / signup-grant / free-tier）+ 核验日 2026-12 + 诚实说明（免费层随时可变、无官方关联）。
- **代理转发**：`POST /api/modelhub/relay` — OpenAI 兼容统一入口；**防 SSRF**（只接受目录内 channel，不接受任意 URL）；Key 仅内存转发、不落盘、不进访问日志；上游 429/402 → 智能冷却（Retry-After 优先，惩罚递增封顶 10 分钟）+ 429 + Retry-After；401/403 → 401 problem；502 → 上游不可达/空内容分类。
- **转发统计**：`GET /api/modelhub/status` — 按通道聚合（成功/限流/鉴权失败/冷却），内存态不含 Key。

### 前端（ModelHub 智能调度）
- **设置页「🇨🇳 国内免费配额通道 · 智能调度」卡片**：厂商目录（按免费层级分组）、单账号 Key 接入（AES-256-GCM 密文落盘本机，与 BYOK 同级）、一键测试、优先级上下移、移除确认（uiConfirm）。
- **配额状态机**：ok / 限流冷却 / 鉴权失败停用（不进调度池待人工处理）；用量统计仅存本机（token 为长度估算、诚实标注）。
- **调度集成**：接入通道自动进入统一 relayChannels() 调度池（tier=free、族=cn-free），复用既有的冷却换道/健康评分/首段竞速；CORS 受限厂商（百炼/千帆/星火）自动改走服务端白名单代理。
- **目录双保险**：服务端权威目录优先，离线回退内嵌目录。

### 工程闸门
- `internal/tools/gate-sync.mjs`：三份 HTML 同步 + 版本一致性闸门（`--sync` 同步模式 / 默认校验模式），根治"根文件改完忘拷贝运行时"类事故，可入 CI。
- `docs/API.md`：协议文档（RFC 9457/9110 落地、x-request-id、限流、缓存分层、ModelHub 协议与安全边界）。
- 专项回归 `e2e-round-v531-infra-modelhub.py`（协议 10 项 + ModelHub 15 项 + 备份清单 2 项 + 前端 3 项）。

## v5.30 — 大厂深度广度迭代（韧性 / 传输 / 可观测 / 运维）

### 后端
- **优雅关闭**：SIGTERM/SIGINT → 停止接新连接（关闭期 503+Retry-After）→ 在飞请求排空（≤10s 轮询）→ flush → 平台停机 → 退出；实测独立实例 shutdown_begin→done 152ms。
- **全局 API 限流**：per-IP token bucket（300 突发 + 100/s 回填，仅 POST /api/*，健康端点豁免），429+Retry-After；400 req/s 洪峰实测触发。
- **传输优化**：静态 Brotli 压缩（quality 4，协商缓存）；ETag/304 条件请求（弱 ETag=mtime+size）；Server-Timing 头；CORS 预检缓存 24h。
- **存量缺陷修复**：OPTIONS 预检 `json({}, 204)` 给无体状态码带 body → 非法 Response → 一直 500（v5.29 前即存在）；改为正确 204 + CORS 头。
- **进程指标**：/metrics 新增 uptime/RSS/heap/eventloop-lag（本机 Node 22.22 的 histogram 无 mean()，改手动采样法与 prom-client 同源）；60s 周期 proc 日志。
- **定时备份**：控制面状态 24h 快照 + 启动初拍，保留 7 份；密文信封直接拷贝，密钥不随备份（密钥/数据分离不变）。

### 前端
- **Web Vitals 采集**：PerformanceObserver（LCP/FCP/CLS/FID）加载后 8s 单次上报 kind=vitals；实测 LCP=348ms / FCP=348ms / CLS=0.055。
- **首屏预连接**：免费网关 preconnect + dns-prefetch。

### 工程闸门
- `internal/tools/gate-bench.mjs` 性能预算闸门：c=16 写 ≥250 ops/s（实测 407）、串行 ≥20（实测 29）；可入 CI。
- 专项回归 `e2e-round-v530-deepops.py` 24 项全绿。

## v5.29 — 大厂工程基线（安全 / 可观测 / 缓存 / 工程闸门）

以前后端全链路的大厂工程标准做一次系统性基线升级：

### 后端（运行时 server.mjs）
- **安全响应头**（全部出口统一注入）：CSP（`object-src 'none'`、`base-uri 'self'`、`frame-ancestors 'self'`、`form-action 'self'`——BYOK 架构下 connect-src 保持 `https: http:` 宽容）、`X-Frame-Options: SAMEORIGIN`、`Permissions-Policy`（麦克风/摄像头保留给应用自身）、`Cross-Origin-Opener-Policy: same-origin`、`x-forwarded-proto=https` 时 `Strict-Transport-Security`。
- **可观测性**：全链路 `x-request-id`（信任上游合法 ID 透传，否则 UUID 生成，全响应回显）；结构化 JSON 访问日志（ts/level/event/method/path/status/ms/reqId）；启动日志结构化。
- **健康分级**：`/healthz`（liveness，进程存活即 200）与 `/readyz`（readiness：数据目录可写 + 平台 metrics 可响应，否则 503）分离；`/api/health` 保持兼容。
- **缓存分层**：HTML/sw.js `no-cache`（更新即时可达）→ JS/配置 `public, max-age=300` → 媒体/二进制 `public, max-age=86400`。
- **429 语义**：并发超限响应携带 `Retry-After: 5` 并记录结构化告警。
- **客户端错误上报端点** `POST /api/client-log`：每 IP 60 条/分钟限流、单条 8KB、内存环形 200 条不落盘（重启即清，恶意注入面=一次性内存）；`/api/client-log/stats` 最近 20 条诊断视图。

### 前端
- **错误上报接线**：全局错误环形缓冲（JS 异常/rejection/资源失败）批量上报——≥4 条或 15s 触发、页签隐藏立即冲刷、`fetch keepalive` + sendBeacon 兜底、服务端 429 自动熔断上报（诊断通道绝不反噬业务）。
- **营销页 meta 统一**：pricing/verify/transparency 补 description；faq/privacy/terms/refund 补 theme-color；全站补 OG 标签。

### 工程闸门
- `package.json`（公开安全最小集：`npm start` + engines node>=20；内部 lint/CI 快捷方式保留在私有 `tools/ci-all.sh`，公开仓不泄露 internal/ 路径，通过发布门禁 G1/G3）。
- `internal/tools/lint-frontend.mjs`（16 内联脚本块语法）+ `lint-backend.mjs`（38 个 mjs 语法）——双绿。
- `internal/tools/ci-all.sh` 一键 CI：lint → smoke → Node e2e → Python e2e。
- 版本标记 `rust-core-v5.29-enterprise-baseline`（三份 HTML + 全部回归断言同步）。

### 验证
- v5.29 专项回归 40+ 项：安全头/请求 ID 透传/缓存分层/健康分级/客户端日志（含限流 429、超长截断）/11 页 meta 完备度/工程闸门文件。
- CSP 上线后浏览器无新增控制台错误（app.html 内联脚本、blob Worker、srcdoc iframe 均兼容）。

## v5.28 — 前端交互性 / 人性化整体升级

对全站前端做系统性交互审计与修复（桌面 1280px + 移动 390px 浏览器实测）：

### 新增（统一交互层，单文件内联 `ui28kit`）
- `uiToast`：成功/错误/警示/信息四态轻提示，`aria-live=polite`、堆叠≤3、自动消失、可点关、reduced-motion 适配。
- `uiModal`：Promise 化 `uiConfirm` / `uiPrompt` / `uiAlert`——焦点圈定（Tab 循环）、Escape 取消、Enter 确认、背景滚动锁、关闭后焦点归还、危险操作红色确认键、错误 tone 红色标题。
- `uiBusy`：按钮忙碌态助手（禁用 + 旋转指示 + `aria-busy`），防双击重复提交。
- Escape 顶层栈：统一关闭头部模块抽屉、分享海报（此前无 Escape 路径的弹层）。

### 修复
- **24 处原生 confirm → `uiConfirm`**（宿主转 async）：删除会话/清空对话/清空大脑/删除凭证/清空接力通道/擦除身份数据/清空各视图/保险库删除与吊销/生物识别解绑/API Key 清除/彻底遗忘/统一擦除等全部破坏性操作，统一为风格化确认弹窗；治理高危人审门（humanGate）保留原生同步 confirm（同步语义需要，属有意保留）。
- **4 处原生 prompt → `uiPrompt`**：会话重命名、社交分组、同频打招呼。
- **11 处原生 alert → `uiAlert`/`uiToast`**：订阅失败、知识库校验、导出失败、接力配置校验、模块未加载、POC 指引等，全部改为非阻塞可见提示。
- **复制反馈闭环**：书签插件代码复制、作品分享文案复制——成功/失败此前静默，现均有明确反馈；失败给出人工替代路径。
- **过期版本徽标**：6 处硬编码 "v5.05" 的构建版本显示（页脚/抽屉/对话页/等级说明/用量说明/日志）改为单一来源 `window.__AGI_SELF_LLM__` 尾段动态填充（`AGI_BUILD_VERSION`）。
- **tab 键盘导航**：`role=tablist/tab/tabpanel`、方向键/Home/End 循环、`aria-selected`/`tabindex` 同步（修复 fixed 定位下 `offsetParent` 判可见性失效的坑，改用 `getClientRects`）。

### 验证
- 16 个内联 script 块语法全绿；Playwright 实测：uiConfirm Escape 取消/OK 确认删除、uiPrompt 输入重命名、toast 触发、方向键/Home/End 导航、焦点管理、390px 无横向溢出、控制台无新增错误。
- 版本标记 `rust-core-v5.27-encrypted-durable-wal` → `rust-core-v5.28-frontend-ux`（三份 HTML + 6 个 Python 回归断言同步）。

## v5.27 — 断电级 WAL / 状态静态加密 / 诚实边界收口

以第一性原理消除 v5.26 报告中的五项诚实边界（断电丢窗口、压测环境不可比、浸泡固定种子、云 KMS mock、root 可读明文）：

### 新增
- `store.mjs` 断电级 WAL：每条操作入队即异步 `write+fsync`（tmp+rename 原子替换），进程崩溃恢复到最后一条操作、断电恢复到最后一次 WAL fsync 快照；`AGI_STATE_WAL_MODE=buffered` 退回 v5.26 行为。
- `store.mjs` 状态静态加密：AES-256-GCM 信封落盘（主文件+gwal），`setStateEncKey`/`stateEncInfo`/`readStateFile`；密钥 `AGI_STATE_ENC_KEY` → `AGI_STATE_ENC_KEY_FILE` → `<dataDir>/state-enc.key`（0600 自动生成）；明文兼容读取，篡改/密钥更换 fail-closed。
- `service-host.mjs`：ControlPlane 构造时解析加密密钥并注入全部 worker；`AGI_STATE_ENC=0` 显式退出。
- 云 KMS mock 真实云时间语义：AWS 日期不一致/漂移>15min 拒绝、阿里云 Timestamp 过期拒绝（kms-cloud-selftest 13→16 项）。
- bench 环境自描述元数据（CPU 型号/内存/Node/loadavg/存储实现）+ 写路径并发级 1/4/16/64 扫描（结果 `v527-bench-results.json`）。
- 浸泡多种子扫描（3 种子 × 45s）。

### 变更
- WAL flush 从"先 join 后写主文件"改为"主文件落盘、resolve 前 join"（WAL fsync 与主 fsync 并行）；同 tick 批量入队由首次 WAL fsync 全覆盖，去掉 flush 时 dirty 二次 fsync——每窗口 WAL fsync 1 次，低并发 lane 提速约 30%。
- 版本标记 `rust-core-v5.26-resilience-wal` → `rust-core-v5.27-encrypted-durable-wal`（三份 app.html + 回归断言同步）。

### 性能（同环境同负载三方对比：v5.26 基线 / 无加密 / v5.27 默认）
- 串行 c=1：26.6 → 27.6 ops/s（零退化）；单服务 c=16：132 → **408 ops/s（×3.1，p50 119→40ms）**；c=64：1319 ops/s；混合 4 服务 c=16：222 → 202（约 -9%）；加密开销约 5%；c=4 约 -11%（双 fsync 块层串行的诚实代价）。

### 验证
- v5.27 专项 15/15：信封无明文泄漏/往返/明文兼容/篡改 fail-closed/密钥更换 fail-closed/加密 WAL 回放/SIGKILL 崩溃回放（30 条）/组提交 200 并发最终一致/密钥文件 0600 自动生成/重启可读等。
- 磁盘写满混沌 9/9、故障注入 36/36、deep-hardening 24、Vault 宕机 15/15、KMS 本地 25、组提交回归 7/7；浸泡 3 种子全绿。

## v5.26 — 深层加固（生命周期 / 状态完整性 / 验证器严格化）

### 修复
- `service-host`：worker 退出码 0 不再留下死句柄；就绪超时/失效重建一次；首次启动不计 `restarts`；`stop()` 后返回 `service_unavailable`。
- `store.saveState`：数据文件与目录 `fsync` + 原子 rename，失败清理临时文件。
- `crypto.loadOrCreateKey`：密钥文件损坏时 fail-closed（不再静默覆盖）；`verifyJws` 要求头部 `alg=EdDSA`。
- `ledger`/`audit`：截断保留 `anchor`，修复条目超保留上限后 `verify` 永远失败；额外核对 `head`。
- `content`：人工审核通过超 1 小时禁止发布（`approval_expired`）；`verify-manifest` 畸形签名不再抛异常。
- `sync`：命名空间/总块数/总字节全局配额（`quota_exceeded` 507）；`at` 规整为有限整数。
- `index`：nonce 缓存清理 + 8192 上限；请求体按字节计量；`quota_exceeded→507`。
- 网关运行态：匿名挑战/回执/贡献者条目内存上限；ZK 提交并发核销锁；退出/信号同步落盘；公开密文中继配额与原子写；JSON/静态安全响应头。

### 变更
- SDK `canonicalJson` 对齐 JSON 边缘语义并按码点序排序；`verifyPack` 严格校验 counts/audit.leaves/grants；自检 10 项。
- 一致性套件 `canonicalJson` 同步修正，L0 增至 16 项。
- `spec/errors.json` 新增 `approval_expired`、`quota_exceeded`（后随混沌补丁增至 94 条，`registryVersion 1.3.0`）。

### 混沌与压测补丁（故障注入 / 压测驱动）
- `loadState`：状态文件损坏（截断 JSON / 非对象）不再静默回退空状态，改为保留 0600 `.corrupt-*` 备份并 fail-closed（`state_corrupt` 503）；读失败返回 `state_read_failed`。修复账本 `verify` 在状态损坏时反而返回 `ok:true` 的问题。
- 令牌轮换：Vault/KMS 不可达时 `kms.wrap` 异常原先未捕获 → 500 `internal_error` 且无审计；现返回 503 `kms_unavailable` 并记 `token_rotate_fail` 审计，令牌保持不变；落盘失败返回 500 `rotate_persist_failed`。
- 静态资源：index.html/app.html（6.25MB）按 mtime+size 内存缓存（LRU 8 条），并按 `Accept-Encoding: gzip` 惰性压缩缓存（6.25MB → 1.9MB）；压测 GET / 单并发 p50 59.4ms→7.1ms、c=64 p99 6273ms→481ms、rps 16.6→273。
- HTTP 服务端：显式设置 `headersTimeout=20s`、`requestTimeout=120s`、`keepAliveTimeout=65s`，约束慢速/半开连接占用。
- `spec/errors.json` 新增 `state_corrupt`、`state_read_failed`(503)、`rotate_persist_failed`(500)，共 94 条，`registryVersion 1.3.0`。
- 新增 `internal/e2e/chaos-fault-injection.mjs`（36 项）、`chaos-vault-outage.mjs`（15 项）、`bench-v526-load.mjs`；结果见 `internal/reports/v526-chaos-and-load.md`。

### 韧性补丁（磁盘写满 / 随机化浸泡驱动）
- **组提交 + 快照 WAL**（`lib/store.mjs`）：新增 `saveStateGrouped`（12ms 窗口合并 fsync，响应语义仍是"返回即已持久化"）与 `loadStateCached`（worker 内存态缓存，窗口内并发写共享同一状态对象）；入队时尽力写 `<file>.gwal` 快照，崩溃后 `loadState` 回放（覆盖进程崩溃；断电仍以最终 fsync 主文件为准）；flush 失败清缓存 fail-closed。压测：c=16 并发写 39-45 → 407-428 ops/s（×10），p50 408ms → 37ms；串行路径因 fsync 持久化为 26.6 ops/s（诚实代价）。
- **磁盘写满 fail-closed**：`saveState` 统一 `state_write_failed:<file>:<code>` 错误前缀（ENOSPC/EACCES/EISDIR），控制面映射 503；释放空间后自愈；写满期间读路径（verify）不受影响。
- **`resetStateCache`**：磁盘手工恢复状态文件后显式重载的运维/测试入口。
- **错误码登记**：新增 `state_write_failed`(503)，共 95 条，`registryVersion 1.4.0`。
- **新增脚本**：`chaos-diskfull.mjs`（9 项，32MB tmpfs 真实写满）、`soak-v526.mjs`（6 项不变量 + 运维恢复闭环，90s 固定种子随机注入）。

### 验证
- 见 `internal/reports/v526-deep-hardening.md`、`internal/reports/v526-chaos-and-load.md`、`internal/reports/v526-hardening-changelog.md`。

## v5.25 — 全量审计与加固

### 修复
- 管理面 `clientIp` 取信顺序改为 `x-real-ip` → `X-Forwarded-For` 最右一跳 → socket（原先取 XFF 首项，可被客户端伪造污染限流分桶与审计 IP）。
- `/api/cp/<svc>/<action>` 状态码按 `spec/errors.json` 语义映射：授权类 403、缺失类 404、令牌类 401、占用类 409、限流 429、依赖不可用 503；`too_many_keys` 400→409。
- 网关 `serveStatic` 捕获畸形百分号编码，返回 400 `bad_request`（原先抛未捕获 URIError 被兜底为 500 `internal`）；兜底错误码改为登记表中的 `internal_error`；404 不再回显请求路径。
- 认证失败计数桶设上限（4096）并清理已解锁/过期桶；控制面/同步/织物接口请求体上限收紧至 8MB。

### 变更
- `aggregateHealth` 9 服务健康探测改为并行（最坏耗时由 9×4s 降到 ~4s）。
- 指标路由标签归一化 + counters 上限，避免任意 404 路径造成高基数标签膨胀。
- SBOM `metadata.component.version` 从 `app.html` 版本标记动态读取（原硬编码 `v5.18`）。
- `spec/errors.json` 补齐 44 个实现中已存在的错误码，共 89 条，`registryVersion 1.1.0`。
- 公开文档参考实现版本指针更新为 `v5.25`。

### 验证
- 见 `internal/reports/v525-full-audit-optimization.md`（回归套件、线上探针与诚实边界）。

## v5.24 — 工程化生产级落盘（MEM/1.0）

### 新增
- `spec/`：MEM-1 数据模型、MEM-2 线路协议、MEM-3 信任与擦除、5 份 JSON Schema、`errors.json` 错误码登记表、3 份规范样例（Merkle 根经端侧核心交叉校验）。
- `conformance/runner.mjs`：零依赖一致性套件（离线 L0 自检 + 在线只读探针 + L2 密文中继回读）。
- `sdk/node/`：MEM/1.0 参考客户端（`verifyPack`、`canonicalJson`、`merkleRoot`、`lwwMerge`、`signAdminRequest`、`MemClient`）与自检。
- `docs/`：架构、威胁模型、运维手册（SLO / 轮换 / 备份恢复 / 事故响应 / 已知缺口）、隐私与数据主权、3 篇 ADR。
- 治理与工程文件：`README.md`、`GOVERNANCE.md`、`CONTRIBUTING.md`、`SECURITY.md`、`CODE_OF_CONDUCT.md`、`ROADMAP.md`、`CITATION.cff`、`.editorconfig`、`.github/workflows/ci.yml`。
- 生产加固：公开 `/api/cp/health` 不再回传完整路由表（避免暴露内部路径与探测痕迹）；`/api/core/health` 的 `db` 字段仅返回文件名，不再泄露部署绝对路径。

### 验证
- `conformance/runner.mjs --self-test` 14/14；本地与线上 L2 全过；`sdk` 自检 5/5。

## v5.23 — 云 KMS mock 收口 + runtime 明文运行外泄红队
- 新增 `platform/kms-mock-server.mjs`（AWS SigV4 / 阿里云 RPC 真实重算验签，AES-GCM 模拟密文，审计不落明文）与 `platform/kms-cloud-acceptance.mjs`（凭据验收 CLI，缺凭据 fail-closed）。
- 用线上 `admin-token.sealed` 拷贝完成 `vault-transit → aws-kms → aliyun-kms` 迁移演练。
- 红队修复：推理服务全部改绑 `127.0.0.1`；擦除磁盘 1.51GB 明文权重副本；`start.sh` 增加 `ulimit -c 0`、禁字节码、swap 检测；解包目录 0700。

## v5.22 — Vault Transit 真实接入 + 云 KMS 适配器 + runtime 资产密文包
- HashiCorp Vault 2.2.3 本机运行：file 存储、自动解封、Transit key `agi-admin-token`、最小权限策略、令牌 0600 文件；管理令牌迁移至 `vault-transit`。
- `aws-kms` / `aliyun-kms` 适配器（SigV4 / RPC HMAC-SHA1，信封结构统一）。
- `runtime-assets.mjs`：权重/模型打包为 `runtime-assets.pack`，启动时解包到 tmpfs 运行；磁盘明文清零。

## v5.21 — 管理面 Ed25519 签名 + 短时会话 + 主密钥轮换 + 私有资产加密
- 规范串签名（±300s + nonce 防重放）、`ags_` 内存会话（默认 900s）、公钥注册/吊销、失败限流、管理审计。
- `admin-token.mjs rekey`（本地 KEK 轮换，旧 KEK 回退窗口）；`private-assets.mjs` 独立主密钥 AES-256-GCM 静态加密。

## v5.20 — 管理令牌 KMS 封装
- `kms.mjs` provider（`vault-transit` > `local-kek` > `env`）；`admin-token.sealed`；拒绝 `?admin_token=`；`POST /api/cp/admin/rotate`。

## v5.18–v5.19 — 平台控制面与公开面治理
- 9 服务控制面（worker 线程隔离）、CRDT、内容管线、MCP、可观测、构建清单/SBOM。
- 公开面默认拒绝白名单门禁；核心训练资产迁出公开仓库。

## v5.15–v5.17 — 端侧 Rust 核心
- `agi-core`：SQLCipher、FTS5 + sqlite-vec、Memory Pack v2、Argon2id 金库、审计链与 Ed25519 检查点、Passkey attestation（TPM/android-key/Apple + OCSP/CRL/MDS）。

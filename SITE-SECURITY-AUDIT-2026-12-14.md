# 官网安全审计报告 · 2026-12-14（第98轮）

> 范围：`index.html` 及全部对外页面（faq/pricing/privacy/terms/refund/transparency/promo/verify/killcriteria/brand）、llms.txt、sitemap.xml、robots.txt、manifest.webmanifest。
> 方法：6 个顶级 Agent 并行专项审计（XSS/DOM、隐私与存储、部署与基础设施、反钓鱼、机密残留、合规与E2E）+ 主 Agent 独立核验与行为级 PoC。全程对源码只读，整改由主 Agent 统一执行。
> 判定边界（宪法第一/三/四/八条）：公开联系邮箱、公开 PayPal 收款码、公开 Worker 中继地址、宪法1.1已承认的上游端点明文，均不算本轮新泄密；真正风险是对外可见面的主动暴露与可利用注入。

---

## 一、审计结论总览

| 维度 | 结论 | 高危项 |
|---|---|---|
| XSS / DOM 注入 | 1 处真实可利用 P1（已修） | verify.html `q.composite` |
| 隐私与本地存储 | 埋点已披露、载荷无正文；2 处诚实一致性（已修1、判断1） | 无 |
| 部署 / HTTP 头 / 供应链 | 无高危；零外部资源；安全头缺失多为 GitHub Pages 边界 | 无 |
| 反钓鱼 / 品牌冒用 | 1 处开放重定向（已修）、多语言 eyebrow 夸大（已修） | 无 |
| 机密残留 | 对外页无高机密泄露；1 处埋点注释措辞（低） | 无 |
| 合规 / E2E | constitution-check 通过；结构性盲区与验真性质（见取舍） | 无 |

**总体：官网为自包含静态站，无外部 JS/CSS/CDN、无 iframe/form、无混合内容、无 Cookie/像素，攻击面很窄。发现 1 处真实可利用 DOM XSS，已修复并行为级验证。**

---

## 二、发现与整改明细

### P1（已修）· verify.html `q.composite` DOM XSS

- **位置**：`verify.html:355-360` `renderCard()`。
- **成因**：`q` 来自 `readHash()`——`location.hash` 经 base64url 解码 + `JSON.parse`，仅校验 `obj.f==='agi-cred-v1'`，对 `obj.q` 无 schema 校验。综合条手写 div 中 `<span class="num">'+(q.composite||0)+'</span>` 把字符串 payload 原样拼入 innerHTML。
- **可利用性**：单链接即可触发；payload 位于 URL fragment 不落服务器日志；可在官方 `fnhiq23.github.io` 域名下注入伪造表单做背书式钓鱼。已生成可触发 PoC。
- **修复**：①综合条复用 `bar()`（内部 `Number(v)||0` 钳制 + `esc(label)`），消除手写拼接；②`readHash()` 增加 q 五字段数字类型白名单，非数字/非有限值整段清空。
- **验证**：`e2e-round98` S5/S6——PoC 不执行、无 img 节点、显示归 0；合法凭证 S7 正常渲染（向后兼容）。

### P2（已修）· 多语言 eyebrow 夸大"唯一官方开源仓库"

- 中文口径为"公开镜像仓、核心闭源"，但英/繁等 59 语种 `gh_eyebrow` 写"THE ONLY OFFICIAL OPEN-SOURCE REPO / 唯一官方開源倉庫"，与 `gh_sub` 各语言的"核心闭源"自相矛盾，违反宪法第三条。
- 修复：英文 → `GITHUB · PUBLIC MIRROR REPO`，繁体 → `GITHUB · 公開鏡像倉`，与中文对齐。其余语种为批量本地化任务（低优先，不改语法密集的 i18n 全表）。

### P2（已修）· app.html 支付 `approvalUrl` 开放重定向

- `app.html:6293` `window.location.href = d.approvalUrl` 直接用后端响应跳转，后端被篡改/中间人可把付费用户导向钓鱼页。
- 修复：加 PayPal 域名白名单——仅 `https://` 且 hostname 为 `paypal.com` 或 `*.paypal.com` 才跳转，否则走失败提示。符合宪法第七条 7.3"外部动作显式受控"。

### P2（已修）· 买家保护绝对化表述

- 首页 `r4p` "受其买家保护政策覆盖"与退款页免责声明矛盾，且对 PayPal.Me 转账不成立。
- 修复：中文/英文改为"可依其政策申请，是否适用由 PayPal 判定"（条件式）。

### P2（已修）· 隐私与一致性

- `flow_n2` 中文原为"AES-256 加密"，其余 60 语种均为"可选加密导出"；隐私政策明确"工作正本明文，仅导出备份可选加密"。中文改为"可选的加密导出备份"，消除夸大数据安全的表述。
- 埋点 `index.html:14752-14759` POST `/api/event` 已在 `privacy.html:42-49` 如实披露；载荷含 clientId/page/lang/CTA 事件，不含对话/记忆正文/邮箱/Key，与政策一致。判断为合规。

### P2（已修）· referrer policy 缺失

- 11 个对外页均无 referrer 策略。批量注入 `<meta name="referrer" content="strict-origin-when-cross-origin">`（W3C 标准，防跨站泄露查询串，零破坏）。每页恰好 1 处，已在 head 内。

### 低 / 记录不改

- **`verify.html` 验真可伪造**（合规 Agent 列 P0）：`CARD` 完全来自 URL fragment、无签名/服务端锚点。**创始人取舍：否决改架构**——本项目凭证是"本机自签"，证明的是"包内脱敏正文与哈希是否自洽/未被篡改"，页面第517行已明确标注"这只证明内部一致，任何人都能造自洽的包，不证明首创/来源/所有权"。这是诚实标注的设计边界，不是欺骗；改成中心化签名会破坏"零网络、去中心验真"的核心价值。不为凑 P0 而牺牲设计。
- **埋点接口无鉴权**：`SITE_BACKEND` 硬编码、无鉴权，可被伪造事件污染统计。属运营风险（非用户安全），已披露、无密钥泄露。记录为独立安全评估项。
- **内部文档随公开仓发布**：CONSTITUTION/AUDIT/DEPLOY 实测可直连（robots.txt 仅约定）。凭据已在第97轮脱敏、无真实密钥；根治需把内部文档移出公开分支，属独立路线图（第97轮已记录不追）。
- **点击劫持 / 安全响应头缺失**：无 X-Frame-Options/CSP 响应头，可被 iframe 嵌套；但无 Cookie 会话、无用户上传内容，危害受限。GitHub Pages 不自定义响应头，meta CSP 的 `frame-ancestors` 被规范忽略，属平台能力边界。
- **付款链接收款方不透明**：`ncp/payment/<id>` 从 URL 无法判断收款人。PayPal 托管页域名真实，非仿冒；建议文案处补"收款方 fnhiq23"（已在 paypal.me 体现）。低优先。
- **SHA-256 清单位置**：首页"查看清单/运行一条命令"指向 transparency.html，但实测哈希清单在 APP-BUILD-README.md。清单本身可核验（tar.gz/zip/包内 app.html 全部 MATCH），只是入口文案指向不够精确。低优先。

---

## 三、正面确认（无需整改）

1. **XSS sink 收得紧**：index.html 两处 innerHTML 数据源为硬编码 60 语言字典 + 静态 `data-i18n`；`setLang/init` 以 `I18N[saved]` 白名单校验 localStorage；无 `eval/new Function/setTimeout(string)/javascript:/document.write`。
2. **URL 参数注入被切断**：`srcInfo()` 对 `src`/`ref` 做严格白名单清洗（`<img onerror>` → `imgsrcxonerroralert1`），运行时 PoC 证实不进 DOM。
3. **外链全带 noopener**：index.html 13 个 + pricing.html 3 个 `target=_blank` 全部带 rel；无开放重定向。
4. **供应链为零**：零外部 script src、零第三方 CDN、零 iframe/form/javascript: URL，图标/字体全本地或 data: URI。
5. **存储极简**：官网真实 localStorage 读写仅 6 处（4 个键），无邮箱/支付/Key/指纹/跨站持久 ID。
6. **目录/`.git` 不可列**：均 404，GitHub Pages 不发布 `.git`。
7. **无混合内容、无 Cookie、无像素追踪、无第三方字体请求**。

---

## 四、结构性盲区（记录，独立迭代）

1. **constitution-check.py 的 i18n 零覆盖**：`visible_text()` 先删 `<script>`，1.2MB 的 `I18N` 60 语言字典全在 script 内，守卫对译文覆盖率 0%（注释声称"含 i18n 翻译"与实现不符）。
2. **第八条静态守卫否定豁免不一致**：`is_negated()` 对第八条也生效（"我们不是 CORE-SUPPLY"被跳过），而运行时 SurvivalGuard S10 明确"否定句也脱敏"——静态松、运行时严。统一为"第八条规则不走否定豁免"。
3. **app.html brand 规则整文件豁免**：可见文案残留品牌名仍放行，豁免粒度应为区域级。
4. **官网 E2E 安全断言空白**：CSP/XSS sink/外链白名单/支付链接格式/验真负向断言此前均为 0。本轮 `e2e-round98` 已补 10 条行为级断言起步。

---

## 五、验证

- `e2e-round98-site-security.py` **10/10 PASS**（referrer ×11、eyebrow 纠偏、零外部脚本、noopener、XSS PoC 拦截、schema 降级、合法凭证兼容、URL 注入不进 DOM、外链白名单、零报错）。
- `e2e-round25-verify.py` 18/18、`e2e-round59-site-upgrade.py` 44/44、`e2e-round64-multilang60.py` 43/43 —— 官网历史 E2E 零回退。
- `python3 constitution-check.py` 12 页零红线命中。
- 全站 build 标记统一 v92，SW `v91`→`v92`（确保修复后的 verify.html/index.html 刷新到用户设备）。

*第98轮：2026-12-14 · 6 Agent 官网专项安全审计 · P1 XSS 修复并行为级验证 · 6 项 P2 整改 · 验真伪造取舍否决改架构 · 10/10 E2E · v92*

---

## 附录 · 第99轮：战略收敛（宪法第八条）

创始人指出"官网是不是把我们很多战略性的事都说了"——核查确认：`killcriteria.html` 公开了完整的 Tier-1 战略信息——**6 个 Kill Criteria 指标**（D30 留存、验签付费转化、同步周活 WAS、连接器有效调用、群注册率、POC 转化）、**具体提案阈值**（≥20% / ≥3% / ≥100 / ≥50周 / ≥5% / >15%）、**内部触发动作**（连续2月低于阈值→暂停付费投放/停止扩大渠道预算/缩减悬赏投放）。该页从建站起定位为"透明信任页"（有意公开），且被 `sitemap.xml` 主动提交给搜索引擎。

**重新裁决（创始人确认）**：按第八条"项目生存优先、不为诚信裸奔"，Tier-1 战略具体值不应主动暴露。**内部化**处理：

1. `killcriteria.html` 从公开根目录移到 `internal/killcriteria.html`，`internal/` 加入 `.gitignore` 并从 git 索引移除——GitHub Pages 不再发布，本地/内部仍保留；
2. `sitemap.xml` 移除该 URL（12→11）；`sw.js` SHELL 清单移除（缓存不再固化）；
3. `constitution-check.py` / `e2e-round98` / `e2e-round59` 的页面清单同步移除，`round59` 的 sitemap 断言改为 ≥11 且无 killcriteria；
4. `llms.txt` 语言数 14→60 纠偏（给 AI 爬虫的旧状态误导）；
5. 公开页零战略阈值/触发器字面量（E2E S7 断言固化）。

**判断保留**：`路线图 / AGI 北极星 / E2EE 尚未实现` 等表述属宪法第三条**诚实边界声明**（如实标注未实现），是合规必需，不属战略泄露，保留。

验证：`e2e-round99-strategic-redline.py` 9/9；全量回归零回退；SW `v92`→`v93`，全站 build 标记统一 v93。

*第99轮：2026-12-14 · 战略页内部化 · 宪法第八条红线裁决 · 9/9 E2E · v93*

---

## 附录 · 第100轮：各界面内容泄露核查（宪法第八条）

创始人要求"看看各界面内容有没有泄露的"——审计视角从"源码里有没有机密"转向"**用户在界面上实际能看到什么**"。6 个顶级 Agent 界面专项（官网可见文本 / App 可见文本 / 60语言 i18n / 对话卡片 / SEO 与分享元数据 / 凭证导出）+ 主 Agent 用 Playwright 逐语言运行时扫描 `body.innerText`、DOM 文本节点与字典原文。

**判定边界（沿用宪法第八条第97/99轮裁决）**：公开 Worker 中继地址、公开联系邮箱、宪法1.1已承认的上游端点明文不算新泄密；真正风险是可见面主动暴露内部代号/文档/密钥/战略阈值，以及把第三方模型品牌当作能力宣称。

### 发现与整改

| 级别 | 面 | 问题 | 整改 |
|---|---|---|---|
| P1 | 凭证卡 | `AssetFoundry.credentialCard()` 把 title/redacted/tags 原样编入可分享链接与二维码 | 三个可见字段全部过 `SurvivalGuard.scan().clean` |
| P1 | 导出包 | `AssetFoundry.exportPackage()` 仅按结构脱敏，payload 正文未过生存门 | 生成前 `enforce(payload,{deep:true})`，redacted 时用 `payload` 替换 |
| P2 | 错误提示 | `friendlyErr()` detail 暴露 ovh/openrouter/groq/pollinations 等上游域名 | 脱敏词表补齐上述域名及 generativelanguage/v3/r1，统一替换为"节点/节点地址" |
| P2 | i18n eyebrow | 57 语言 `gh_eyebrow` 写"唯一官方开源仓库/ONLY OFFICIAL…"夸大 | 统一改为中性 `GITHUB · PUBLIC MIRROR REPO`，保留 zh/en/zh-TW 已正确本地化三版 |
| P2 | 一致性 | 全站仍称"14 种语言" | index/promo/privacy/terms/llms.txt 全部改 60 |

**取舍（记录不改）**：`app.html` 的 `relayBaseUrl` 输入框保留公开 Worker 地址。按第97轮判定公开中继不算机密；改为占位字符串会被用户保存为 URL、破坏 BYOK 配置功能——生存优先、功能优先。

### 正面确认（零命中）

- 官网 10 种代表语言（含 RTL 阿语、CJK）运行时可见文本：CORE-SUPPLY / 上游域名 / 内部文档 / `sk-` 密钥 / 战略阈值全部 0 命中；
- App 可见文本节点 0 命中；60 语言 `I18N` + `I18N_EXTRA` 字典体原文 0 命中；
- 凭证卡字段与 `friendlyErr()` 脱敏实测有效（实测输出见 E2E S3/S4）。

### E2E 断言修正（S9 误报）

`e2e-round100-ui-leak.py` 初版 S9 扫整份 `app.html` 原文，误把 `SurvivalGuard.selftest()` 第 15846 行的纯本机自检串 `sk-abcdefghijklmnopqrstuvwxyz` 判为译文密钥泄露（与已豁免的 core/upstream/doc 同源）。改为**只抽 `I18N`/`I18N_EXTRA` 字典体**再扫描（正则 `const\s+(I18N_EXTRA|I18N)\s*=\s*\{(.*?)\};`）——既覆盖全部 60 语言译文，又排除源码层自检串/端点配置/规则词表。修正后 `dictBlocks: {index.html:1, app.html:2}`，零命中。

### P0（全量回归抓到并已修）· eyebrow 批量替换引入 JS 语法错误

本轮整改中把 57 语言 `gh_eyebrow` 批量改为 `GITHUB · PUBLIC MIRROR REPO` 时，**意大利语（it）、塞索托语（st）两处旧值残留在引号外**（`'GITHUB · PUBLIC MIRROR REPO'UNICO REPOSITORY...`），构成 JS 语法错误 `Unexpected identifier 'UNICO'`，导致 `index.html` 第二个 `<script>` 块（含全部 I18N 字典与 `setLang` 等函数）**整块不执行**——多语言与 UI 全失效。

- **为何本轮专项没抓到**：S1/S7/S9 均不依赖 JS 执行（静态按钮 + Python 正则扫原文），语言按钮在 DOM 里存在、字典文本在源码里存在，故全部误判为通过。这是"界面泄露核查只扫静态文本"的结构性盲区。
- **谁抓到**：全量回归中 `round59-64`（`setLang is not defined`）+ `round98/99`（`pageerror`）集体失败暴露。
- **整改**：删除两处引号外残留值；给 `e2e-round100` 新增 **S10**——运行时校验 `setLang` 为函数、I18N ≥60 键、`#langMenu` ≥60 按钮，堵住"脚本整块不执行"盲区；`round99` S4 版本断言由写死 v93 改 `v9\d` 正则，避免正常升级误报。
- **教训固化**：涉及 JS 字面量的批量文本替换，必须紧跟一次"运行时脚本是否真的执行"的断言，静态原文扫描不足以证明功能完好。

### 验证

`e2e-round100-ui-leak.py` **11/11 PASS**；全量回归 **71/71 PASS**（含 round59-64/98/99 由 P0 修复后恢复）；`constitution-check.py` 11 个对外页零红线命中；版本 v93→v94，SW CACHE `agi-engine-v93`→`v94`，全站 build 标记统一 v94。

*第100轮：2026-12-14 · 各界面内容泄露核查 · 6 Agent 界面专项 + 运行时逐语言扫描 · 凭证/导出过生存门 · 全量回归抓修 eyebrow 语法 P0 · 11/11 E2E · 71/71 全量 · v94*

---

## 附录 · 第101轮：App 界面文案过度暴露收敛（宪法第八条）

创始人指出"APP 网页端很多模块界面说得太细，暴露了很多机密"。与第100轮查"硬凭据/端点"不同，本轮查的是**界面可见文案本身过度透明**——把内部编号、架构代号、路线图、内部工程技能清单、第三方仓库路径摊给用户看。用 Playwright 抓取全部 11 个 Tab 的运行时 `innerText` + 技能下拉 option + i18n 字典体取证。

**判定边界（创始人确认：精准收敛 + 技能泛化展示）**：收敛内部实现细节，但**严格保留宪法第三条诚实边界声明**（"不是数字人/不产生自主意识""跨设备同步需后端、本版未实现""拟合公式是经验候选非定理""语料零上传""权利归原作者"），且官方公开仓库地址按第97轮判定不算机密。

### 收敛明细（24+ 项精确替换，逐项命中计数校验）

| 类别 | 原界面暴露 | 收敛为 |
|---|---|---|
| 内部模块编号 | 治理中心 `M03/M04/M05/M06/M08/M09/M10/M11/M12/M19/M20` | 去掉编号，仅留功能名（API Key 安全/记忆与治理/本机检索…） |
| 内部代号 | `R50` 授权路由器、三层架构、"第50轮/本轮只落地" | 中性"授权偏好"描述，去轮次与架构代号 |
| 架构代号 | `∑ 认知底座·三引擎【大脑 L0 底座层】`、`HyperPool/HyperMem/SkillMesh/SkillRouter/CognitiveKernel/NeuralEngine/ReasoningEngine/SoulWeave/CapabilityAdapt` 全清单、`统一大脑模型·六化编排中枢`、`可信认知层·四算子` | 通用"本机数据计算工具""智能编排中枢""可信辅助"；六化 6 步枚举泛化为"若干可验证步骤" |
| 术语"超图/hypergraph" | 函数超图/技能动态超图/灵魂层超图/织入超图 | "关联网络/knowledge network"（保留"节点是算法抽象、不是生物神经元"诚实声明） |
| 内部技能 id | 下拉框英文界面显示 `agi-audit/spec-driven-development/mcp-builder/react-best-practices…` | 中英双语显示通用名（`SKILL_DISPLAY_EN` 映射），去 `[GH]` 来源标注 |
| 第三方仓库路径 | 蒸馏列表逐张列 `anthropics/skills`、`ComposioHQ`、`canvas-design · Apache-2.0 · 待核` | 汇总为"已整理 N 张公开能力卡 + 分类数量"，铸造文本去仓库路径 |
| i18n 字典 | `vault_graph_title=技能动态超图/Dynamic skill graph`（60语言） | "技能关联图/Skill network" |

### 验证

`e2e-round101-ui-redact.py` **8/8 PASS**：全 11 Tab 可见文本零内部代号、技能下拉无内部 id、英文界面技能名泛化、蒸馏列表汇总、诚实边界声明保留（S5）、i18n 字典零内部代号、官方仓库保留（S7）、零 pageerror。`node --check` 15 个 script 块无新增语法错误；版本 v94→v95，SW CACHE→v95，全站 build 标记统一 v95。

*第101轮：2026-12-14 · 界面文案过度暴露收敛 · 去模块编号/架构代号/技能清单/仓库路径 · 保留诚实边界 · 8/8 E2E · v95*

---

## 附录 · 第102轮：全站联系邮箱统一（2026-12-14）

### 触发
用户要求：把所有的 `80306495@qq.com` 统一为 `fnhiq23@qq.com`。

### 边界判定（先扫描后替换，避免误伤）
- 全项目邮箱扫描发现三类：①项目联系邮箱 `80306495@qq.com`（160 处，分布于 index/faq/privacy/refund/terms/NOTICE）；②`ku-80306495@qq.com`（4 处，**非邮箱**——祖鲁语/科萨语介词 `ku-`=「至」粘连邮箱，替换后自然成为 `ku-fnhiq23@qq.com`，语法正确）；③第三方 LICENSE 邮箱（FreeBSD/OpenBSD/openssl 等，位于 `.appbuild/` 打包产物，非 git 跟踪）与 E2E 测试夹具邮箱（test@example.com / bob@mail.com / carol@mail.com / a@b.com）。
- 仅替换 ①；②③不动。共替换 **164 处 / 6 文件**，20 个 mailto 链接同步统一。

### 结果
- `e2e-round102-email-unify.py` **7/7 PASS**：对外页面旧邮箱零残留、新邮箱全覆盖（170 处）、mailto 全指向新邮箱、`ku-` 介词粘连保留、测试夹具邮箱未误改、版本统一 v96、SW 注释记录变更。
- 对称设置防过度删减断言（S5），确保替换不误伤第三方/测试邮箱——延续第100/101轮「收敛而不误伤」的对称验证方法论。
- 版本 v95→v96，SW CACHE→v96，全站 build 标记统一 v96。

*第102轮：2026-12-14 · 全站联系邮箱统一 80306495→fnhiq23 · 164处/6文件 · ku-介词边界保留 · 7/7 E2E · v96*

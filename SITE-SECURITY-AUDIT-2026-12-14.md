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

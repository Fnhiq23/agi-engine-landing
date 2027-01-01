# AGI Engine Gateway API 协议文档（v5.31）

机器可读规范：`GET /openapi.json`（OpenAPI 3.1）。本文为人读摘要 + 协议决策记录。

## 全球基础设施协议标准

| 标准 | 落地 | 说明 |
|---|---|---|
| RFC 9457 / 7807 | `application/problem+json` | 所有结构化错误：`type`（URI）、`title`、`status`、`detail`、`instance`（仅 pathname）、`requestId` |
| RFC 9110 §9.1 | 405 + `Allow` | 已知路径 method 不匹配返回 405 与 Allow 头，不再误导为 404 |
| RFC 9110 §12.6 | `x-api-version` | 全 API 响应携带版本头，客户端可据此适配 |
| RFC 8941 不是当前范围 | — | 结构化字段头暂未采用（诚实边界） |
| OpenAPI 3.1 | `/openapi.json` | 机器可读文档，第三方可生成 SDK |
| Prometheus text 0.0.4 | `/metrics` | 进程指标 uptime/RSS/heap/eventloop-lag（需管理员令牌） |
| RFC 3339 | 备份清单 `createdAt` | `manifest.json` 带 schemaVersion=2 + 逐文件 SHA-256 |

### 错误响应示例

```json
HTTP/1.1 404 Not Found
content-type: application/problem+json; charset=utf-8
x-request-id: 0b65b472-cdab-42d9-bea4-56fb8989664e

{
  "type": "https://agi-engine.dev/problems/not-found",
  "title": "Resource not found",
  "status": 404,
  "instance": "/api/nonexistent",
  "requestId": "0b65b472-cdab-42d9-bea4-56fb8989664e",
  "detail": "The requested path does not exist on this gateway."
}
```

诚实边界：`instance` 只含路径，绝不回显 query/正文（防反射）；429/405 附 `Retry-After` / `Allow`。

## 既有协议基线（v5.29–v5.30）

- **追踪**：全响应 `x-request-id`（信任上游合法 ID 透传，否则 UUID）。
- **健康分级**：`/healthz`（liveness）与 `/readyz`（readiness，503 携带原因）。
- **限流**：POST `/api/*` per-IP token bucket（300 突发 + 100/s），429 + `Retry-After`；健康端点豁免。
- **缓存分层**：HTML/sw.js `no-cache`；JS/配置 5min；媒体/二进制 1d；条件请求 ETag/304。
- **压缩**：Brotli（静态 quality 4）+ gzip 协商；`Server-Timing: total;dur=…`。

## ModelHub — 国内大模型商免费配额通道（自配用户单账号）

### `GET /api/modelhub/channels`

返回白名单厂商目录：`vendor / endpoint / model / freeTier(permanent|signup-grant|free-tier) / freeNote / docs / cors` 与 `verified`（目录核验日）。诚实边界：免费配额随时可变，以各厂商控制台为准。

### `POST /api/modelhub/relay`

```json
{ "channel": "zhipu", "key": "sk-…", "model": "glm-4.7-flash", "messages": [{"role":"user","content":"…"}], "maxTokens": 1024 }
```

- 仅接受目录内 `channel` —— **不接受任意 URL（防 SSRF）**。
- `key` 为用户自配单账号 Key：仅在服务端内存转发，不落盘、不进访问日志；响应不回显。
- `messages` ≤ 30 条、单条 ≤ 60000 字符；`maxTokens` ≤ 2048。
- 成功：`{ ok:true, channel, model, content, reasoning, usage }`（usage 为上游原值或 null）。
- 失败全部 problem+json：400 unknown-channel/bad-key/bad-messages/bad-json；429 channel-cooling-down / channel-rate-limited（带 Retry-After）；401 channel-auth-failed；502 upstream-unreachable / upstream-error / upstream-invalid-response / upstream-empty-content。
- 智能冷却：上游带 `Retry-After` 则尊重；否则按连续限流次数二次惩罚递增，封顶 10 分钟。前端调度器据此自动换道。

### `GET /api/modelhub/status`

服务端转发统计（按通道聚合：ok/rateLimited/authFailed/network/cooldownUntil）。内存态、重启清零、不含 Key 与用户标识。

### 前端调度契约

- 接入通道进入统一 relayChannels() 调度池（tier=free，族=cn-free），与既有冷却换道/健康评分/首段竞速共用一套协议。
- CORS 直连可行厂商（`cors:true`）浏览器直连（本地主权优先）；受限厂商自动改走本代理。
- 鉴权失败（401/403）通道标记停用、不进调度池，待人工处理；用量统计仅存本机 localStorage。

## 对话全网检索 · SSE 双帧并行协议（v5.33）

`POST /api/chat/stream`（`x-api-version: v5.39-neural-compute-brain`）在联网场景（`web:true` 强制或意图词自动）下的帧序契约：

| 帧 | 时机 | 语义 |
|---|---|---|
| `web:{requested:true,pending:true,used:0,...}` | 流打开立即推 | 实时条进入「全网检索中」态；**响应头不再被检索阻塞** |
| `web:{requested:true,used:N,items,engines,tookMs,late:false}` | 快窗 600ms 内检索完成 | 结果注入模型上下文，来源条就绪（绝大多数请求，实测 180-410ms） |
| `web:{...,late:true}` | 检索 >600ms 晚到 | 正文已先行开跑；来源条流式中原地更新；**晚到来源本次回答未引用**（诚实标注） |
| `web:{pending:false,used:0,failed:true}` | 检索终局失败/超时（6.5s 有界） | **v5.33b 兜底**：终局必须交代——实时条落到「检索未果·本次未联网引用」，绝不吊死在「检索中」 |
| `done:{webUsed,webLate,webFailed,webItems,webEngines,webRequested,...,segments,brain}` | 生成完成 | 终态元数据，`webLate=true` 时 `webItems` 为晚到来源，`webFailed=true` 时检索未果；`segments={count,completed,per,failed}` 表示分段续写（v5.38，长文拆段入池；null=未分段）；`outputBudget={expectedChars,actualChars,shortSuspect}` 与 `shortSuspect` 为 v5.34 短输出守卫；`brain={model,cls,route,entropy,node,p,predLatMs,predOk,pTop,steps}` 为 v5.39 神经网络算力大脑的本次决策/预测快照（匿名节点 `n1..nN`，不含端点/密钥/品牌） |
| `done:{shortSuspect,outputBudget}` | 生成完成 | `outputBudget={expectedChars,actualChars,shortSuspect}`；问题含明确写作字数要求（如「写一篇800字」）而产出 < 期望 35% 时 `shortSuspect=true`（疑似上游短输出截断，免费端点常见「早停还报 stop」）；该类回答不写 90s 答案缓存，前端橙色标注。仅写作指令场景启用，无指令时 `expectedChars=0` 不判定 |

### `GET /api/chat/stream`（聚合算力池状态，v5.37 观测补数 + v5.39 神经网络算力大脑）

匿名节点列表 `pools[]`：`node(n1..nN) / ready / latencyMs / successRate / cooldownLeftMs / streak / role(core|burst) / maxOut / fanoutUsed / fanoutTokens / fanoutPerMin / launched / calls / ok / fail / lastAtAgoMs / brain{p,score,residual,predLatMs,predOk}`；顶层 `ready / idle / fanout / fanoutPerMin / layers / fallback / hedgeMs / backupAtMs / deadlineMs`。

**神经网络算力大脑（v5.39，`brain` 字段）**：统一回路 = 任务特征 × 节点状态 → 注意力概率 → 执行器反射 → 结果反馈在线学习。
- `model(ncb-v1) / arch / honesty / dims{taskClasses,features}`：结构自描述；`features=[capacity,speed,stability,quota,fresh,fit,role]`，`taskClasses=[short,standard,longform,segment]`。
- `weights[cls][feature] / bias[cls][node]`：在线学习到的残差权重与节点级偏置（匿名 `n1..nN`）；初始全 0（先验=v5.36/v5.37 实测得分 × 适配度，行为克隆），学习项以 `±residualCap(0.35)` 封顶，只修正先验残差。
- `learning{lr,residualCap,steps,outcomes,top1Hits,accuracy,lossEwma,latencyErrEwma,decisions}`：学习步数/结果数/首选命中/准确率（Brier loss 的 EWMA、时延相对误差 EWMA）。
- `decision{cls,entropy{bits,norm},route(fanout|layered|single|none),winner,probs[{node,p,score,residual,predLatMs,predOk,features}]}`：当前观测（summary 以空任务画像计算，故 `cls=short`；最近一次真实请求见 `lastTrace`）。
- `lastTrace{at,cls,entropy,winner,route,fanout,layers,fallback,probs}`：最近一次真实请求的决策快照（已脱敏，仅匿名节点）。
- `lastObs / recent[]`：最近一次结果反馈与最近 8 条观测记录。
- 安全反射（冷却/令牌桶/fanout/fallback/分段）由执行器硬保证，学习不可关闭；大脑不创造算力、不增加免费配额、不绕过限流。语义：`calls=ok+fail`（进程内累计，重启清零）；`idle`=启动以来从未被调用过的节点数；`fanout`=当前持有并行令牌、会参与 t=0 常态并行扩容的节点数（summary 以空任务画像计算）；`fanoutTokens`=该节点剩余并行令牌（每分钟 `fanoutPerMin` 个，耗尽自动降级回分层补位，429/403 立即归零）；`layers=[主层节点数, 弹性层节点数]`（无令牌节点的时序补位层）；`backupAtMs`=弹性层一次性全开接管的时间点（永不停补）。仍不暴露上游品牌/端点/密钥。

非联网请求不产生任何 `web` 帧。`/api/websearch`（GET）语义不变（限流 20/min/IP、5min 缓存、q≤120、n 1-10）。

## 版本化与同步闸门

- `gate-sync`（工程闸门）：校验三份 HTML（根 `app.html` ↔ 运行时 `public/app.html`、`public/index.html`）与版本标记一致性；`--sync` 为同步模式。通过仓库工程闸门脚本 `gate-sync` 运行（默认校验模式，`--sync` 为同步模式）。
- 运行时 `server.mjs` 不入 git（部署产物）；`platform/` 为平台源码。

# AGI Engine 平台控制面（v5.18）

Node 内置模块实现的控制面，9 个服务各自运行在独立 `worker_threads`（独立 V8 isolate、独立状态文件与密钥），由网关按 `/api/cp/<service>/<action>` 路由。无外部依赖、无独立数据库进程；状态写入 `.zk-selfhost-data/controlplane/<service>.json`（0600，原子 rename）。

## 9 个服务

| 服务 | 职责 | 主要 action |
| --- | --- | --- |
| `identity` | 设备 DID、Ed25519 会话令牌 | `register` `verify` `revoke` `list` |
| `grant` | 最小权限能力令牌（scope/过期/吊销） | `issue` `verify`/`evaluate` `revoke` `list` |
| `sync` | 密文块中继（只收加密信封）+ CRDT 合并 | `push` `pull` `status` `crdt-merge` |
| `content` | 人格权/多模态/AI 标识/人工闸门/签名清单 | `analyze` `submit` `review` `publish` `verify-manifest` |
| `agent` | WASM 零导入沙箱 + MCP 工具面 | `wasm-sample` `wasm-inspect` `wasm-run` `tools` |
| `ledger` | 演示型用量账本（哈希链，非资金） | `append` `list` `verify` |
| `audit` | 只追加审计链 + Merkle 根 | `append` `query` `proof` `verify` |
| `observability` | SLO/错误预算/轨迹摘要 | `slo` `traces` |
| `gateway` | 注册表 + 签名构建清单 + SBOM | `services` `attestation` `sbom` |

## 额外端点

- `GET /metrics`：Prometheus 文本（`agi_http_requests_total`、`agi_http_request_duration_ms_bucket` 等）
- `GET /api/cp/health`：9 服务聚合健康
- `POST /api/mcp`：MCP JSON-RPC（initialize / tools/list / tools/call）
- `GET /sbom.json`：CycloneDX 1.5（从 Cargo.lock 与运行时 package-lock 静态提取）
- `GET /build-attestation.json`：Ed25519 签名构建清单（工件 SHA-256 + 根哈希）

## MCP Server（stdio）

```bash
AGI_PLATFORM_URL=http://127.0.0.1:3000 node platform/mcp-server.mjs
```

工具：`platform_health`、`services_list`、`content_analyze`、`crdt_merge`、`slo_status`、`build_attestation`（只读/分析类）。

## CRDT

`platform/lib/crdt.mjs` 与 `platform-ui.js` 实现同一套 HLC LWW-Element-Map（带墓碑）：合并满足交换律、结合律、幂等；并发冲突按 `(HLC, node)` 全序收敛。浏览器端用 PBKDF2-SHA256(210k) + AES-256-GCM 加密文档后经 `sync.push` 上传，中继只保存密文字段。

## 内容管线

规则引擎（`platform/lib/moderation.mjs`）：人格权/冒名词法规则、AI 生成标识与哈希水印编号、媒体类型/魔数/尺寸校验、风险词法、红线阻断；所有发布必须经人工闸门 `review`，发布产物含 Ed25519 签名清单（`agi-content-manifest/1`）。

## 诚实边界

- **进程内隔离而非多主机**：9 个服务是独立 worker 线程，不是 9 台独立主机/集群；没有服务发现、重试队列或分布式事务。
- **状态为本地 JSON**：无 TSDB/外部消息队列；指标和 trace 环为进程内存，重启归零。
- **内容审核为确定性规则**：不是神经网络语义/视觉鉴黄/暴恐模型，不替代人工法律判断；AI 标识不是 C2PA 联盟认证。
- **WASM 沙箱**：拒绝全部宿主导入（无文件/网络/时钟），依赖 worker 超时终止，不做指令级 fuel 计量。
- **账本非资金**：`ledger` 仅为演示型积分哈希链，无 KYC、无资金通道、不可提现。
- **构建签名密钥**：保存在服务端数据目录（0600），未接入 KMS/透明日志。
- **MCP**：只暴露只读/分析类工具，无写记忆/删除类工具。

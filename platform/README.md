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

## 管理令牌与公开面边界（v5.19 → v5.20 KMS 封装）

- 控制面默认受保护：除 `GET /api/cp/health`、`GET /sbom.json`、`GET /build-attestation.json` 三个公开只读端点外，`/api/cp/*`、`/api/mcp`、`/metrics` 一律要求管理令牌。
- 令牌来源优先级：`AGI_ADMIN_TOKEN`（由外部 KMS / Secret Manager / Vault 注入环境变量）> KMS 封装文件 `admin-token.sealed`（0600，密文，明文不落盘）。
- KMS provider（`AGI_KMS_PROVIDER`，缺省 `local-kek`；设置了 `AGI_KMS_URL` 且未显式指定时用 `vault-transit`）：
  - `local-kek`：本地 KEK（AES-256-GCM 信封加密）。KEK 来自 `AGI_KMS_MASTER_KEY`（64 hex 或 base64 32 字节）或首次生成的 0600 文件 `kms-master.key`；封装文件仅存密文 + IV + tag + keyId。**这是单机文件级 KEK，不是云 HSM**。
  - `vault-transit`：HashiCorp Vault Transit 兼容 HTTP KMS。环境变量 `AGI_KMS_URL`（如 `https://vault.example.com:8200`）、`AGI_KMS_TOKEN`、`AGI_KMS_KEY`（缺省 `agi-admin-token`）、`AGI_KMS_MOUNT`（缺省 `transit`）、`AGI_KMS_TIMEOUT_MS`。支持 Vault 的 `/v1/<mount>/encrypt/<key>` 与 `/v1/<mount>/decrypt/<key>` 契约，需运维者提供真实 Vault；测试用本地 mock 验证协议，不代表已接入生产 HSM。
  - `env`：直接用 `AGI_ADMIN_TOKEN`，不落盘；此模式禁用服务内轮换，需在外部 KMS/Secret Manager 轮换后重启。
- 迁移：启动时若发现旧版明文 `admin-token`，自动封装为 `admin-token.sealed` 并覆盖擦除明文；解封失败则 fail-closed（不回到明文、管理面全部 401）。
- 传递方式：仅限请求头 `x-agi-admin-token` 或 `Authorization: Bearer <token>`；`?admin_token=` 一律返回 400 `token_in_query_rejected`（避免落入访问/代理日志）。**注意**：托管网关（openresty，返回 `x-cube-*` 头）会消费 `Authorization` 头并返回其自身 401，此时请使用 `x-agi-admin-token`（前端与 MCP 代理已默认使用该头）；直连 Node 时 Bearer 可用。
- 运维 CLI：`node platform/admin-token.mjs status`（仅输出 provider/keyId/指纹，不输出令牌）、`node platform/admin-token.mjs export`（服务端本机导出，仅用于配置调用方）。
- 轮换：`POST /api/cp/admin/rotate`（需当前令牌）生成 32 字节新令牌、重新封装落盘并立即生效，新令牌只在响应中返回一次（`Cache-Control: no-store`），旧令牌立即失效；`env` 模式返回 409。
- `GET /api/cp/health` 只暴露 `adminProtected` / `adminTokenSource` / `adminTokenFingerprint`（SHA-256 前 8 hex）/ `kms.provider` / `kms.keyId`，绝不返回令牌明文。
- `GET /api/cp/assets`（需令牌）：返回服务端私有资产清单（核心训练资产/权重不随公开仓库分发）。
- 诚实边界：这层鉴权保护的是"管理/写入类控制面能力"；站点访问仍依赖平台分享链接的 `sharecode`，该码属于公开分享入口的一部分，不应视为管理凭据。local-kek 模式下持有服务端文件系统（sealed + master key）即可解封；需要更强隔离时用 `vault-transit` 或外部注入。
- 前端平台页：令牌输入框为 password，仅存 `sessionStorage`，不写入仓库或静态文件。

## v5.21 管理面：Ed25519 签名 + 短时会话 + 主密钥轮换 + 失败限流 + 私有资产静态加密

### 三种管理认证方式
| 方式 | 请求头 | 适用 | 说明 |
|---|---|---|---|
| Ed25519 签名（推荐） | `x-agi-admin-key` `x-agi-admin-timestamp` `x-agi-admin-nonce` `x-agi-admin-signature` | 自动化 / MCP / CLI / CI | 服务端只保存公钥（`admin-keys.json`，0600）；私钥永不离开调用方 |
| 短时会话 | `x-agi-admin-session: ags_...` | 浏览器平台页 / 临时排障 | 由 `POST /api/cp/admin/session` 签发，默认 900 秒，仅存服务端内存；轮换令牌或重启即失效 |
| 管理令牌（兼容） | `x-agi-admin-token` 或 `Authorization: Bearer` | 首次登记公钥 / 兼容旧调用 | KMS 封装（`admin-token.sealed`），明文不落盘 |

- 签名规范串：`AGI-ADMIN-V1\n<METHOD>\n<pathname>\n<timestamp>\n<nonce>\n<sha256hex(body)>`；时间偏移容忍 ±300s；同一 `(keyId, nonce)` 10 分钟内拒绝重放；签名覆盖 pathname 不含 sharecode 查询串。
- 公钥管理：`POST /api/cp/admin/keys/register`（`{label, publicKey}`，支持 SPKI PEM 或 base64 原始 32 字节）、`GET /api/cp/admin/keys`、`POST /api/cp/admin/keys/revoke`（`{id}`）；最多 32 把。
- CLI：`platform/admin-key.mjs generate|pub|register|login|call|list|revoke`。
  - `generate` 生成 `admin-ed25519.key`（0600）与 `.pub.json`；`register` 用 `AGI_ADMIN_TOKEN` 登记公钥。
  - `login` 用私钥签名调用 `/api/cp/admin/session`，向 stdout 输出 15 分钟会话码 `ags_...`（可粘贴到平台页，或放 `x-agi-admin-session`）。
  - `call` 以签名方式调用任意控制面接口。
- 前端：输入框接受 `ags_` 前缀的会话码（走 `x-agi-admin-session`）或管理令牌；仅存 `sessionStorage`。
- MCP：`AGI_ADMIN_KEY_FILE=admin-ed25519.key` 时自动为每次调用生成签名头（优先）；仍兼容 `AGI_ADMIN_TOKEN`。

### 主密钥轮换（local-kek）
- `POST /api/cp/admin/rekey`（需当前凭据）：生成新 32 字节 KEK，旧 KEK 保留为 `kms-master.key.prev` 作崩溃回退，用新 KEK 重新封装 `admin-token.sealed`，管理令牌本身不变、会话不失效；下次启动确认密文用新 KEK 解封后擦除 `.prev`。`env` / `vault-transit` 返回 409（在外部 KMS 侧轮换）。

### 失败限流与审计
- 同一客户端 IP 在 60 秒内认证失败 10 次 → 锁定 120 秒，返回 `429 too_many_attempts` + `Retry-After`（含正确凭据也拒绝）。IP 取 `x-forwarded-for` 首项 / `x-real-ip` / socket 地址，仅用于限流分桶（可被伪造，不用于授权）。计数在内存中，重启清零。
- 管理审计：`admin-audit.jsonl`（0600，2MB 轮转 `.1`）记录 `auth_fail`、`key_register`、`key_revoke`、`session_issue`、`token_rotate`、`kms_rekey` 等事件（ts/ip/method/path/指纹），**绝不记录令牌、签名、会话码或私钥**。

### 私有资产归档静态加密
- `platform/private-assets.mjs seal|verify|unseal|status --dir private-assets [--key-file assets-master.key]`：
  - AES-256-GCM 流式加密（`core-assets-v1.tar.gz.enc`，0600）。资产主密钥独立于 admin KMS KEK：`assets-master.key`（默认 `.zk-selfhost-data/controlplane/assets-master.key`，0600，首轮 `seal` 自动生成）或 `AGI_ASSETS_KEY` 注入，再经 HKDF-SHA256 派生归档密钥（salt `agi-private-assets-v1`）；因此 `rekey` 轮换 admin KEK 不影响归档解密。`--shred` 在加密并回读校验后覆盖擦除明文归档。
  - 文件头：`AGIARCH1 | ver=1 | alg=1 | iv(12) | tag(16) | ciphertext`，AAD 为前 28 字节。
  - `manifest.json` 记录 `archive.encrypted{alg,kdf,keyId,iv,bytes,sha256,plainBytes,plainSha256}`；`GET /api/cp/assets` 会展示该信息。
  - 运行时模型目录 `.publish-runtime/models/` 仍需明文供推理，不在归档加密范围内。
  - `assets-master.key` 与 `kms-master.key` 分离：确保管理主密钥轮换不会把归档锁死；两把密钥都在 controlplane 目录（0700/0600），需要外部托管时用 `AGI_ASSETS_KEY` 注入。

### 诚实边界（v5.21）
- 签名与 KMS 保护的是「管理面凭据」：首次登记公钥与应急仍依赖 KMS 封装的管理令牌；持有服务端文件系统（`admin-token.sealed` + `kms-master.key`）或 root 权限仍可完全控制服务端，签名模式不能防御服务端被攻破。
- `local-kek` 是单机 0600 密钥文件信封加密，不是云 HSM；`vault-transit` 仅本地 mock 验证协议，未接生产 Vault。
- 会话码保存在进程内存，重启即失效（重新 `admin-key login` 即可）；多实例部署需共享会话存储才能跨实例复用。
- 限流为单进程内存计数，分布式部署需前置网关限流。
- 旧仓 `agi-engine-landing-legacy` 已私有归档并清空所有引用（主分支仅剩声明 README、标签已删），但 GitHub 未引用对象仍需 `delete_repo` 权限物理删除仓库才能保证彻底 GC。

## MCP Server（stdio）

```bash
AGI_PLATFORM_URL=http://127.0.0.1:3000 AGI_ADMIN_TOKEN=<admin-token> node platform/mcp-server.mjs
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
- **MCP**：只暴露只读/分析类工具，无写记忆/删除类工具；除 `platform_health` 外均需 admin token。
- **核心资产**：`local-gen/` 训练脚本/权重与 `rust-core/models/` 已迁至服务端私有资产区（v5.19），公开仓库仅保留产品代码与前端；服务端运行时模型为 `.publish-runtime/llm`、`plm`、`models` 独立副本。

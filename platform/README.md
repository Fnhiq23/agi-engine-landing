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
- 同一客户端 IP 在 60 秒内认证失败 10 次 → 锁定 120 秒，返回 `429 too_many_attempts` + `Retry-After`（含正确凭据也拒绝）。IP 取信顺序（v5.25）：`x-real-ip`（由网关覆盖写入）→ `x-forwarded-for` 最右一跳（离本服务最近的代理追加项）→ socket 地址；`x-forwarded-for` 首项由客户端自填、可伪造，不再采信。IP 仅用于限流分桶与审计（不用于授权）。计数在内存中，重启清零；失败计数桶设 4096 上限并自动清理已解锁/过期桶。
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

## v5.22 密钥托管上移（Vault Transit 真实接入）+ 云 KMS 适配器 + runtime 明文清零

### 1. Vault Transit 真实接入（默认）
- 本机运行 HashiCorp Vault（`vault/vault` 二进制 v2.2.3，`vault/vault.hcl`：file 存储 `./.zk-selfhost-data/vault/data`，仅监听 `127.0.0.1:8200`，`disable_mlock=true`，无 UI）。
- `platform/vault-bootstrap.mjs`（幂等，纯 HTTP）：`sys/init`（1 份 unseal key）→ 自动解封 → 挂载 `transit` → 创建 key `agi-admin-token` → 写最小权限策略 `agi-kms`（仅 `transit/encrypt|decrypt/agi-admin-token`）→ 用 root 签发无父级子令牌（存 `vault/token` 0600）→ 用子令牌做一次 encrypt/decrypt 冒烟。
- `start.sh` 后台启动 Vault 与引导脚本；平台初始化对远程 KMS 失败最多重试 30s（避免启动竞态误判 fail-closed）。Vault 令牌通过 `AGI_KMS_TOKEN_FILE` 读取（不进入进程环境变量/命令行）。
- 在线迁移：`node platform/admin-token.mjs reseal --data-dir <controlplane> --to vault-transit`（用旧 provider 解封 + 新 provider 重封 + 回读校验；只输出指纹）。迁移后已擦除 `kms-master.key`，`admin-token.sealed` 中 `provider=vault-transit`。
- 未显式设置 `AGI_KMS_PROVIDER` 且存在 `<dataDir>/../vault/token` 时自动选择 `vault-transit`（CLI / 运维命令免导环境变量）。显式 `AGI_KMS_PROVIDER=local-kek` 仍可回退（自签 KEK）。

### 2. 云 KMS 适配器（协议已实现 + mock 契约测试）
| provider | 环境变量 | 签名/协议 |
|---|---|---|
| `aws-kms` | `AGI_AWS_REGION`、`AGI_AWS_KMS_KEY_ID`、`AWS_ACCESS_KEY_ID`、`AWS_SECRET_ACCESS_KEY`（可选 `AWS_SESSION_TOKEN`）、`AGI_AWS_KMS_ENDPOINT` | AWS KMS JSON API `TrentService.Encrypt/Decrypt` + **SigV4**（`AWS4-HMAC-SHA256`，scope `<date>/<region>/kms/aws4_request`） |
| `aliyun-kms` | `AGI_ALIYUN_REGION`（缺省 cn-hangzhou）、`AGI_ALIYUN_KMS_KEY_ID`、`ALIBABA_CLOUD_ACCESS_KEY_ID`、`ALIBABA_CLOUD_ACCESS_KEY_SECRET`、`AGI_ALIYUN_KMS_ENDPOINT` | 阿里云 KMS OpenAPI `Action=Encrypt/Decrypt, Version=2016-01-20` + **RPC HMAC-SHA1** 签名 |
- 信封格式：`{v, provider, key, ciphertext, createdAt}`；`unwrap` 拒绝跨 provider 信封；缺凭据时 `available=false` 且给出 `*_config_incomplete`（fail-closed）。
- `internal/e2e/kms-cloud-selftest.mjs`：本地 mock 按厂商规则**重算并校验签名**（SigV4 / RPC），13 项全过。
- 诚实边界：未接真实云账号（需要用户云凭据）；上线只需 `AGI_KMS_PROVIDER=aws-kms|aliyun-kms` + 凭据，然后 `admin-token.mjs reseal --to <provider>`。

### 3. runtime 资产静态加密（磁盘无明文）
- `platform/runtime-assets.mjs`：把 `models/`、`plm/model/`、`plm/*weights*.json`、`llm/*.gguf`、`bridge/output/`、`bridge/*.json` 打包为 `runtime-assets.pack`（AES-256-GCM 流式，逐条目随机 IV + AAD=`agi-runtime-v1:<path>` + 明文 sha256；容器格式见文件头注释）。密钥由 `assets-master.key` 经 HKDF（salt `agi-runtime-v1`，与 core-assets 的 salt 不同）派生。
- `start.sh`：把 `/dev/shm` remount 到 3GB（不足则尝试新建 tmpfs；仍不足则 fail-closed 拒绝启动）→ 后台解包到 `/dev/shm/agi-rt-$$`（`.ready` 标记）→ 复制推理脚本到 tmpfs → PLM/LLM/bridge 以 tmpfs 路径运行；`agi-core` 通过 `AGI_RUNTIME_DIR/.ready` 等待解包完成再启动；`AGI_CORE_EMBED_MODEL` 指向 tmpfs。
- 明文已擦除：38 个文件 / 1,330,729,075 字节（覆盖写零后 unlink）。
- `core-assets` 明文副本（`server-private/core-assets/`：tar.gz 578MB + local-gen 970MB + rust-core-models 24MB，共 1.6GB）已擦除，只保留 `.publish-runtime/private-assets/core-assets-v1.tar.gz.enc`（已校验 sha256 一致）。

### 4. 诚实边界（v5.22）
- Vault 的 unseal key 仍保存在本机 `vault/init.json`（0600）：防的是「KEK/密文同目录、明文 KEK 常驻」，不是「拿到磁盘也无法解封」。真正的自动解封需要云 HSM/KMS Auto-unseal（本期未接，需云凭据）。
- 云 KMS 适配器只做了 mock 契约验证，未在真实 AWS/阿里云账号上跑过。
- runtime 明文只存在于 tmpfs（内存）：root 仍可读 `/dev/shm/agi-rt-*` 与进程内存；容器重启/进程退出即消失，磁盘无副本。
- 运行期 Vault 进程挂掉后管理面 fail-closed（重启 start.sh 会自动重新解封）；Vault 存储 file backend 单机，无 HA。

## v5.23 云 KMS mock 收口 + runtime 明文运行外泄红队

### 1. 云 KMS：无凭据阶段用真实 HTTP mock 跑通全链路
- `platform/kms-mock-server.mjs`（仅本地测试/演练，默认只监听 `127.0.0.1`）：
  - `--provider aws|aliyun --port N --key-id K --access-key AK --secret-key SK [--region R] [--audit FILE]`。
  - aws：`POST /` + `x-amz-target: TrentService.Encrypt|Decrypt`，**按 SigV4 重新计算签名并校验**（AK/region/scope/时间偏差 ±900s/签名），错误签名返回 403 `InvalidSignatureException`。
  - aliyun：`POST /` 表单 `Action=Encrypt|Decrypt&Version=2016-01-20`，**按 RPC HMAC-SHA1 重算校验**，错误返回 403 `SignatureDoesNotMatch`。
  - 密文用 AES-256-GCM（mock 主密钥由 `--secret-key` 派生，前缀 `MOCKAWS1`/`MOCKALI1`），因此解密也必须回到该服务并通过验签。
  - 审计 `--audit` 只记 `{ts,provider,keyId,action,ok,bytes,reason}`：**不记明文、不记密文、不记签名**。`GET /__mock/health` 返回计数。
- `platform/kms-cloud-acceptance.mjs`：一条命令验收任一远程 KMS（`aws-kms`/`aliyun-kms`/`vault-transit`），只做内存内 `wrap→unwrap` 往返 + 密文不可直读 + 篡改被拒 + 信封字段检查，输出 JSON（无任何密钥/明文），退出码 0/1；凭据缺失时 fail-closed（`*_config_incomplete`）且不发网络请求；`local-kek` 需显式 `--allow-any`。
- 迁移演练（用线上 `admin-token.sealed` 的**拷贝**，不动生产状态）：`vault-transit → aws-kms(mock) → aliyun-kms(mock)` 两次 reseal 均成功，令牌指纹全程不变（与线上导出令牌一致）；随后以 `aws-kms(mock)` 启动控制面，`adminTokenSource=kms:aws-kms`、带令牌 `/api/cp/assets` 200；篡改 sealed 密文则解封失败且不回落明文；错误密钥被 mock 403 拒绝；缺失凭据 `aws_config_incomplete`。
- 平台初始化对远程 KMS 的 30s 启动重试已覆盖 `aws-kms`/`aliyun-kms`（与 `vault-transit` 一致）。
- 跨 provider 迁移（如 `aws-kms → aliyun-kms`）时，进程环境需**同时**具备源 provider（解封旧信封）与目标 provider（重封）的凭据，`AGI_KMS_PROVIDER` 指向目标；源 provider 以 `--from` 强制指定。
- **拿到真实云凭据后的切换步骤**（需在服务端执行）：
  1. 导出凭据与配置：AWS `AGI_KMS_PROVIDER=aws-kms AGI_AWS_REGION=... AGI_AWS_KMS_KEY_ID=... AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=...`（阿里云对应 `aliyun-kms` / `AGI_ALIYUN_*` / `ALIBABA_CLOUD_ACCESS_KEY_*`）。
  2. 验收：`node platform/kms-cloud-acceptance.mjs --json`（必须 `"ok":true`，不通过不要切）。
  3. 迁移：`node platform/admin-token.mjs reseal --data-dir .zk-selfhost-data/controlplane --from vault-transit --to aws-kms`（输出只含指纹），把上述环境变量写入启动环境后重启；回滚用 `reseal --from aws-kms --to vault-transit`。
- 诚实边界：mock 不是云 HSM，密钥与密文都由本机进程/本机派生密钥产生；**当前环境没有任何云凭据，未在真实 AWS/阿里云账号上跑过**；上表验收脚本与切换命令是「凭据到位即可执行」的准备态。

### 2. runtime 明文运行外泄红队（v5.23 结论：公开面不可拷走，同机 root 仍可读）
- 运行形态：权重以明文只存在于 tmpfs `/dev/shm/agi-rt-<pid>/`（0700，`chmod -R go-rwx`，约 1.3GB：llm gguf + plm safetensors + bridge 权重 + bge 向量模型）；磁盘只留 `runtime-assets.pack`（`AGIRTPK1` 头 + AES-256-GCM）。`start.sh` 增加 `ulimit -c 0`（禁止 core dump 把进程内存权重写盘）、`PYTHONDONTWRITEBYTECODE=1`、swap 检测（有 swap 时告警，`AGI_REQUIRE_NO_SWAP=1` 时 fail-closed）。
- 红队发现并已修复：
  1. **推理端口绑定 0.0.0.0**：`plm`(8716)/`bridge`(8710)/`fabric`(8718) 原监听全部网卡，任何能访问容器网段的进程可绕过 Node 网关直连；现全部改为 `127.0.0.1`（`llm` 原已回环），网关反代不受影响。
  2. **磁盘残留明文副本 1.51GB**：`/root/.cache/hf/bge-small-zh-v1.5/`（184MB，safetensors+bin）与 scratch `runtime-v497/`（1.3GB，gguf+safetensors+权重 json）——这正是「能拷走」的实证；已覆盖随机字节 + fsync + unlink 擦除，现存 0 个磁盘 `*.gguf`/`*.safetensors`（tmpfs 除外）。
- 探测结果（全部通过，无泄露）：
  - 17 类路径穿越/任意文件读取（静态、`/api/media/<id>`、`/api/sync/pull?ns=`、`/api/core/...`、`/api/bb/...`、密文包/sealed/日志直接 GET）→ 全部 400/401/404；`media` 仅 `[A-Za-z0-9_]+` + 固定扩展名，`sync ns` 仅 `[A-Za-z0-9_-]{8,64}`，静态根限制在 `public/`，`/api/core` 只转发固定路由。
  - 元数据与构建清单（`/api/brain/health`、`/api/brain/llm-health`、`/api/bb/model/info`、`/api/fabric/*`、`/api/ai/status`、`/api/knowledge/status`、`/sbom.json`、`/build-attestation.json`）不含 `/dev/shm`、`AGI_RUNTIME_DIR`、`AGIRTPK1` 或部署绝对路径。
  - 未鉴权 `/api/cp/assets`、`/metrics`、`/api/mcp` 一律 401/403（仅 `/api/cp/health`、`/sbom.json`、`/build-attestation.json` 公开只读）。
  - 推理进程 core limit = 0；`/proc/swaps` 为空；`runtime-unpack.log` 仅元数据（<4KB）且 HTTP 不可读。
  - 明文运行时真实可用：`POST /api/brain/route` 返回 `ok:true + action`，`/api/brain/llm-health` `ok:true`（用于证明「跑的是 tmpfs 里的明文」而非未启动）。
- 诚实边界（v5.23）：
  - 同机 root（或容器逃逸）可直接读 `/dev/shm/agi-rt-*` 与进程内存（`/proc/<pid>/mem`）；tmpfs 与推理进程同属一个容器/内核，无法对 root 隐藏。
  - 若宿主启用 swap，tmpfs 页可能被换出到磁盘（当前无 swap，已加启动检测与 `AGI_REQUIRE_NO_SWAP=1`）。
  - 推理服务对外提供明文 API 查询：可被黑盒调用/蒸馏，不等于权重文件可下载；本红队只覆盖「文件/内存外带」路径，不覆盖模型窃取类攻击。
  - 云 KMS 仍为 mock；真实云凭据与云 HSM Auto-unseal 未接入。

## v5.24 工程化落盘（协议规范与一致性套件）

- 协议规范：`spec/`（`MEM-1` 记忆模型 / `MEM-2` 线路协议 / `MEM-3` 信任与擦除）、`spec/schemas/`（JSON Schema 2020-12）、`spec/errors.json`（错误码唯一来源）、`spec/examples/`（可重算 Merkle 根的样例，已用 `agi-core pack verify` 交叉校验）。
- 一致性套件：`node conformance/runner.mjs --self-test`（L0 离线 14 项）与 `--base <url> --level L2`（在线只读探针 + conformance 命名空间密文回读）。
- 参考 SDK：`sdk/node/agi-memory.mjs`（零依赖：规范化 JSON / Merkle / Pack 校验 / LWW / Ed25519 管理签名 / HTTP 客户端）。
- 生产加固：`/api/cp/health` 不再回传完整路由表（避免路由明细暴露内部探测路径）；`/api/core/health` 的 `db` 由网关脱敏为文件名（不再泄露部署绝对路径）。
- 治理与运维：`README.md`、`GOVERNANCE.md`、`CONTRIBUTING.md`、`SECURITY.md`、`CHANGELOG.md`、`ROADMAP.md`、`docs/`（架构、威胁模型、运维手册、隐私设计、ADR）。

## v5.25 全量审计与加固

- **管理面取信顺序**：`clientIp` 改为 `x-real-ip` → `x-forwarded-for` 最右一跳 → socket；修复攻击者伪造 XFF 首项即可绕开/污染失败限流分桶的问题。
- **错误码与状态码对齐 `spec/errors.json`**：`/api/cp/<svc>/<action>` 授权/权限类错误返回 403（`scope_denied`/`wildcard_scope_denied`/`grant_revoked_or_missing`）、缺失类 404、令牌类 401、占用类 409、限流 429、依赖不可用 503（原先一律 400）；`too_many_keys` 400→409；网关兜底 500 错误码 `internal`→`internal_error`；错误码登记表补齐 44 个实现中已存在的错误码（共 89 条，`registryVersion 1.1.0`）。
- **网关健壮性**：`serveStatic` 捕获畸形百分号编码异常，返回 400 `bad_request`（原先抛 URIError 被兜底成 500）；404 不再回显请求路径；控制面/同步/织物接口请求体上限收紧至 8MB（对话仍为 1GB 流式兜底，其余保持 160MB）。
- **性能与可观测**：`aggregateHealth` 9 个服务健康探测从串行改为并行（最坏耗时由 9×4s 降为 ~4s）；指标路由标签归一化（非 `/api/*` 归入 `/static`，`/api/*` 截断至前 4 段）并对 counters 设上限，避免任意路径打爆标签基数；SBOM `metadata.component.version` 改为从 `app.html` 版本标记动态读取（原硬编码 `v5.18`）。

## v5.26 深层加固（生命周期 / 状态完整性 / 验证器严格化）

- **服务宿主生命周期**（`service-host.mjs`）：首次启动不再计入 `restarts`；worker 无论以何种退出码意外退出都会清理句柄并在下次调用重建（原先退出码 0 会留下死 worker 使调用持续超时）；就绪超时/失效自动重建一次；`stop()` 后调用返回 `service_unavailable`。
- **持久化可靠性**（`lib/store.mjs`）：`saveState` 写临时文件后 `fsync` 数据与目录再原子 `rename`，失败清理临时文件；权限 0600。
- **密钥与 JWS**（`lib/crypto.mjs`）：服务密钥文件存在但损坏时 fail-closed（抛出 `service_key_invalid`，不再静默生成新密钥覆盖）；`verifyJws` 校验头部 `alg=EdDSA`。
- **不可变链**（`ledger`/`audit`）：条目截断保留 `anchor`，`verify` 从锚点起算并核对 `head`，修复超过保留上限后 `verify` 永远失败的问题。
- **内容闸门**（`content`）：发布时校验人工审核通过时间在 1 小时内（与 approvalToken.exp 对齐），过期返回 `approval_expired`；`verify-manifest` 对畸形签名做异常捕获，统一返回 `bad_signature`。
- **同步配额**（`sync`）：命名空间 ≤128、总块数 ≤2048、密文总量 ≤16MB，超限返回 `quota_exceeded`（507）；`at` 规整为有限整数时间戳。
- **管理面**（`index.mjs`）：nonce 缓存每次验签清理过期并设 8192 硬上限；请求体大小按 UTF-8 字节计算；映射 `quota_exceeded→507`。
- **SDK 与一致性套件**：`canonicalJson` 与 JSON 语义对齐（对象省略 undefined、数组 undefined/非有限数→null）并按码点序排序；`verifyPack` 必查 counts 四项、audit.leaves 逐项、grants 必须存在且为空；SDK 自检 10 项，L0 自检 16 项。
- **错误码登记**：新增 `approval_expired`(409)、`quota_exceeded`(507)，后随混沌补丁新增 `state_corrupt`/`state_read_failed`(503)、`rotate_persist_failed`(500)，共 94 条，`registryVersion 1.3.0`。

## v5.26 混沌与压测（故障注入驱动修复）

- **状态损坏 fail-closed**（`lib/store.mjs`）：状态文件存在但截断/非对象时不再静默回退默认空状态（原先账本 `verify` 会返回 `ok:true`、损坏证据会被下次写入覆盖）；改为保留 0600 `.corrupt-<ts>` 备份（同内容复用）并抛 `state_corrupt`，控制面映射 503；读失败抛 `state_read_failed`。运维恢复：确认备份后移除损坏文件即可按空状态重启（见运维手册）。
- **令牌轮换异常处理**（`index.mjs`）：`kms.wrap` 抛错（Vault/KMS 不可达）原先未捕获 → 500 `internal_error` 且无审计；现返回 503 `kms_unavailable` 并写 `token_rotate_fail` 审计，令牌不变；`persistSealed` 失败返回 500 `rotate_persist_failed`。
- **错误码登记**：新增 `state_corrupt`、`state_read_failed`、`rotate_persist_failed`，共 94 条，`registryVersion 1.3.0`。
- **网关静态层**（`.publish-runtime/server.mjs`，私有运行层）：静态文件按 mtime+size 内存缓存（LRU 8 条），`Accept-Encoding: gzip` 时惰性压缩缓存（index.html 6.25MB → 1.9MB）；`headersTimeout=20s` / `requestTimeout=120s` / `keepAliveTimeout=65s`。
- **混沌/压测脚本**（`internal/e2e/`，内部不公开）：`chaos-fault-injection.mjs` 36 项（worker 崩溃/重建、不可克隆消息、超时、状态截断、落盘失败、并发一致性、半截请求断连、半开连接、413/400、混合异常并发、并发热覆盖写、限流分桶隔离）；`chaos-vault-outage.mjs` 15 项（真实停 Vault → 控制面降级/轮换 503+审计 → 自动 unseal 恢复 → 轮换成功/旧令牌与旧会话失效）；`bench-v526-load.mjs`（HTTP 并发梯度 + 控制面写路径，结果 `internal/reports/v526-bench-results.json`）。

## v5.26 组提交 / 快照 WAL / 磁盘写满韧性

- **组提交**（`lib/store.mjs` `saveStateGrouped`）：8 个服务写路径在 12ms 窗口内合并为一次"临时文件写入 + fsync + rename + 目录 fsync"；调用方 `await`，响应语义仍是"返回即已持久化"；`loadStateCached` 保证同一状态文件在 worker 内是同一对象引用（窗口内并发写共享内存态，flush 序列化最终聚合状态）。
- **快照 WAL**：入队时尽力写 `<file>.gwal`（缓冲写、不 fsync，覆盖进程崩溃场景；断电仍以最终 fsync 主文件为准），崩溃后 `loadState` 回放较新的 gwal 快照，窗口内写入不丢；flush 成功后删除 gwal。
- **失败路径**：flush 失败（ENOSPC/EACCES/EISDIR）拒绝全部等待者并清内存缓存（fail-closed，不带着脏内存态继续）；错误统一为 `state_write_failed:<file>:<code>`，控制面映射 503。写满期间读路径（verify/health）不受影响，释放空间后自愈。
- **运维入口**：`resetStateCache(file?)`——磁盘上手工恢复/替换状态文件后调用，worker 下次 load 重新读盘（worker 内存缓存无法从外部进程清除，跨进程恢复需重启服务）。
- **性能**（同环境压测）：c=16 并发写 39-45 → 407-428 ops/s（约 ×10），p50 408ms → 37ms；串行路径 26.6 ops/s（fsync 主导，换取崩溃安全，属诚实代价）；HTTP 网关健康 c=64 约 30k rps / p99 4.2ms。

## v5.28 前端统一交互层（ui28kit）

- 入口页内联 `ui28kit`：`uiToast` / `uiConfirm` / `uiPrompt` / `uiAlert` / `uiBusy` / `uiEscRegister` 六个全局 API；全站破坏性操作确认、输入、错误提示统一走该层。
- 构建版本单一来源：`window.AGI_BUILD_VERSION` 由 `__AGI_SELF_LLM__` 尾段动态填充全部 `[data-build-version]` 徽标，杜绝多出硬编码漂移。
- 标签栏 ARIA tablist 语义 + 方向键/Home/End 键盘导航；Escape 顶层栈统一关抽屉/海报。

## v5.27 断电级 WAL / 状态静态加密 / 密钥语义增强

- **断电级 WAL**（v5.27.2）：每条操作入队即异步 `write+fsync` 到 `<file>.gwal`（tmp+rename 原子替换，与主文件 fsync 并行、每窗口最多 1 次 fsync）。恢复语义：进程/线程崩溃 → 回放到最后一条操作；断电 → 回放到最后一次 WAL fsync 完成的快照（同 tick 批量入队全覆盖；相比 v5.26"断电丢整个 12ms 窗口"为严格改进）。`resolve` 的持久性始终由主文件 fsync 保证。
- **状态静态加密**：`setStateEncKey` 后全部状态落盘（主文件 + gwal）为 AES-256-GCM 信封（`{enc:"agi-state-enc", keyId, iv, ct, tag}`）。密钥解析：`AGI_STATE_ENC_KEY`（hex 注入，云部署推荐——密钥与数据盘分离）→ `AGI_STATE_ENC_KEY_FILE` → `<dataDir>/state-enc.key`（0600 自动生成）；`AGI_STATE_ENC=0` 显式退出。明文旧文件兼容读取；密文篡改/密钥更换 fail-closed（`state_corrupt`）。运维/测试读取用 `readStateFile`（自动解密）。**边界**：密钥与数据同机时持 root 仍可解密；加密防御的是数据文件单独泄露（备份/快照/误传目录）。
- **WAL 模式开关**：`AGI_STATE_WAL_MODE=buffered` 退回 v5.26 行为（缓冲写、断电丢窗口）。
- **云 KMS 语义增强**：mock 验收服务端新增真实云语义校验——AWS x-amz-date 与 Credential 日期不一致 / 时间漂移>15min 拒绝（403）、阿里云 Timestamp 漂移>15min 拒绝（400 InvalidTimeStamp.Expired）；适配器签名算法在服务端独立重算验证为正确（16 项）。真实云连通性仍待云凭据（`platform/kms-cloud-acceptance.mjs`）。
- **性能**（同环境同负载三方对比，N=256/320、快照 ~200KB）：串行 c=1 零退化（27.6 vs 26.6 ops/s）；单服务 c=16 **408 vs 132（×3.1）**、c=64 1319 ops/s；混合 4 服务 c=16 202 vs 222（约 -9%）；加密开销约 5%。低并发 lane（c=4）约 -11%（WAL fsync 与主 fsync 在块层串行的诚实代价）。
- **专项验证**（`/tmp` 脚本随轮次归档）：加密信封无明文泄漏、密文往返、明文兼容、篡改 fail-closed、密钥更换 fail-closed、加密 WAL 回放、SIGKILL 崩溃恢复（子进程窗口内入队 30 条后自杀，父进程从 WAL 回放 seq=30）、组提交 200 并发最终一致、ControlPlane 密钥自动生成 0600 / 重启可读 / 错误密钥 fail-closed，共 15 项。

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

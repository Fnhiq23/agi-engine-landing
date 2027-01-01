# 变更记录（CHANGELOG）

格式遵循 Keep a Changelog 精神；版本为参考实现版本，协议版本独立（`MEM/1.0`）。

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

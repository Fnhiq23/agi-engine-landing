# ADR-0002：管理面 Ed25519 签名、短时会话与 KMS 托管

- 状态：已接受（2027-01）
- 相关：`spec/MEM-2-wire-protocol.md` §3、`spec/MEM-3-trust-and-erasure.md` §3

## 背景

早期管理面只有一个静态 `admin_token`，以明文文件与环境变量存在、经查询参数传递、无轮换、无限流、无审计。任何一次日志、浏览器历史或代理日志泄漏都等于控制面失守，且无法追溯是谁调用。

## 决策

1. **令牌不再落明文**：服务端只保存 KMS 封装的 `admin-token.sealed`（0600），启动时解封到内存；旧明文启动时自动迁移并擦除；拒绝 `?admin_token=`（400）。
2. **首选 Ed25519 签名**：规范串 `AGI-ADMIN-V1\nMETHOD\npathname\ntimestamp\nnonce\nsha256(body)`，±300s 时间窗、10 分钟 nonce 防重放；公钥注册/吊销（上限 32 把）；私钥只在调用方。
3. **短时会话**：签名或令牌认证后可换 `ags_` 会话（默认 900s），仅存内存，重启或令牌轮换即全部失效。
4. **KMS 托管分层**：`vault-transit`（默认，最小权限策略仅允许单 key encrypt/decrypt）> `local-kek`（AES-256-GCM 信封 + `rekey`，`.prev` 回退）> `aws-kms` / `aliyun-kms` 适配器（SigV4 / RPC，mock 验收）> `env`（仅引导）。
5. **失败限流与审计**：同 IP 60s 内 10 次失败锁 120s（429）；管理写操作写审计 JSONL（0600，2MB 轮转），只记元数据与指纹。
6. **资产密钥独立**：归档与运行时密钥用独立 `assets-master.key` + HKDF，不复用管理密钥（`rekey` 不会使归档失效）。

## 后果

- 正面：泄漏面从「一个长期明文令牌」缩小为「内存中的短期令牌/会话」；可归因（公钥标识 + 审计）；无需分发共享密钥即可接入自动化。
- 负面：调用方需实现签名（已提供 `platform/admin-key.mjs` 与 `sdk` 的 `signAdminRequest`）；时钟偏差需 NTP；多一把密钥需管理吊销流程。
- 运维：会话不可持久化，重启后需重签；远程 KMS provider 的 `rekey` 返回 409，由 KMS 侧轮换。

## 备选与否决

- **JWT 自签会话**：需要额外的签名密钥与吊销列表，且易被误存 localStorage；否决（内存会话 + 每次签名更简单）。
- **仅静态令牌 + IP 白名单**：仍无法抗泄漏与重放；否决。
- **把管理密钥放进环境变量**：等价于明文落进程环境；仅保留 `env` 作为引导回退并明确标注。

## 诚实边界

本机 Vault 的 unseal key 仍在 0600 文件（未接云 HSM Auto-unseal）；`aws-kms` / `aliyun-kms` 仅在本地 mock 上完成端到端验收，未在真实云账号验证；同机 root 仍可读进程内存中的解封令牌。

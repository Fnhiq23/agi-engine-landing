# MEM-3：信任、密钥托管与可验证擦除

状态：稳定（MEM/1.0）· 参考实现：`v5.26`

## 1. 信任边界

| 边界 | 持有 | 不持有 |
|------|------|--------|
| 用户设备 | 明文记忆、本地库密钥、金库口令、模型密钥（BYOK） | — |
| 同步中继 | 密文块、命名空间、块时间戳与大小 | 明文、口令、解密密钥 |
| 控制面 | 服务状态、策略、密文资产、审计 | 用户记忆明文 |
| 管理面 | 管理令牌（KMS 封装）、Ed25519 公钥、短时会话 | 令牌明文落盘、私钥、会话持久化 |

**必须**：任何角色都不得以「运维便利」为由引入明文记忆上传；跨设备只走 MEM-2 §5 的密文信封。

## 2. 密钥层次

```
设备侧：口令 ──(PBKDF2 / Argon2id)──▶ 包密钥（仅内存） ──▶ 密文包
        库密钥（0600 文件或 AGI_CORE_DB_KEY）──▶ SQLCipher 库
        Ed25519 设备密钥 ──▶ 审计检查点 / 设备身份
        Passkey（ES256）──▶ 用户授权与验签

服务侧：
  KMS 主密钥（Vault Transit key / 云 KMS key / 本地 KEK 文件）
        └── 封装 admin-token.sealed
  assets-master.key（0600 或 AGI_ASSETS_KEY）
        ├── HKDF(salt="agi-private-assets-v1") ──▶ 私有资产归档密钥
        └── HKDF(salt="agi-runtime-v1")         ──▶ runtime 资产包密钥
```

规则：
1. 任何密钥**不得**进入 git、日志、镜像或公开面；密钥文件权限 0600。
2. 管理令牌在服务端**只以密文**存在（`admin-token.sealed`）；启动时解封到内存，不回写明文；旧明文启动时自动迁移并擦除。
3. 私有资产归档与 runtime 资产包使用**独立**主密钥（`assets-master.key`），不得复用管理 KEK/令牌（轮换互不影响：`rekey` 不得使归档失效）。
4. 归档密钥派生使用 HKDF，`salt` 取协议常量字符串；密文使用 AES-256-GCM 并绑定上下文（AAD）。

## 3. KMS 托管

### 3.1 Provider 选择顺序

1. 显式 `AGI_KMS_PROVIDER`；
2. 未显式指定且存在 `<dataDir>/../vault/token` 时自动选择 `vault-transit`；
3. 否则 `local-kek`；最后回退 `env`（仅测试/引导）。

### 3.2 Provider 契约

| provider | 配置 | 密钥位置 | 说明 |
|----------|------|----------|------|
| `vault-transit` | `AGI_KMS_URL`、`AGI_KMS_TOKEN_FILE`（或 `AGI_KMS_TOKEN`）、`AGI_KMS_KEY` | Vault Transit key | 默认生产路径；最小权限策略仅允许对该 key `encrypt`/`decrypt` |
| `aws-kms` | `AGI_AWS_REGION`、`AGI_AWS_KMS_KEY_ID`、`AWS_ACCESS_KEY_ID`、`AWS_SECRET_ACCESS_KEY`（可选 session token / endpoint） | AWS KMS | SigV4 签名；缺任一必填项 fail-closed（`aws_config_incomplete`） |
| `aliyun-kms` | `AGI_ALIYUN_REGION`、`AGI_ALIYUN_KMS_KEY_ID`、`ALIBABA_CLOUD_ACCESS_KEY_ID`、`ALIBABA_CLOUD_ACCESS_KEY_SECRET` | 阿里云 KMS | RPC HMAC-SHA1（Version 2016-01-20）；缺项 `aliyun_config_incomplete` |
| `local-kek` | `AGI_KMS_MASTER_KEY` 或 0600 `kms-master.key` | 本机文件 | AES-256-GCM 信封；支持 `rekey` |
| `env` | `AGI_ADMIN_TOKEN`（或环境变量） | 环境变量 | 仅引导/开发，**不得**用于生产 |

### 3.3 信封

```json
{ "v": 1, "provider": "vault-transit", "key": "transit/agi-admin-token", "ciphertext": "<base64>", "createdAt": "2027-01-01T00:00:00.000Z" }
```

解封**必须**校验 `provider`、`key`、认证标签与 AAD；任一不符即失败，**不得**回退明文。

### 3.4 轮换与迁移

- 本地 KEK：`POST /api/cp/admin/rekey` 生成新 KEK，旧 KEK 保留 `.prev` 以便回退；重启确认后擦除 `.prev`。远程 provider 返回 `409 rekey_provider_unsupported`（轮换在 KMS 侧完成）。
- 迁移：`node platform/admin-token.mjs reseal --from <p> --to <q>`：解封 → 重封 → 回读校验，只输出令牌指纹；跨 provider 迁移要求进程环境同时具备源与目标凭据。
- 切换前**必须**先跑 `node platform/kms-cloud-acceptance.mjs --json` 且 `ok:true`；不通过不得切换。
- 迁移后原 provider 的密文**必须**擦除（覆盖写 + fsync + unlink）；回退依赖重新 `reseal`，不得保留双份长期密文。

## 4. 资产静态加密

### 4.1 私有资产归档（`private-assets.mjs`）

- 容器：`AGIARCH1 | ver | alg | iv(12) | tag(16) | ciphertext`；AES-256-GCM 流式加密，AAD 为容器头前 28 字节。
- 密钥：`assets-master.key` 经 HKDF（salt `agi-private-assets-v1`）派生。
- `verify` 必须回读校验明文哈希；`--shred` 在回读校验通过后覆盖擦除明文。

### 4.2 运行时资产包（`runtime-assets.mjs`）

- 容器：`runtime-assets.pack`，逐条目 AES-256-GCM，随机 IV，AAD 为 `agi-runtime-v1:<path>`；密钥经 HKDF（salt `agi-runtime-v1`）派生。
- 解包目标必须是 tmpfs（`/dev/shm`）且在启动脚本中确认容量（不足 fail-closed）；解包后目录 0700。
- 启动脚本**必须**禁止 core dump（`ulimit -c 0`）并禁止字节码落盘（`PYTHONDONTWRITEBYTECODE=1`）；存在 swap 时**必须**告警，`AGI_REQUIRE_NO_SWAP=1` 时拒绝启动。
- 磁盘上**不得**保留模型明文副本（临时缓存清理并覆盖擦除）。

## 5. 审计链与证明

- 端侧：只追加审计链（SQLite 内），事件含 `ts`、`kind`、`meta`（不含正文/密钥）；`audit verify` 重算链；`audit sign` 产出 Ed25519 检查点（`seq`、`head`、Merkle 根）。
- 服务侧：管理面审计（JSONL，0600，2MB 轮转），记录事件类型、结果、主体指纹（不写明文令牌/私钥）。
- 验证：`audit verify --file <jsonl>` 与端侧使用同一公式，可独立验证服务端审计链未被截断/改写。

## 6. 可验证擦除（Verifiable Erasure）

删除一条记忆的合规顺序（实现**必须**全部满足，否则不得宣称「已擦除」）：

1. 端侧置墓碑并重建索引（FTS/向量都不再召回）；
2. 追加删除事件到审计链（含新链头）；
3. 后续导出包不包含该记录（`exportScope: live-only`）；
4. 跨设备：向同步中继推送覆盖后的密文块（旧块被同 key 覆盖或按命名空间淘汰）；中继不保留历史版本；
5. 若记录曾进入运行时缓存/向量文件，删除相应缓存条目。

诚实边界：
- 擦除证明证明的是**当前存储与后续导出不再包含**该条目；无法证明物理介质（SSD 磨损均衡、备份快照）层面不可恢复；
- 用户自行导出的历史包、截图与第三方副本不在擦除范围内。

## 7. 隐私与合规设计

- **数据最小化**：中继只存密文块与最小元数据（`ns`、`key`、`at`、`size`）；不存 IP 与 UA 画像。
- **目的限制**：服务端控制面数据仅用于提供控制面自身功能，不用于训练用户模型。
- **可携带**：任何实现可导出 `memory-pack/2` 完整数据；导出无需服务端参与。
- **隔离**：授权决策（grants）留在本机隔离区，不随包外带（`grantsExcluded`）；污点等级（`taint_level`）参与隔离策略。

## 8. 诚实边界（必须随实现披露）

1. 同机 root / 容器逃逸可读取 tmpfs 明文与进程内存；tmpfs 无法对 root 隐藏。
2. 本机 Vault 的 unseal key 仍位于本机 0600 文件，未接云 HSM Auto-unseal。
3. `aws-kms` / `aliyun-kms` 适配器仅在本地 HTTP mock 上做端到端验收（真实 SigV4 / RPC 验签）；**未在真实云账号验证**。
4. 中继是密文块存储，不提供匿名网络（Tor/mixnet）保护；网络层元数据（IP/时序）对运营方可见。
5. Merkle 根只证明完整性；来源认证依赖设备密钥 / Passkey / Ed25519 检查点，不构成公共 PKI 证书链。

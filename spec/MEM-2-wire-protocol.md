# MEM-2：线路协议（HTTP / JSON）

状态：稳定（MEM/1.0）· 参考实现：`v5.26`

所有接口使用 `application/json; charset=utf-8`。成功响应为 `2xx` 且 `ok: true`（健康类接口亦遵循）；错误响应为 `4xx/5xx` 且 `ok: false` 并带 `error`（登记于 `errors.json`）。未知错误码不得使用。

## 1. 角色与边界

| 角色 | 前缀 | 默认鉴权 | 说明 |
|------|------|----------|------|
| 端侧核心 | `/api/core/*` | 无（本地回环侧车） | Rust 核心；网关同源反代，仅转发该前缀 |
| 同步中继 | `/api/sync/*` | 无（只收密文） | 仅存密文信封；拒绝明文与未知字段 |
| 控制面 | `/api/cp/*` | 管理面认证（见 §3） | 9 个隔离服务、资产/密钥/审计管理 |
| 可观测 | `/metrics` | 管理面认证 | Prometheus 文本 |
| 供应链 | `/sbom.json`、`/build-attestation.json` | 公开只读 | CycloneDX 1.5 + 构建清单 |
| MCP | `/api/mcp` | 管理面认证 | JSON-RPC 2.0（stdio 传输见 platform/README） |

公开只读白名单（`/api/cp/health`、`/sbom.json`、`/build-attestation.json`）**必须**是最小集合；新增公开端点需走 RFC。

## 2. 端侧核心接口

### 2.1 `GET /api/core/health`

响应（节选，字段可扩展）：

```json
{
  "ok": true,
  "version": "0.1.0",
  "db": "core.db",
  "capabilities": {
    "memoryPack": "memory-pack/2", "sqlcipher": true, "fts5": true,
    "sqliteVec": true, "neuralEmbedding": true, "argon2id": true,
    "aes256gcm": true, "passkeyEs256": true, "passkeyAttestation": ["none","packed","fido-u2f","tpm","android-key","apple"],
    "ed25519Audit": true, "hardwareKey": false, "hybridSearch": true
  },
  "attestationPolicy": { "roots": 0, "mdsRoots": 0, "mdsConfigured": false, "allowPrivateHttp": false, "revocationMode": "soft" }
}
```

**必须**：`db` 不得包含部署绝对路径（仅文件名）；能力字段必须如实反映当前构建与运行配置（缺失能力标 `false`，不得虚报）。

### 2.2 记忆读写

| 方法与路径 | 请求 | 响应 |
|------------|------|------|
| `GET /api/core/stats` | — | `{ok, ...统计}` |
| `GET /api/core/memories?limit=N` | `limit` | `{ok, items: Memory[]}` |
| `POST /api/core/memories` | `NewMemory`（见 MEM-1 §2） | 写入后的 `Memory` |
| `POST /api/core/memories/batch` | `{items: NewMemory[]}` | `{ok, added, skipped}`（逐条幂等） |
| `POST /api/core/memories/delete` | `{id}` | 成功；不存在时 `404 not_found` |
| `GET /api/core/search?q=&k=` | `q`、`k` | `{ok, hits:[{id, score, ...}]}`（混合检索：FTS5 + 向量；降级模式在 health 标注） |

语义要求：写入必须重算 `content_hash`；删除必须同时更新索引与审计链；`search` 在无向量模型时回退词法哈希并**必须**在 health 中标注 `neuralEmbedding:false`。

### 2.3 记忆包

| 方法与路径 | 请求 | 响应 |
|------------|------|------|
| `POST /api/core/export-pack` | `{lang?}` | Memory Pack v2 |
| `POST /api/core/import-pack` | `{pack, source?}` 或密文包 + `{passphrase}` | `{ok, root, semantic, episodic, added_semantic, added_episodic, skipped_*}` |

导入**必须**先校验（格式、counts、Merkle 根、内容哈希）再写入；校验失败不得部分写入（事务回滚）。导入**必须**幂等。

### 2.4 审计与证明

| 方法与路径 | 说明 |
|------------|------|
| `GET /api/core/audit/verify` | 校验本地 SQLite 追加链，返回 `{ok, ...}` |
| `POST /api/core/audit/append` | `{kind, meta}` 追加事件 |
| `POST /api/core/audit/sign` | 生成 Ed25519 检查点（seq / head / Merkle 根） |
| `POST /api/core/passkey/challenge` / `register` / `verify` | Passkey（WebAuthn ES256）注册与验签；`GET /api/core/passkey/list` |
| `GET /api/core/hardware/status`、`POST /api/core/hardware/sign`、`POST /api/core/hardware/selftest` | 硬件根（TPM 2.0）；不可用时明确返回不可用，不得伪造 |
| `GET /api/core/vault/status` | 本地金库状态（不返回任何密钥材料） |

核心不可用（二进制缺失/侧车未启动）时网关**必须**返回 `503 {ok:false, error:"core-unavailable", fallback:true}`，其余功能不受影响。

## 3. 管理面认证（控制面）

管理端点（除公开白名单）**必须**至少满足下列之一：

### 3.1 令牌（`x-agi-admin-token`）

- 令牌仅存于服务端 KMS 封装文件（`admin-token.sealed`）；明文永不落盘。
- 比较必须常量时间；**禁止** `?admin_token=` 查询参数（返回 `400 token_in_query_rejected`）。
- 支持的载体：`x-agi-admin-token: <token>`、`Authorization: Bearer <token>`。托管网关若消费 `Authorization`，客户端**应当**使用 `x-agi-admin-token`。

### 3.2 Ed25519 签名（推荐）

请求头：

| 头 | 值 |
|----|----|
| `x-agi-admin-key` | 公钥标识（注册时分配） |
| `x-agi-admin-timestamp` | Unix 秒；与服务器时钟偏差 ≤ 300s |
| `x-agi-admin-nonce` | 唯一随机串；10 分钟内不得重复（防重放） |
| `x-agi-admin-signature` | `base64(Ed25519(规范串))` |

规范串（UTF-8，`\n` 分隔，末尾无换行）：

```
AGI-ADMIN-V1
<METHOD 大写>
<pathname（不含查询串）>
<timestamp>
<nonce>
<sha256hex(body)（GET 为空串的 SHA-256）>
```

失败码：缺头 `admin_signature_required`；验签失败/过期/重放 `admin_signature_invalid`；未知或已吊销公钥 `admin_key_unknown`。

### 3.3 短时会话（`x-agi-admin-session`）

- `POST /api/cp/admin/session`：用上述任一方式认证后签发 `ags_` 前缀会话，默认 TTL 900s。
- 会话仅存服务端内存，**重启或令牌轮换即全部失效**；服务端不持久化会话。
- 过期返回 `401 admin_session_expired`；未知返回 `401 admin_session_invalid`。

### 3.4 限流与审计

- 同 IP 60 秒内认证失败 10 次 → 锁定 120 秒，返回 `429 too_many_attempts` 且带 `retryAfterSec` / `Retry-After`。
- 管理写操作（rotate / rekey / keys register|revoke / 会话签发 / 认证失败）追加到审计日志（JSONL，0600，2MB 轮转）；**不得**记录令牌、私钥或会话明文。

### 3.5 管理端点

| 方法与路径 | 说明 |
|------------|------|
| `POST /api/cp/admin/rotate` | 轮换管理令牌（返回新令牌，仅一次） |
| `POST /api/cp/admin/rekey` | 轮换本地 KEK（仅 `local-kek`；远程 provider 返回 `409 rekey_provider_unsupported`） |
| `POST /api/cp/admin/session` | 签发短时会话 |
| `GET /api/cp/admin/keys` / `POST /keys/register` / `POST /keys/revoke` | Ed25519 公钥管理（最多 32 把） |
| `GET /api/cp/assets` | 私有资产归档状态（`archive.encrypted` 等；不含密钥） |

## 4. 控制面服务与健康

`GET /api/cp/health`（公开只读）：

```json
{
  "ok": true, "architecture": "in-process worker_threads control plane (9 isolated services)",
  "serviceCount": 9, "up": 9,
  "services": [{ "name": "identity", "health": { "ok": true, "service": "identity" }, "worker": { "name": "identity", "up": true, "restarts": 0, "calls": 0, "errors": 0, "lastLatencyMs": 0 } }],
  "adminTokenSource": "kms:vault-transit", "kms": { "provider": "vault-transit", "available": true, "keyId": "transit/agi-admin-token" },
  "adminInitError": null
}
```

服务的业务动作经 `/api/cp/<service>/<action>`（`POST`）；服务清单见 `platform/README.md`。健康响应**不得**泄露令牌、密钥、绝对路径或内部拓扑细节。

## 5. 同步中继（密文块）

### 5.1 信封（唯一允许的字段集合）

`format`, `v`, `alg`, `kdf`, `iter`, `m`, `t`, `p`, `salt`, `iv`, `data`。

约束：
- **未知字段一律拒收**（防明文夹带）；
- `data`、`salt`、`iv` 必须是 base64（`[A-Za-z0-9+/=]`）；`data` 至少 48 字符且长度 4 的倍数；
- 单块上限 **512 KiB**（加密后信封序列化字节数）；每命名空间保留最近 **128** 块；
- 中继**不得**尝试解密，**不得**记录明文；
- 响应不得回显信封以外的用户数据。

### 5.2 接口

| 方法与路径 | 请求 | 响应 |
|------------|------|------|
| `POST /api/sync/push` | `{ns, key, env, at?}` | `{ok, key, at, size, blocks}` |
| `GET /api/sync/pull?ns=&since=` | — | `{ok, ns, blocks:[{key, at, env}], cursor}` |
| `GET /api/sync/status?ns=` | — | `{ok, ns, blocks, bytes, latestAt}` |

校验：
- `ns`：`^[A-Za-z0-9_-]{8,64}$`，否则 `400 bad_namespace`；
- `key`：`^[A-Za-z0-9_-]{16,80}$`，否则 `400 bad_key`（同 key 覆盖）；
- 信封不合规：`400 ciphertext_envelope_required`；
- `since`：毫秒时间戳，仅返回 `at > since` 的块；`pull` 可因体积上限提前截断，调用方用 `cursor` 续拉。

## 6. 能力清单与供应链

- `GET /sbom.json`：`{ok, digest, sbom}`，其中 `sbom.bomFormat = "CycloneDX"`、`specVersion = "1.5"`。
- `GET /build-attestation.json`：`{manifest: {version, generatedAt, artifactCount, rootHash, artifacts[], slo}}`；`artifacts[]` 为公开面文件哈希清单，供第三方核验线上文件未被篡改。

## 7. 错误模型（摘要，完整表见 `errors.json`）

| HTTP | 错误码（示例） | 含义 |
|------|----------------|------|
| 400 | `bad_json`、`bad_namespace`、`bad_key`、`ciphertext_envelope_required`、`token_in_query_rejected` | 请求不合法 |
| 401 | `admin_token_required`、`admin_signature_required`、`admin_signature_invalid`、`admin_session_invalid`、`admin_session_expired` | 认证失败 |
| 403 | `admin_key_revoked`、`forbidden` | 已认证无权限 |
| 404 | `not_found` | 资源不存在 |
| 409 | `rekey_provider_unsupported` | 状态/配置冲突 |
| 413 | `payload_too_large` | 载荷过大（核心反代 20 MiB） |
| 429 | `too_many_attempts` | 限流 |
| 500 | `internal_error` | 服务端错误（不得回显堆栈与路径） |
| 503 | `core-unavailable` | 端侧核心不可用（可降级） |

**必须**：错误响应不得包含堆栈、文件系统绝对路径、环境变量或密钥片段。未知错误码**必须**视为实现缺陷（一致性套件会检查公开响应中出现的错误码均在 `errors.json` 登记）。

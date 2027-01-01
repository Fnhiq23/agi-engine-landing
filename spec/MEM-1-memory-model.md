# MEM-1：记忆数据模型与 Memory Pack v2

状态：稳定（MEM/1.0）· 参考实现：`rust-core`（agi-core 0.1.0）

## 1. 术语

- **记忆记录（Memory Record）**：端侧库中的一条事实/偏好/情景，是系统的最小事实单元。
- **Memory Pack v2**：记忆的可携带交换格式，明文 JSON，可审阅、可校验、可加密。
- **密文包（Encrypted Pack）**：`memory-pack/2-enc`，Memory Pack 的整包口令加密形态。
- **墓碑（Tombstone）**：删除标记。删除后的记录不进入导出包（`exportScope: live-only`），删除事实写入端侧审计链。

## 2. 记忆记录

### 2.1 字段

| 字段 | 类型 | 必须 | 约束 | 说明 |
|------|------|------|------|------|
| `id` | string | 是 | `[A-Za-z0-9_-]{1,40}` | 由输入清洗得到（仅保留 ASCII 字母数字 `_` `-`，截断 40）；为空时由实现生成 |
| `content` | string | 是 | 非空，UTF-8，最多 20000 字符 | 记忆正文（按 Unicode 标量截断） |
| `content_hash` | string | 是 | 64 位小写 hex | `SHA-256(UTF-8(content))` |
| `tags` | string[] | 是 | 可为空数组 | 清洗后的标签 |
| `category` | string | 是 | ≤40 字符，可为空串 | 语义分类（如 `preference`） |
| `kind` | string | 是 | ≤20 字符，默认 `text` | 记忆形态 |
| `source` | string | 是 | ≤24 字符，默认 `manual` | 来源标识 |
| `created_at` | string | 是 | RFC 3339 | 记录创建时间；缺省取当前时间 |
| `occurred_at` | string | 是 | RFC 3339 | 事件发生时间；缺省等于 `created_at` |
| `confidence` | number | 是 | `[0,1]`，默认 `0.8` | 排序权重，**不是**真理概率 |
| `taint_level` | integer | 是 | ≥0，默认 `0` | 污点等级（外部输入隔离用） |
| `sensitivity` | string | 是 | ≤20 字符，默认 `private` | 敏感级别；导出包固定输出 `private` 并拒绝外带授权策略 |
| `version` | integer | 是 | ≥1 | 记录版本（LWW 合并依据之一） |
| `updated_at_ms` | integer | 是 | 毫秒时间戳 | 最近更新时间（LWW 主序） |

### 2.2 语义规则

1. 写入时**必须**重算 `content_hash`；读到 `content_hash` 与重算不一致的记录**必须**拒绝（或标记损坏），不得静默修复。
2. 相同 `id` 的写入按 `(updated_at_ms, version)` 的 LWW 规则合并；`updated_at_ms` 相等时以 `version` 大者为准，再相等时保留先到者（幂等）。
3. 删除（forget）**必须**同时（a）置墓碑、（b）从索引移除（FTS / 向量）、（c）向审计链追加删除事件、（d）不进入后续导出包。
4. 导入（import）**必须**按 `id` 去重且幂等：同 `id` 已存在时按 LWW 决定覆盖或跳过，并统计 `added_*` / `skipped_*`。

## 3. Memory Pack v2（`memory-pack/2`）

### 3.1 顶层结构

```json
{
  "format": "memory-pack/2",
  "manifest": { "...": "见 3.2" },
  "persona": "# Persona\n...",
  "semantic": { "items": [] },
  "episodic": { "items": [] },
  "procedural": { "items": [] },
  "audit": { "algorithm": "sha256-merkle", "leaves": [], "root": "" },
  "grants": { "items": [], "note": "授权决策按设计保留在本机隔离区，不随记忆包外带" }
}
```

- `semantic.items`：语义记忆条目，由库中未删除记录导出，正文截断至 **20000** 字符。
- `episodic.items`：情景记忆条目，最多 **300** 条（按写入序号取最近，输出保持升序），正文截断至 **4000** 字符。
- `procedural.items`：程序性记忆条目；v1.0 参考实现为空数组，但**必须**存在并参与 Merkle 计算。
- `grants.items`：**必须**为空（授权决策不外带）；实现不得在包中携带授权/凭据。

### 3.2 条目字段

语义条目（`type: "semantic"`）：`id`、`type`、`content`、`content_hash`、`tags`、`category`、`kind`、`created_at`、`occurred_at`、`confidence`、`source_type`、`taint_level`、`sensitivity`、`version`。

情景条目（`type: "episodic"`）：`id`、`type`、`content`、`occurred_at`、`created_at`、`valid_to`、`source_type`、`confidence`、`taint_level`、`sensitivity`、`version`。

- 语义条目的 `content_hash` **必须**等于 `SHA-256(UTF-8(content))`（对截断后的正文计算）。
- 条目**可以**携带实现扩展字段；扩展字段参与规范化与哈希（因此接收方必须原样保留未知字段，否则根不一致）。

### 3.3 清单（manifest）

| 字段 | 必须 | 说明 |
|------|------|------|
| `format` | 是 | 固定 `memory-pack/2` |
| `version` | 是 | 固定 `2` |
| `exportedAt` | 是 | RFC 3339 导出时间 |
| `app` | 是 | 导出实现标识（参考实现 `agi-engine`） |
| `counts` | 是 | `{semantic, episodic, procedural, leaves}`，条目数必须与实际数组长度一致 |
| `hashAlg` | 是 | 固定 `sha256` |
| `integrity` | 是 | 人读说明；**不得**声称密码学签名 |
| `policyHash` | 是 | `SHA-256(canonical(policySummary))` |
| `merkleRoot` | 是 | 见 §4 |
| `privacy` | 是 | `{grantsExcluded:true, externalIsolation:true, plaintextOnDeviceOnly:true}` |

`policySummary` 规范对象（键排序后参与哈希）：

```json
{
  "algorithm": "sha256-merkle",
  "exportScope": "live-only",
  "grantsExcluded": true,
  "taintIsolation": true
}
```

## 4. 规范化 JSON 与 Merkle 根

### 4.1 规范化（canonical JSON）

1. 对象键按 **Unicode 码点序（等价于 UTF-8 字节序）** 递归排序；数组保持原序。
2. 字符串按 JSON 标准转义（`"`、`\`、控制字符 `\u00XX`；非 ASCII 字符直接以 UTF-8 输出，不转 `\u`）。
3. 数字按 ECMAScript `JSON.stringify` 规则输出（整数无小数点；浮点按最短往返表示）。
4. 无多余空白；`null` 输出 `null`；布尔输出 `true` / `false`。

> 参考实现为 `rust-core/src/pack.rs::canonical_json` 与前端 `cstr`，二者逐字节对齐；`conformance/runner.mjs` 用独立实现校验样例，确保规范可被第三方复现。

### 4.2 叶子哈希与根

- 叶子集合 = `semantic.items` + `episodic.items` + `procedural.items`，**按此顺序**。
- `leaf_i = hex(SHA-256(UTF-8(canonical(item_i))))`。
- 根计算：空集合时 `root = hex(SHA-256(""))`；否则逐层两两配对 `next = hex(SHA-256(UTF-8(leaf_{2k} + "|" + leaf_{2k+1})))`；奇数个时**最后一个与自身配对**；直到剩 1 个。
- 校验方**必须**重算：`manifest.merkleRoot` 必须等于重算根；若存在 `audit.root`，必须与之相等；`counts.*` 必须与实际长度一致。

> 完整性边界：Merkle 根检测篡改与损坏，**不提供来源认证**。来源认证由端侧审计链的 Ed25519 检查点与 Passkey attestation 提供（MEM-3）。

## 5. 密文包（`memory-pack/2-enc`）

### 5.1 结构

```json
{
  "format": "memory-pack/2-enc",
  "v": 1,
  "kdf": "pbkdf2 | argon2id",
  "alg": "aes-256-gcm | xchacha20-poly1305",
  "iter": 210000,
  "m": 65536, "t": 3, "p": 1,
  "salt": "<base64>",
  "iv": "<base64>",
  "data": "<base64>",
  "manifest": { "merkleRoot": "…", "counts": {…}, "exportedAt": "…", "plaintext": false }
}
```

- `m` / `t` / `p` 仅在 `kdf=argon2id` 时出现；`iter` 仅在 `kdf=pbkdf2` 时语义有效（参考实现对两种 KDF 都输出 `iter` 字段）。
- `salt` **必须** 16 字节随机；`iv`：AES-256-GCM 为 12 字节，XChaCha20-Poly1305 为 24 字节。
- `data` 为整包明文（可读 JSON 的 UTF-8 字节）加密后的密文与认证标签拼接（GCM tag 16 字节；XChaCha20-Poly1305 tag 16 字节）。
- 默认参数：PBKDF2-HMAC-SHA256 `iter=210000`；Argon2id `m=65536 KiB, t=3, p=1`（v0x13）。
- 解密后**必须**按 §4 重算 Merkle 根并与 `manifest.merkleRoot` 比对；不通过必须拒绝。
- `manifest` 不加密，只允许包含 `merkleRoot` / `counts` / `exportedAt` / `plaintext`；**不得**含明文正文、标签、路径或用户标识。

### 5.2 口令处理

- 口令不得落盘、不得写入日志或遥测；派生密钥只在内存中存活于加解密期间。
- 口令强度由调用方负责；实现**必须**拒绝空口令（`passphrase-required`）。

## 6. 同步块信封（摘要）

跨设备同步只传密文块，信封字段与约束见 MEM-2 §5 与 `schemas/sync-envelope.schema.json`。**不得**在信封中夹带 Memory Pack 明文字段。

## 7. 兼容性检查清单

实现方自检（对应 `conformance/runner.mjs --self-test`）：

- [ ] `examples/pack-v2.example.json` 通过 `schemas/memory-pack.schema.json`
- [ ] 重算 Merkle 根等于样例 `manifest.merkleRoot` 与 `audit.root`
- [ ] 改写任意条目正文后重算根**不**等于样例根
- [ ] `examples/encrypted-pack.example.json` 通过 `schemas/encrypted-pack.schema.json`
- [ ] `examples/sync-envelope.example.json` 通过 `schemas/sync-envelope.schema.json`
- [ ] 拒绝空口令；解密后根不匹配时拒绝

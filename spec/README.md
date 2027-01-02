# MEM/1.0 规范集

本目录是 AGI Engine **记忆全球基础设施**的规范性文本。实现方以本目录为准，不以产品文档或营销文案为准。

## 1. 文档结构

| 文件 | 规范性 | 说明 |
|------|--------|------|
| `MEM-1-memory-model.md` | 是 | 记忆记录、Memory Pack v2、规范化 JSON、Merkle 根、密文包 |
| `MEM-2-wire-protocol.md` | 是 | HTTP 合约：端侧核心、同步中继、控制面、管理面认证、错误模型 |
| `MEM-3-trust-and-erasure.md` | 是 | 密钥层次、KMS 托管、审计链、可验证擦除、隐私边界 |
| `schemas/*.schema.json` | 是 | JSON Schema 2020-12（机器可读约束；与文本冲突时以文本为准并视为规范缺陷） |
| `errors.json` | 是 | 错误码登记表（唯一来源） |
| `examples/*.json` | 是（样例） | 由 `conformance/runner.mjs` 校验，必须可重算 |

## 2. 规范性用语

「必须 / MUST」「不得 / MUST NOT」「应当 / SHOULD」「不得（建议）/ SHOULD NOT」「可以 / MAY」按 RFC 2119 解释。

## 3. 版本与兼容

- 协议标识：`MEM/1.0`。`1.x` 内的增量**不得**改变既有字段语义，只允许新增可选字段；接收方**必须**忽略未知字段（但 MEM-2 §5 的密文信封是例外：未知字段一律拒收，防止明文夹带）。
- 破坏性变更必须升主版本（`MEM/2.0`），并在 `spec/` 保留旧版本文本至少一个产品次版本周期。
- 实现**必须**在能力清单中声明所实现的协议与扩展（见 MEM-2 §6）。

## 4. 一致性等级

| 等级 | 要求 |
|------|------|
| L0 | 能读写 `memory-pack/2`；规范化 JSON 与 Merkle 根与 `examples/` 一致；能识别 `memory-pack/2-enc` |
| L1 | L0 + 端侧核心语义（记忆增删查、检索、包导入导出、审计链校验） |
| L2 | L1 + 密文中继（拒收明文/未知字段）+ 管理面默认拒绝 + 公开面不含部署路径 |
| L3 | L2 + 运维要求（密钥托管/轮换、审计留存、备份恢复、事故演练）——见 `docs/OPERATIONS.md` |

一致性由 `conformance/runner.mjs` 判定：
- L0：`--self-test`
- L1/L2：`--level L1|L2 --base <url>`
- L3：L2 通过且运维 runbook 可执行（人工审计项）

## 5. 参考实现对照

| 规范条款 | 参考实现位置（v5.26） |
|----------|------------------------|
| MEM-1 数据模型 / Pack / 密文包 | 私有源仓 `rust-core/src/memory.rs`、`pack.rs`、`crypto.rs` |
| MEM-2 端侧核心接口 | 私有源仓 `rust-core/src/http.rs` |
| MEM-2 同步中继 | `.publish-runtime/server.mjs`（`/api/sync/*`）、私有源仓 `platform/services/sync.mjs` |
| MEM-2 控制面与管理面 | 私有源仓 `platform/index.mjs`、`platform/lib/adminsign.mjs` |
| MEM-3 KMS 托管 | 私有源仓 `platform/lib/kms.mjs`、`platform/vault-bootstrap.mjs`、`platform/admin-token.mjs` |
| MEM-3 资产密封 | 私有源仓 `platform/private-assets.mjs`、`platform/runtime-assets.mjs` |

## 6. 与产品版本的关系

协议版本 `MEM/1.0` 不随产品版本号变化。产品版本（`v5.x`）只表示参考实现的迭代；对协议的兼容性以本目录与 `conformance/` 结果为准。

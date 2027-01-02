# 架构

对应协议：`MEM/1.0` ｜ 参考实现：`v5.26`

## 1. 组件与职责

| 组件 | 位置 | 职责 | 不做什么 |
|------|------|------|----------|
| 端侧核心 `agi-core` | 私有源仓 `rust-core/`（本地侧车 `127.0.0.1:8791`） | SQLCipher 记忆库、FTS5 + sqlite-vec 混合检索、Memory Pack 导入导出、审计链与 Ed25519 检查点、Passkey 验签/attestation、本地金库 | 不联网、不持有云端凭据、不做模型推理 |
| 应用壳 PWA | `app.html` / `platform-ui.js` | 本地优先交互、记忆管理、平台面板 | 不上传明文记忆 |
| 运行时网关 | `.publish-runtime/server.mjs`（`:3000`） | 静态资源、`/api/core/*` 同源反代、`/api/sync/*` 密文中继、既有业务接口 | 不解密同步块、不落盘记忆明文 |
| 控制面 | 私有源仓 `platform/index.mjs` + `platform/services/*`（9 个 worker 线程服务） | identity / grant / sync / content / agent / ledger / audit / observability / gateway | 不存记忆正文 |
| 管理面 | 私有源仓 `platform/lib/adminsign.mjs`、`kms.mjs` | Ed25519 签名校验、短时内存会话、令牌 KMS 封装、轮换、限流、审计 | 不把令牌/私钥写入日志或磁盘明文 |
| 密钥托管 | Vault Transit（本机）或云 KMS 适配器 / 本地 KEK | 封装 `admin-token.sealed` | 不保管用户记忆密钥（口令派生在设备侧） |
| 模型运行时 | `.publish-runtime/{plm,llm,bridge,fabric}` | 推理服务（回环端口） | 明文权重不落磁盘（tmpfs 运行） |

## 2. 请求路径

```
浏览器 ──TLS──▶ 托管网关 ──▶ Node :3000 ──┬─▶ /api/core/* ──▶ agi-core 127.0.0.1:8791
                                           ├─▶ /api/sync/* ──▶ 密文块存储（仅信封）
                                           ├─▶ /api/cp/*   ──▶ 控制面 9 服务（管理面鉴权）
                                           └─▶ 静态资源（public/）
推理链：Node ──▶ fabric 8718 ──▶ plm 8716 / llm 8717 / bridge 8710（均 127.0.0.1）
```

要点：
- 所有推理端口只绑回环，外部不可直连；网关是唯一入口。
- 托管网关会消费 `Authorization` 头，因此线上管理令牌统一用 `x-agi-admin-token`（或 Ed25519 签名头）。
- `/api/core/*` 反代只转发固定前缀，不做任意 URL 转发；核心未启动返回 `503 core-unavailable` 且不阻断其他功能。

## 3. 数据流：一条记忆的一生

1. **写入**：应用 → `POST /api/core/memories` → 清洗 `id`、截断正文、计算 `content_hash` → SQLCipher 落盘 → FTS/向量索引 → 审计追加。
2. **导出**：`export-pack` → 未删除条目 → `memory-pack/2`（明文、可审阅）或 `2-enc`（口令加密）。
3. **跨设备**：应用在本地加密成密文信封 → `/api/sync/push` → 中继只存信封；另一设备 `pull` 后在本地解密、校验 Merkle 根、按 LWW 合并。
4. **删除**：`delete` → 墓碑 + 索引清除 + 审计事件 → 后续导出不含该条；同步覆盖旧密文块。

## 4. 控制面 9 服务

`identity`（设备身份 EdDSA）、`grant`（授权范围：`memory.read/write`、`content.submit`、`agent.run`、`sync.sync`、`ledger.read`）、`sync`（密文块与 CRDT 合并校验）、`content`（内容管线）、`agent`（编排）、`ledger`（账本）、`audit`（审计）、`observability`（指标/追踪）、`gateway`（路由/聚合）。服务以 worker 线程隔离，单个崩溃不影响进程；health 报告每个 worker 的重启/调用/错误/延迟。

## 5. 关键设计取舍（ADR 摘要）

- 端侧事实源 + 开放格式：[`docs/adr/0001`](adr/0001-open-memory-format-and-device-sovereignty.md)
- 管理面 Ed25519 + KMS 托管：[`docs/adr/0002`](adr/0002-admin-plane-ed25519-and-kms-custody.md)
- 运行时资产密文落盘 + tmpfs 运行：[`docs/adr/0003`](adr/0003-runtime-assets-encrypted-at-rest-tmpfs.md)

## 6. 已知结构性限制

- 单机运行时：无多副本共识、无跨区复制；同步中继是单点存储（可用文件备份恢复）。
- 控制面服务同进程（worker 线程）隔离，不是进程级沙箱。
- 中继不提供匿名网络层；元数据（IP/时序）对运营方可见。
- 语义检索依赖本机向量模型；模型缺失时降级为词法哈希并在 health 标注。

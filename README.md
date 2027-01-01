# AGI Engine — 记忆全球基础设施与开放协议

> **定位**：隐私优先的**记忆全球基础设施**。以「记忆属于用户」为第一公理：记忆用开放格式留在用户设备，可携带、可审阅、可验证擦除；跨设备只走**密文中继**；云端只托管密文、策略与可审计的控制面。
>
> **协议版本**：`MEM/1.0`（本仓库 `spec/` 为规范性文本） · **参考实现**：`agi-engine v5.26`（`rust-core` 端侧核心 + `platform` 控制面 + 加密运行时）

本仓库是 AGI Engine 的公开工程落盘：协议规范（`spec/`）、可执行一致性套件（`conformance/`）、零依赖参考 SDK（`sdk/`）、生产工程文档（`docs/`）与端侧/控制面公开源码（`rust-core/`、`platform/`）。

---

## 1. 设计公理（不可交易）

| # | 公理 | 工程含义 |
|---|------|----------|
| A1 | **用户主权** | 事实源在用户设备（SQLCipher 本地库）；服务端不存记忆正文；授权决策留在本机隔离区，不随记忆包外带（`grantsExcluded`） |
| A2 | **开放格式** | 记忆以 `memory-pack/2` 规范化 JSON 导出，明文可审阅、SHA-256 可校验；任何实现可读写 |
| A3 | **可验证** | 每条记忆有内容哈希；整包有 Merkle 根；端侧有只追加审计链与 Ed25519 检查点；擦除可验证 |
| A4 | **最小信任** | 跨设备同步只接受密文信封（未知字段/明文载荷一律拒收）；管理面默认拒绝、Ed25519 签名 + KMS 封装令牌 + 短时内存会话 |

不满足 A1–A4 的实现**不构成** MEM/1.0 一致性实现（见 [`spec/README.md`](spec/README.md)）。

---

## 2. 规范地图（规范性）

| 文档 | 内容 | 状态 |
|------|------|------|
| [`spec/MEM-1-memory-model.md`](spec/MEM-1-memory-model.md) | 记忆记录、Memory Pack v2、规范化 JSON / Merkle 根、密文包 | 稳定 |
| [`spec/MEM-2-wire-protocol.md`](spec/MEM-2-wire-protocol.md) | 端侧核心 / 同步中继 / 控制面 HTTP 合约、管理面认证、错误模型 | 稳定 |
| [`spec/MEM-3-trust-and-erasure.md`](spec/MEM-3-trust-and-erasure.md) | 密钥层次、KMS 托管、审计链、可验证擦除、隐私与合规边界 | 稳定 |
| [`spec/schemas/`](spec/schemas/) | 上述文本的机器可读 JSON Schema | 稳定 |
| [`spec/errors.json`](spec/errors.json) | 错误码登记表（唯一定义源） | 稳定 |
| [`spec/examples/`](spec/examples/) | 规范样例（含可重算的 Merkle 根） | 稳定 |

非规范性但生产必需：[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)（架构）、[`docs/THREAT-MODEL.md`](docs/THREAT-MODEL.md)（威胁模型）、[`docs/OPERATIONS.md`](docs/OPERATIONS.md)（SLO / 部署 / 密钥轮换 / 事故响应）、[`docs/PRIVACY-AND-DATA-SOVEREIGNTY.md`](docs/PRIVACY-AND-DATA-SOVEREIGNTY.md)、[`docs/adr/`](docs/adr/)（架构决策记录）。

## 3. 架构总览

```mermaid
flowchart LR
  subgraph Device["用户设备（事实源）"]
    UI["PWA / 桌面壳"] --> CORE["agi-core（Rust）<br/>SQLCipher · FTS5 · sqlite-vec<br/>审计链 · Ed25519 检查点"]
    PACK["Memory Pack v2<br/>明文可审阅 / 密文可携带"]
  end

  subgraph Edge["运行时网关（仅同源反代）"]
    GW["server.mjs :3000<br/>静态托管 · /api/core 反代<br/>/api/sync 密文中继"]
  end

  subgraph Cloud["控制面（9 个隔离服务）"]
    CP["identity · grant · sync · content<br/>agent · ledger · audit · observability · gateway"]
    ADM["管理面<br/>Ed25519 签名 + KMS 封装令牌<br/>短时会话 · 轮换 · 限流 · 审计"]
  end

  subgraph KMS["密钥托管"]
    VAULT["HashiCorp Vault Transit<br/>（默认，最小权限策略）"]
    CLOUDKMS["aws-kms / aliyun-kms 适配器<br/>（mock 已验证，待真实凭据）"]
  end

  UI -- "仅密文信封" --> GW
  GW --> CP
  CP --> ADM
  ADM --> VAULT
  ADM -.-> CLOUDKMS
  CORE <--> PACK
```

**数据边界**：记忆正文只在设备与用户自选的模型服务商之间流动；同步中继只落密文块；服务端运行时权重以密文包落盘、仅在 tmpfs 解密运行（见 ADR-0003）。

---

## 4. 仓库地图

```
spec/          协议规范（MEM-1/2/3）、JSON Schema、错误码登记、规范样例
conformance/   可执行一致性套件（离线自检 + 在线探测），零第三方依赖
sdk/           参考客户端（Node.js，零依赖）
docs/          架构、威胁模型、运维手册、隐私设计、ADR
rust-core/     端侧记忆核心（Rust：SQLCipher/向量检索/审计链/Passkey attestation）
platform/      控制面 9 服务、MCP、KMS 适配器、资产密封工具
app.html       本地优先 PWA 应用壳（公开面）
```

发布面由白名单门禁控制（默认拒绝）；任何新增公开文件必须显式确权。

---

## 5. 快速开始

### 5.1 端侧核心（Rust）

```bash
cd rust-core
cargo test                 # 知识与格式/加密/审计/Passkey 自测
cargo build --release      # 产出 target/release/agi-core
agi-core remember "用户偏好手冲咖啡，耶加雪菲" --tags 咖啡,偏好 --category preference
agi-core search "咖啡" --k 5
agi-core pack export out.json          # Memory Pack v2（明文可审阅）
agi-core pack verify out.json          # 重算 Merkle 根
```

语义向量模型（bge-small-zh-v1.5，Apache-2.0）不随公开仓库分发：设置 `AGI_CORE_EMBED_MODEL` 指向自备模型目录，缺失时回退 `hash:sha256-512` 词法哈希并在 health 中标注模式。

### 5.2 一致性套件

```bash
node conformance/runner.mjs --self-test                      # 离线：Schema/样例/规范化 JSON/Merkle 自检
node conformance/runner.mjs --base http://127.0.0.1:3000     # 在线：只读探针（不改数据）
node conformance/runner.mjs --base <url> --level L2          # 含密文中继写入-回读（仅测试命名空间）
```

### 5.3 控制面与管理面

```bash
node platform/kms-cloud-acceptance.mjs --json    # 验收当前配置的远程 KMS（vault-transit / aws-kms / aliyun-kms）
node platform/admin-key.mjs generate             # 生成 Ed25519 管理密钥
node platform/admin-key.mjs login                # 签发 15 分钟内存会话
```

运维步骤（Vault 引导、令牌轮换 `rekey` / `reseal`、备份恢复、事故响应）见 [`docs/OPERATIONS.md`](docs/OPERATIONS.md)。

---

## 6. 一致性等级

| 等级 | 覆盖 | 判定 |
|------|------|------|
| **L0 数据格式** | Memory Pack v2 读写、规范化 JSON、Merkle 根、密文包 | `runner.mjs --self-test` 全过 + 自实现可重算样例根 |
| **L1 端侧核心** | `/api/core/*`（记忆/检索/包/审计/Passkey） | 通过 L0 且核心接口行为符合 MEM-2 §4 |
| **L2 中继与控制面** | 密文中继拒收明文、管理面默认拒绝、公开面不含部署路径 | 通过 L0 且 `--level L1/L2` 在线探针全过 |
| **L3 生产运维** | SLO、密钥托管与轮换、审计、备份恢复、事故演练 | 通过 L2 且 [`docs/OPERATIONS.md`](docs/OPERATIONS.md) 全部 runbook 可执行 |

参考实现声明：`v5.26` 达成 **L3**（边界见 §7）。

---

## 7. 诚实边界（不夸大）

- **不是云记忆库**：服务端不持有可读记忆正文；跨设备同步是密文块中继，不是服务端检索。
- **不是 AGI**：项目是确定性的记忆与编排基础设施，不宣称通用人工智能、意识或自主智能体。
- **密钥托管**：线上管理令牌由本机 HashiCorp Vault Transit 封装（file 存储 + 自动解封，unseal key 仍在本机 0600 文件）；`aws-kms` / `aliyun-kms` 适配器已通过本地 HTTP mock 端到端验收（真实 SigV4 / RPC 验签），**未接入真实云账号**。
- **运行时机密**：服务端模型权重以密文包磁盘存放，仅在 tmpfs 解密运行；同机 root / 容器逃逸仍可读取 tmpfs 与进程内存；推理 API 可被黑盒查询（不等于权重文件可下载）。
- **Merkle 完整性 ≠ 密码学签名**：Pack 的 Merkle 根用于篡改检测；来源认证依赖 Ed25519 设备检查点 / Passkey attestation。
- **跨设备 E2EE 中继已实现的是密文块同步**；第三方导入的互操作性以本规范为准，不宣称已有第三方实现。

---

## 8. 版本、治理与许可

- 内部报告与部署侧运维资产不随公开仓分发；公开面由白名单门禁控制，默认拒绝。
- 协议版本独立于产品版本：`MEM/1.0` 由规范文本定义，变更走 [`GOVERNANCE.md`](GOVERNANCE.md) 的 RFC 流程；产品变更见 [`CHANGELOG.md`](CHANGELOG.md)。
- 安全披露：[`SECURITY.md`](SECURITY.md)。参与贡献：[`CONTRIBUTING.md`](CONTRIBUTING.md) 与 [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)。
- 许可：代码 MIT（见 [`LICENSE`](LICENSE)）；项目名与标识不在 MIT 授权范围内（见 [`NOTICE`](NOTICE)）。

## 工程化

```bash
npm run lint     # 前端内联脚本 + 后端全部 mjs 语法检查
npm run test:fast  # 快速冒烟（deep-hardening + v5.27 专项）
npm test         # 一键 CI：lint → smoke → Node e2e → Python e2e（需本地 3000 已发布）
npm run bench    # 性能压测（环境自描述，c=1/4/16/64）
```

安全基线：全站 CSP（object-src none / base-uri self / frame-ancestors self）+ XFO/COOP/Permissions-Policy；就绪 `/readyz` 与存活 `/healthz` 分离；全链路 x-request-id；客户端错误上报限流环形缓冲。

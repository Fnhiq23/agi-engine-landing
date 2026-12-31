# agi-core —— AGI Engine 端侧记忆核心（Rust）

把《个人 AI 记忆 OS》里原先只在 Node/浏览器原型中的端侧能力，落成一个**可编译、可测试、可被同源运行时调用**的 Rust 核心：
SQLite WAL + 中文 FTS5 + sqlite-vec 混合检索、Memory Pack v2 双端互通、Argon2id 本地金库、只追加审计链 + Ed25519 设备检查点、Passkey（WebAuthn ES256）验签。

> 定位：端侧事实源与安全边界；不伪装成云端控制面，也不虚构尚未实现的能力（见文末「诚实边界」）。

## 构建与测试

```bash
cd rust-core
cargo test                 # 16 个单测：检索/包/加密/金库/审计/Passkey
cargo build --release      # 产出 target/release/agi-core（约 3.2MB）
```

运行环境：Rust 1.99+；依赖 `rusqlite`（bundled SQLite 3.46，含 FTS5）与 `sqlite-vec 0.1.9`（静态编译 `vec0`，无需系统 sqlite3）。

## 与运行时接通

`.publish-runtime/server.mjs` 会在首次访问 `/api/core/*` 时**懒启动**本机侧车（仅绑 `127.0.0.1:8791`）：

```bash
PORT=3000 node server.mjs          # 侧车自动拉起：agi-core --db <DATA_DIR>/core/core.db serve --port 8791
```

可用环境变量：`AGI_CORE_BIN`（二进制路径）、`AGI_CORE_PORT` / `AGI_CORE_URL`（侧车地址）、`AGI_CORE_DB`（数据库路径）、`AGI_CORE_RP_ORIGIN`（Passkey 允许来源）。
二进制缺失或未启动时 `/api/core/*` 返回 `503 {error:"core-unavailable", fallback:true}`，前端记忆页自动显示离线，不影响其余功能。

记忆页（TAB: 记忆）新增「Rust 端侧核心」状态条与「⇩ 同步到端侧核心」：把浏览器 `GAME.memories` 批量写入端侧库并建立中文 FTS5/向量索引，随后可在状态条看到真实 SQLite/vec 版本、记忆条数、审计链条数。

## CLI 速查

全局 `--db <path>`（默认 `$AGI_CORE_DB` 或 `~/.agi-engine/core.db`）；口令可用 `--passphrase` 或 `$AGI_CORE_PASSPHRASE`；所有命令输出单行 JSON，失败退出码非 0。

```bash
agi-core init
agi-core remember "用户喜欢喝手冲咖啡，偏爱耶加雪菲" --tags 咖啡,偏好 --category preference
agi-core search "咖啡" --k 5
agi-core list --limit 20
agi-core forget <id>
agi-core stats

agi-core pack export out.json                              # 明文包（与前端 Memory Pack v2 同构）
agi-core pack export out-enc.json --passphrase P --kdf pbkdf2   # 浏览器可解密（默认）
agi-core pack export out-argon.json --passphrase P --kdf argon2id
agi-core pack verify out.json
agi-core pack import out-enc.json --passphrase P
agi-core pack encrypt in.json out.json --passphrase P --kdf pbkdf2|argon2id
agi-core pack decrypt out-enc.json out.json --passphrase P

agi-core audit verify                                      # 本地 SQLite 审计链
agi-core audit verify --file .zk-selfhost-data/audit.jsonl # 运行时审计链（与 Node 同公式）
agi-core audit append chat --meta '{"chars":120}'
agi-core audit sign                                        # Ed25519 检查点（seq/head/Merkle 根）

agi-core vault init --passphrase P                         # 随机主密钥由 Argon2id 包裹
agi-core vault put api_token "sk-..." --passphrase P
agi-core vault get api_token --passphrase P
agi-core vault status

agi-core passkey selftest                                  # 软件模拟 P-256 认证器端到端自测
agi-core passkey challenge
agi-core passkey register <cred_id> --cose <b64|@file> --rp-id example.com --name 本机
agi-core passkey list
agi-core passkey verify <cred_id> --challenge C --client-data B64 --auth-data B64 --sig B64 --origin https://example.com

agi-core serve --port 8791 --bind 127.0.0.1
```

## HTTP 接口（侧车，127.0.0.1）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/core/health` | 版本/能力/计数/设备公钥（供前端状态条） |
| GET | `/api/core/stats` | 表计数、WAL、SQLite/vec 版本、库体积 |
| GET/POST | `/api/core/memories` | 列表 / 写入（`NewMemory`） |
| POST | `/api/core/memories/batch` | 批量同步（≤5000 条），按 id upsert |
| POST | `/api/core/memories/delete` | 软删除并移除索引 |
| GET | `/api/core/search?q=&k=` | 中文 FTS5(bm25) + sqlite-vec(kNN) RRF 混合检索 |
| POST | `/api/core/export-pack` | 导出明文包；带 `passphrase` 返回 `memory-pack/2-enc` |
| POST | `/api/core/import-pack` | 校验/解密后按 id 去重导入 |
| GET | `/api/core/audit/verify` | 校验本地审计链 |
| POST | `/api/core/audit/sign` | Ed25519 设备检查点 |
| POST | `/api/core/passkey/challenge` | 签发一次性挑战（5 分钟） |
| POST | `/api/core/passkey/register` | 保存 COSE ES256 公钥 |
| POST | `/api/core/passkey/verify` | 校验 assertion（rpIdHash/UP/签名/计数器，消费挑战） |
| GET | `/api/core/passkey/list` | 已登记凭据 |

同源入口由 `server.mjs` 的 `/api/core/*` 反代，请求体上限 20MB；侧车自身限制 16MB。

## 存储与协议

- **SQLite（WAL）**：`memories`（含 `content_hash`/双时态/taint/sensitivity/软删除）、`episodic`、`memories_fts`（FTS5，`unicode61`）、`memories_vec`（`vec0 float[256]`）、`audit_log`、`secrets`、`passkeys`/`passkey_challenges`、`pack_imports`；新建库文件权限 0600。
- **中文检索**：索引端写入 CJK bigram + 单字 + 英文词；查询端 bigram（单字查询走单字），MATCH 内转义双引号防注入；bm25 排序。向量为**离线特征哈希**（bigram/英文词 + 弱单字特征，SHA-256 分桶，L2 归一化），kNN 后按余弦 ≥0.18 过滤，再与 FTS 做 RRF（`1/(60+rank_fts) + 0.7/(60+rank_vec)`）并给原文子串轻加权。
- **Memory Pack v2**：`canonical_json` 与前端 `cstr` 逐字节一致（键字典序、无空格、数字规范），叶子 `sha256(canonical(unit))`，Merkle 奇偶补自身；导入前核对清单计数、根、审计段根、逐条 `content_hash`；同 id 已存在（含软删除占位）不覆盖。
- **加密**：`memory-pack/2-enc` 外层仅 `format/v/kdf/alg/iter/salt/iv/data/manifest`；`PBKDF2-SHA256`（210k，和浏览器 `SecureVault` 互通）与 `Argon2id`（m=64MiB,t=3,p=1，端侧/CLI）均支持；AES-256-GCM 12 字节 IV，密文含 16 字节 tag。
- **本地金库**：随机 32 字节主密钥 → Argon2id 派生 KEK 包裹 → `vault_wrap`；`secrets` 条目以主密钥 AES-256-GCM 加密，口令不落盘。
- **审计链**：`leaf=sha256(kind|ts|canonical(clean_meta))`、`hash=sha256(prev|leaf)`，`prev` 首条为 `genesis`；`clean_meta` 过滤 `content/text/prompt/message/query/title/url/token/key/pass/email/ip`，数值取整、字符串白名单截 40 字符；检查点对 `agi-audit-checkpoint-v1|seq|head|merkleRoot|ts` 做 Ed25519 签名。
- **Passkey**：仅 ES256（COSE kty=2/alg=-7/crv=1），校 `clientDataJSON.type=webauthn.get`、challenge、origin 属于 rp_id（可配 `AGI_CORE_RP_ORIGIN` 精确匹配）、`rpIdHash`、UP 位、签名计数器不回退，签名数据为 `authData || SHA-256(clientDataJSON)`。

## 诚实边界（未做/不冒充）

- **Secure Enclave / TPM / 硬件 Passkey**：当前是软件实现与验签逻辑，未接入平台安全芯片；`passkey selftest` 用软件 P-256 认证器验证算法链，不代表已接系统生物识别。
- **Passkey 注册 attestation**：端侧信任本地注册仪式，只保存公钥；不验证厂商 attestation 证书链。
- **向量语义**：是本地确定性词法特征哈希，不是神经网络 embedding；同义改写召回有限，未加载外部向量模型。
- **SQLite 全库静态加密**：未做（未引入 SQLCipher）；当前只对金库条目与导出的密文包加密，主库正文为本地明文（权限 0600）。
- **CRDT 自动合并 / 云控制面九服务 / GPU 池 / Agent 沙箱 / 账本分账**：不在本 crate 范围，未实现。
- **Argon2id 密文包与浏览器**：浏览器 `SecureVault` 只支持 PBKDF2-SHA256；Rust 导出 `--kdf argon2id` 的包需用 Rust 端解密/导入（默认 `--kdf pbkdf2` 才保证浏览器可解）。

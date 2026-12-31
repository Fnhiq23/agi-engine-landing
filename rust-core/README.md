# agi-core —— AGI Engine 端侧记忆核心（Rust）

把《个人 AI 记忆 OS》里原先只在 Node/浏览器原型中的端侧能力，落成一个**可编译、可测试、可被同源运行时调用**的 Rust 核心：
SQLCipher 全库静态加密 + SQLite WAL + 中文 FTS5 + sqlite-vec 混合检索（本地 ONNX bge-small-zh-v1.5 神经语义向量）、Memory Pack v2 双端互通、Argon2id 本地金库（XChaCha20-Poly1305，旧 AES-256-GCM 可读）、只追加审计链 + Ed25519 设备检查点（可选 TPM 2.0 硬件 ECDSA 双签）、Passkey（WebAuthn ES256）验签与注册 attestation 校验（none/packed/fido-u2f/tpm/android-key/apple，含 OCSP/CRL 吊销与 FIDO MDS 元数据）。

> 定位：端侧事实源与安全边界；不伪装成云端控制面，也不虚构尚未实现的能力（见文末「诚实边界」）。

## 构建与测试

```bash
cd rust-core
cargo test                 # 22 个单测：检索/包/加密/金库/审计/Passkey 全格式 attestation/吊销/MDS/向量/硬件/库加密
cargo build --release      # 产出 target/release/agi-core（约 37MB，含 SQLCipher + ONNX Runtime 静态链接）
```

运行环境：Rust 1.99+；依赖 `rusqlite`（`bundled-sqlcipher-vendored-openssl`，SQLCipher 4.x，含 FTS5）、`sqlite-vec 0.1.9`（静态编译 `vec0`）、`fastembed 8.1.2`（本地 ONNX 推理）、`tss-esapi 7.6`（Linux TPM 2.0，需系统 `libtss2-dev`，feature `tpm` 默认开启）。

本地语义模型：`models/bge-small-zh-v1.5/`（BAAI/bge-small-zh-v1.5 量化 ONNX，Apache-2.0，512 维 CLS + L2 归一化）。**v5.19 起模型文件不随公开仓库分发**（核心资产由服务端私有卷持有，服务端通过 `AGI_CORE_EMBED_MODEL` 指向 `.publish-runtime/models/bge-small-zh-v1.5`）；自建时请自行下载模型放到 `rust-core/models/bge-small-zh-v1.5/` 或设置 `AGI_CORE_EMBED_MODEL`。查找顺序 `AGI_CORE_EMBED_MODEL` → 仓库 `models/` → 二进制旁 `models/` → 当前目录 `models/`；缺失或 `AGI_CORE_EMBED_DISABLE=1` 时回退 `hash:sha256-512` 词法哈希，并在 health 中明确标注模式（`cargo test` 在无模型时同样降级通过）。

## 与运行时接通

`.publish-runtime/server.mjs` 会在首次访问 `/api/core/*` 时**懒启动**本机侧车（仅绑 `127.0.0.1:8791`）：

```bash
PORT=3000 node server.mjs          # 侧车自动拉起：agi-core --db <DATA_DIR>/core/core.db serve --port 8791
```

可用环境变量：`AGI_CORE_BIN`（二进制路径）、`AGI_CORE_PORT` / `AGI_CORE_URL`（侧车地址）、`AGI_CORE_DB`（数据库路径）、`AGI_CORE_RP_ORIGIN`（Passkey 允许来源）、`AGI_CORE_DB_KEY`（64 位 hex 库密钥，缺省读写 `<db>.key`，0600）、`AGI_CORE_EMBED_MODEL`（模型目录）、`AGI_CORE_EMBED_DISABLE=1`（强制哈希回退）、`AGI_CORE_WEBAUTHN_ROOTS`（attestation 信任根 PEM 文件）、`AGI_CORE_REVOCATION`（`off|soft|strict`，默认 `soft`）、`AGI_CORE_HTTP_TIMEOUT_MS`（默认 4000）、`AGI_CORE_HTTP_ALLOW_PRIVATE=1`（允许吊销/MDS 抓取访问 localhost/私网，默认拒绝以防 SSRF）、`AGI_CORE_MDS_BLOB` / `AGI_CORE_MDS_URL`（FIDO MDS BLOB 的本地 JWT 文件或拉取地址）、`AGI_CORE_MDS_ROOT`（MDS BLOB 签名证书信任根 PEM）、`AGI_CORE_TPM_TCTI`（如 `device:/dev/tpmrm0` 或 `swtpm:host=127.0.0.1,port=2321`）。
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
agi-core pack encrypt in.json out.json --passphrase P --kdf pbkdf2|argon2id [--cipher aes-256-gcm|xchacha20-poly1305]
agi-core pack decrypt out-enc.json out.json --passphrase P

agi-core audit verify                                      # 本地 SQLite 审计链
agi-core audit verify --file .zk-selfhost-data/audit.jsonl # 运行时审计链（与 Node 同公式）
agi-core audit append chat --meta '{"chars":120}'
agi-core audit sign                                        # Ed25519 检查点（seq/head/Merkle 根）

agi-core vault init --passphrase P                         # 随机主密钥由 Argon2id 包裹
agi-core vault put api_token "sk-..." --passphrase P
agi-core vault get api_token --passphrase P
agi-core vault status

agi-core passkey selftest                                  # packed 全流程 + TPM/android-key/Apple + OCSP/CRL + FIDO MDS 自测
agi-core passkey challenge
agi-core passkey register <cred_id> --cose <b64|@file> --rp-id example.com --name 本机
agi-core passkey register <cred_id> --attestation <b64|@file> --client-data <b64|@file> --challenge C \
   --rp-id example.com --origin https://example.com --name 本机           # 校验 attestationObject
agi-core passkey list
agi-core passkey verify <cred_id> --challenge C --client-data B64 --auth-data B64 --sig B64 --origin https://example.com

agi-core hardware status                                   # 探测 TPM 2.0 并打印派生公钥
agi-core hardware sign "hello"                             # TPM 内 ECDSA P-256 签名（DER hex）
agi-core hardware selftest                                 # 真实签名/验签/篡改拒绝/换签名稳定性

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
| POST | `/api/core/passkey/register` | 保存 COSE ES256 公钥；带 `attestationObject`+`clientDataJSON`+`challenge` 时走完整 attestation 校验 |
| POST | `/api/core/passkey/verify` | 校验 assertion（rpIdHash/UP/签名/计数器，消费挑战） |
| GET | `/api/core/passkey/list` | 已登记凭据（含 attestation 元信息） |
| GET | `/api/core/hardware/status` | TPM 2.0 可用性/后端/算法/派生公钥 |
| POST | `/api/core/hardware/sign` | 用 TPM 根密钥签 `message` |
| POST | `/api/core/hardware/selftest` | 硬件签名自测（不可用时如实返回 `available:false`） |

同源入口由 `server.mjs` 的 `/api/core/*` 反代，请求体上限 20MB；侧车自身限制 16MB。

## 存储与协议

- **SQLCipher 全库静态加密**：`PRAGMA key = "x'<64hex>'"`、`PRAGMA cipher_memory_security=ON`，主库/WAL/SHM/索引全密文落盘；密钥 32 字节随机生成，默认存 `<db>.key`（0600）或由 `AGI_CORE_DB_KEY` 外部注入；打开即用 `sqlite_master` 查询验密钥。旧版明文 v5.15 库首次打开时自动 `ATTACH ... KEY ...; sqlcipher_export()` 迁移为密文库并原子换入。新建库/密钥文件权限 0600。
- **SQLite（WAL）**：`memories`（含 `content_hash`/双时态/taint/sensitivity/软删除）、`episodic`、`memories_fts`（FTS5，`unicode61`）、`memories_vec`（`vec0 float[512]`）、`audit_log`、`secrets`、`passkeys`/`passkey_challenges`、`pack_imports`。`meta.embed_model` 记录当前向量模式，模型/维度变化时自动重建 `memories_vec` 与全部记忆向量。
- **中文混合检索**：索引端写入 CJK bigram + 单字 + 英文词；查询端 bigram（单字查询走单字），MATCH 内转义双引号防注入；bm25 排序。向量主路径为**本地神经网络语义向量**（bge-small-zh-v1.5 量化 ONNX，512 维，CLS 池化 + L2 归一化；查询侧加 BGE 中文检索前缀；余弦阈值 0.42）；模型不可用时回退确定词法哈希（同 512 维，阈值 0.18）。再与 FTS 做 RRF（`1/(60+rank_fts) + 0.7/(60+rank_vec)`）并给原文子串轻加权。
- **Memory Pack v2**：`canonical_json` 与前端 `cstr` 逐字节一致（键字典序、无空格、数字规范），叶子 `sha256(canonical(unit))`，Merkle 奇偶补自身；导入前核对清单计数、根、审计段根、逐条 `content_hash`；同 id 已存在（含软删除占位）不覆盖。
- **加密**：`memory-pack/2-enc` 外层仅 `format/v/kdf/alg/iter/salt/iv/data/manifest`；`PBKDF2-SHA256`（210k，和浏览器 `SecureVault` 互通）与 `Argon2id`（m=64MiB,t=3,p=1，端侧/CLI）均支持；口令默认 `AES-256-GCM`（12 字节 IV），可选 `XChaCha20-Poly1305`（24 字节 IV，`--cipher xchacha20-poly1305`），密文均含 16 字节 tag。
- **本地金库**：随机 32 字节主密钥 → Argon2id 派生 KEK 包裹（XChaCha20-Poly1305）→ `vault_wrap`；`secrets` 条目以主密钥 XChaCha20-Poly1305（24 字节 nonce）加密；旧 12 字节 nonce / AES-256-GCM 条目仍可解密，口令不落盘。
- **审计链**：`leaf=sha256(kind|ts|canonical(clean_meta))`、`hash=sha256(prev|leaf)`，`prev` 首条为 `genesis`；`clean_meta` 过滤 `content/text/prompt/message/query/title/url/token/key/pass/email/ip`，数值取整、字符串白名单截 40 字符；检查点对 `agi-audit-checkpoint-v1|seq|head|merkleRoot|ts` 做 Ed25519 签名；若 TPM 可用则追加 ECDSA P-256 硬件签名（`hw_backend/hw_algorithm/hw_pub/hw_signature`），校验要求四字段要么全无要么齐全且验签通过。
- **硬件根信任（Linux TPM 2.0）**：通过 `tss-esapi` 在 `Hierarchy::Owner` 下按固定模板 `create_primary` 派生 P-256 签名主密钥（私钥不出 TPM、跨进程/重启公钥稳定），`sign` 在 TPM 内对 SHA-256 摘要做 ECDSA 并返回 DER 签名；无 TPM 设备或 TCTI 不可达时 health/status 如实返回 `available:false`，不阻塞软件 Ed25519 检查点。
- **Passkey 断言**：仅 ES256（COSE kty=2/alg=-7/crv=1），校 `clientDataJSON.type=webauthn.get`、challenge、origin 属于 rp_id（可配 `AGI_CORE_RP_ORIGIN` 精确匹配）、`rpIdHash`、UP 位、签名计数器不回退，签名数据为 `authData || SHA-256(clientDataJSON)`。
- **Passkey 注册 attestation**：解析 `attestationObject`（CBOR）与 `authData`（rpIdHash/flags UP+UV+AT/signCount/AAGUID/credId/COSE），支持：
  - `none`（attStmt 必须为空）；
  - `packed`（basic x5c 证书链 / self）；
  - `fido-u2f`（`0x00||rpIdHash||clientDataHash||credId||pubkey` 签名）；
  - `tpm`：`ver=2.0`，校 TPM 叶子证书（v3、空 subject、EKU `2.23.133.8.3`、SAN 含 `2.23.133.2.1/2/3`）、`TPM2B_ATTEST`（magic/type/extraData=H(signed)）、`TPM2B_PUBLIC`（ECC P-256 且与凭据公钥一致）与 certified name=nameAlg||H(pubArea)；
  - `android-key`：叶子公钥与凭据公钥一致，解析 KeyDescription 扩展 `1.3.6.1.4.1.11129.2.1.17` 并要求 `attestationChallenge == SHA-256(clientDataJSON)`；
  - `apple`：叶子公钥与凭据公钥一致，校 `1.2.840.113635.100.8.2` 扩展中的 nonce = `SHA-256(authData||clientDataJSON)`；
  - 未知格式明确拒绝（`unsupported-attestation-format`）。`packed/fido-u2f/android-key/tpm/apple` 均校叶子对 `authData||clientDataJSONHash` 的签名（Apple 由 nonce 绑定）、证书链签名与有效期、叶子非 CA，`packed` 另校 FIDO AAGUID 扩展（OID `1.3.6.1.4.1.45724.1.1.4`）。
- **吊销校验（OCSP / CRL）**：从证书 AIA 取 OCSP URL、从 CDP 取 CRL URL；优先 POST OCSP（RFC 6960，校响应签名、响应者证书由签发者签发且含 `id-kp-OCSPSigning` EKU、CertID 的 issuerNameHash/issuerKeyHash/serialNumber 与目标证书一致、thisUpdate/nextUpdate 时效、状态 good/revoked/unknown），失败再回退 CRL（校 issuer、CRL 签名、thisUpdate/nextUpdate、序列号）。任一途径确认 revoked 一律拒绝；`soft`（默认）在无法联网/无分发点时记录 `unchecked/partial`，`strict` 下检查失败即拒绝注册。
- **FIDO MDS 元数据**：配置 `AGI_CORE_MDS_BLOB` 或 `AGI_CORE_MDS_URL` + `AGI_CORE_MDS_ROOT` 后，校验 MDS BLOB 的 JWT 签名（ES256/RS256，`x5c` 链到 MDS 根）、`nextUpdate` 未过期，按 AAGUID（AAGUID 全零时按 `attestationCertificateKeyIdentifiers`）匹配条目，拒绝 `REVOKED`/`ATTESTATION_KEY_COMPROMISE`/`USER_VERIFICATION_BYPASS`/`USER_KEY_*_COMPROMISE` 状态，并提取 `metadataStatement.attestationRootCertificates` 作为该认证器的信任根；命中后即使未配置 `AGI_CORE_WEBAUTHN_ROOTS` 也可 `trusted=true`（`trustedByMds=true`）。
- **信任判定**：`trusted = trustedByRoots || trustedByMds`；未配置信任根且未命中 MDS 元数据根时 `verified=true, trusted=false`，并在 `trustNote` 说明；`AGI_CORE_MDS_*` 一旦配置即要求匹配到有效条目，否则拒绝注册。

## 诚实边界（未做/不冒充）

- **硬件根是 Linux TPM 2.0，不是 Apple Secure Enclave**：本 crate 通过 `tss-esapi` 接入 Linux TPM 2.0（默认探测 `/dev/tpmrm0` → `/dev/tpm0`，可用 `AGI_CORE_TPM_TCTI` 覆盖）；未实现 macOS Secure Enclave / Windows CNG / 移动端 StrongBox。无物理 TPM 的机器（如当前托管沙箱）会如实返回 `available:false`；`hardware selftest` 在软件 TPM 仿真器 swtpm 上验证过完整路径，但这不等于物理芯片。
- **Passkey 验签是软件验证器**：服务端验证浏览器/认证器提交的 assertion 与 attestation，不代表本机内置了指纹/面容等生物识别硬件；`passkey selftest` 用 rcgen 生成的真实 X.509 测试链与本地临时 HTTP 服务覆盖 packed、TPM、android-key、Apple、OCSP/CRL（含 CertID 错配拒绝）和 FIDO MDS（含过期/篡改/已撤销/未匹配拒绝），但证书均为测试生成，不是厂商真实根或硬件认证器。
- **attestation 格式支持的边界**：已支持 `none/packed/fido-u2f/tpm/android-key/apple`，但未支持 `android-safetynet`、`tpm` 的 ECDAA、`apple` 的旧版 nonce 变体之外的其它私有格式；签名算法仅 ES256/RS256（凭据仅 ES256）；不做 X.509 策略约束/名称约束校验，也不检查 attestation 证书的 CT/SCT。
- **吊销校验边界**：OCSP 仅发 SHA-1 CertID 请求，响应用 ES256/RS256 签名；未支持 OCSP nonce 扩展、多证书/委托链深度校验之外的吊销检查；CRL 仅支持完整 CRL，不支持 delta CRL、间接 CRL 或按发行分发点分区的范围匹配；`soft` 模式下无法联网会放行并标 `unchecked`，需要强拒绝请设 `AGI_CORE_REVOCATION=strict`；不校验 MDS 签名证书自身的吊销状态。
- **FIDO MDS 边界**：只校验运维者配置的 BLOB 文件/URL，不内置 FIDO 官方根证书，也不自动刷新本地缓存；仅按 `nextUpdate` 判断过期，不校验 `legalHeader`、AAI 或条目级 `metadataStatement` 的全部字段；未配置 MDS 时跳过并在 `trustNote` 中注明（不会伪装成已做元数据校验）。
- **信任根配置**：`AGI_CORE_WEBAUTHN_ROOTS` 与 `AGI_CORE_MDS_ROOT` 需运营者显式提供 PEM；未配置且未命中 MDS 元数据根时 `trusted=false`。
- **HTTP 抓取安全**：默认拒绝 localhost/私网字面量与解析到私网的域名以降低 SSRF，但不防 DNS rebinding 与恶意证书端点返回超大/慢速响应（已设 2MB 与超时上限）；需要抓取本机/内网测试端点时显式设 `AGI_CORE_HTTP_ALLOW_PRIVATE=1`。
- **语义向量是本地开源模型，不是云端 API**：使用 BAAI/bge-small-zh-v1.5 量化 ONNX 在本机 CPU 推理（512 维）；模型文件缺失或显式禁用时回退词法特征哈希并在 health `embedding.mode` 中标明；不承诺达到大型 embedding 模型的语义理解/跨语言效果。
- **SQLCipher 密钥保护边界**：库密钥默认以 `<db>.key`（0600）存放在同一主机，仅靠文件权限保护，若攻击者同时拿到库文件与密钥文件可解密；生产环境建议用 `AGI_CORE_DB_KEY` 从外部密钥管理注入并保护该环境变量/进程；`PRAGMA cipher_memory_security=ON` 仅降低进程内存残留，不等于防住有内存读取权限的同机攻击者。
- **CRDT 自动合并 / 云控制面九服务 / GPU 池 / Agent 沙箱 / 账本分账**：不在本 crate 范围，未实现。
- **Argon2id/XChaCha20 密文包与浏览器**：浏览器 `SecureVault` 只支持 PBKDF2-SHA256 + AES-256-GCM；Rust 导出 `--kdf argon2id` 或 `--cipher xchacha20-poly1305` 的包需用 Rust 端解密/导入（默认 `--kdf pbkdf2` + AES 才保证浏览器可解）。
- **XChaCha20 自测**：`cargo test` 含 `crypto::tests::xchacha_roundtrip_and_tamper`（错误口令/篡改密文均拒绝）。

# 运维手册（生产级）

适用：单机运行时部署（`MEM/1.0` 参考实现 `v5.23`）。命令在部署目录（`.publish-runtime/`）内执行，下文 `CP` 指控制面数据目录 `.zk-selfhost-data/controlplane`，`VS` 指 `.zk-selfhost-data/vault`。

## 1. 服务清单与端口

| 服务 | 监听 | 数据 |
|------|------|------|
| Node 网关 | `:3000`（公开，由托管网关反代） | `CP/`、`.zk-selfhost-data/sync/`、`media/` |
| agi-core 侧车 | `127.0.0.1:8791`（懒启动） | `CP/core/core.db`（SQLCipher） |
| Vault | `127.0.0.1:8200` | `VS/data`、令牌 `VS/token`（0600） |
| PLM / LLM / bridge / fabric | `127.0.0.1:8716 / 8717 / 8710 / 8718` | 权重在 tmpfs（`/dev/shm/agi-rt-<pid>`） |

对外只有 `:3000`。任何推理端口出现在非回环地址上都是**事故**。

## 2. SLO（建议基线）

| 指标 | 目标 | 测量 |
|------|------|------|
| 入口可用性 | 月度 ≥ 99.9%（不含计划重启） | `GET /api/cp/health` 的 `ok` 与外部探测 |
| 控制面就绪 | 启动后 ≤ 90s（含 tmpfs 解包） | `up == serviceCount` 且 `/api/brain/route` 返回 `ok:true` |
| 管理面可用性 | 依赖 KMS；Vault 未就绪时 fail-closed | `adminTokenSource` 非空且 `kms.available=true` |
| 错误预算 | 5xx 比例 < 0.5%/小时 | `/metrics`（需管理认证） |
| 恢复点 | 数据目录日备份（加密） | 备份校验记录 |
| 恢复时间 | ≤ 30 分钟（同机恢复）/ ≤ 2 小时（异机重建） | 演练记录 |

## 3. 启动与就绪判定

启动顺序由 `start.sh` 编排：
1. `ulimit -c 0`、`PYTHONDONTWRITEBYTECODE=1`；swap 检测（`AGI_REQUIRE_NO_SWAP=1` 时拒绝）。
2. tmpfs 容量检查（需 ≥ 1,600,000 KB，不足尝试 remount 3G 或挂载独立 tmpfs，仍不足则 fail-closed）。
3. 后台解包 `runtime-assets.pack` → `AGI_RUNTIME_DIR`（0700）→ 写 `.ready`。
4. 后台启动 Vault + `vault-bootstrap.mjs`（幂等：init → unseal → transit → key → policy → token）。
5. `.ready` 后启动推理服务（tmpfs 内）；fabric 并行启动。
6. 前台 `node server.mjs`。

**就绪核验**（发布后必做）：

```bash
curl -s http://127.0.0.1:3000/api/cp/health | python3 -c "import json,sys;d=json.load(sys.stdin);print(d['ok'],d['up'],'/',d['serviceCount'],d.get('adminTokenSource'),d.get('kms',{}).get('provider'))"
curl -s -X POST http://127.0.0.1:3000/api/brain/route -H 'content-type: application/json' -d '{"text":"拟合线性模型并预测"}' | grep -q '"ok": true' && echo brain-ok
node conformance/runner.mjs --base http://127.0.0.1:3000 --level L2
```

## 4. 密钥与凭据轮换（Runbook）

### 4.1 管理令牌轮换（Vault/云 KMS 封装）

1. 认证后调用 `POST /api/cp/admin/rotate`（或 `platform/admin-key.mjs call`），响应中只取一次新令牌，写入调用方的安全存储；
2. 旧令牌与全部内存会话立即失效（`sessions.clear()`）；
3. 验证：旧令牌访问 `/api/cp/assets` → 401；新令牌 → 200；
4. 记录审计事件 `token_rotate`。

### 4.2 本地 KEK 轮换（`local-kek`）

```bash
# 触发（认证后）
POST /api/cp/admin/rekey
# 响应成功 → 新 KEK 生效，旧 KEK 保留为 kms-master.key.prev 以便回退
# 重启后确认无异常，再擦除回退文件：
shred -u $CP/kms-master.key.prev   # 或覆盖随机字节后 unlink
```

远程 provider（`vault-transit` / `aws-kms` / `aliyun-kms`）返回 `409 rekey_provider_unsupported`：轮换在 KMS 侧完成，不在本机改动密文。

### 4.3 切换 KMS provider（如迁移到云 KMS）

1. 注入目标 provider 配置（见 `spec/MEM-3-trust-and-erasure.md` §3.2）；
2. 验收：`node platform/kms-cloud-acceptance.mjs --json`，必须 `"ok": true`，否则**停止**；
3. 迁移（保留线上密文拷贝前先备份）：`node platform/admin-token.mjs reseal --data-dir $CP --from vault-transit --to aws-kms`；
4. 重启并验证 `adminTokenSource=kms:aws-kms`、`GET /api/cp/assets` 200；
5. 擦除旧 provider 密文与临时拷贝；回滚 = `reseal --from aws-kms --to vault-transit` 后重启。

### 4.4 Ed25519 管理公钥

- 注册：`POST /api/cp/admin/keys/register`（须先用现有凭据认证；最多 32 把）；
- 吊销：`POST /api/cp/admin/keys/revoke`（立即失效）；人员离职/疑似泄漏**必须**吊销；
- 私钥只存在于调用方（运维工作站/密钥库），不进入仓库、镜像、CI。

### 4.5 `assets-master.key`

当前**无在线轮换命令**。轮换流程（维护窗口）：
1. 生成新密钥文件（0600）；
2. 用新密钥重新 `seal` 私有归档与 `runtime-assets.mjs pack` 重建运行时包；
3. 替换密钥文件 → 重启 → 用 `private-assets.mjs verify` 与 `runtime-assets.mjs verify` 校验；
4. 覆盖擦除旧密钥。
（这是已知运维缺口，路线图项：在线 re-key 归档与运行时包。）

## 5. 备份与恢复

**必须备份**（加密后离开主机）：
- `$CP/`（令牌封印、`assets-master.key`、`admin-keys.json`、审计日志、`core/core.db` 及其 0600 密钥）；
- `.zk-selfhost-data/sync/`（密文块，可重建但重建成本高）；
- `$VS/`（Vault 存储与令牌/初始化 JSON）——或采用 KMS 外部托管方案替代；
- `runtime-assets.pack`（重建成本高）。

**不得备份到公开面**：明文 `.env`、`kms-master.key`、`vault-init.json` 的未加密副本。

**恢复演练**：
1. 停服 → 还原数据目录（保持 0700/0600）→ 启动；
2. `GET /api/cp/health` `ok:true`、`adminTokenSource` 正确；
3. `node conformance/runner.mjs --base http://127.0.0.1:3000 --level L2` 全过；
4. `private-assets.mjs verify` 与 `runtime-assets.mjs verify` 通过；
5. 用备份前签发的 Ed25519 公钥做一次签名调用（公钥在 `admin-keys.json` 中随备份恢复）。

## 6. 事故响应

| 症状 | 立即动作 | 根因排查 |
|------|----------|----------|
| 管理令牌疑似泄漏 | `rotate` → 吊销可疑公钥 → 清点审计日志（`admin-audit.jsonl`）→ 复核 `/api/cp/admin/keys` | 审计 `auth_fail`/`session_issue` 来源 IP 与频次 |
| `adminTokenSource` 为空 / `adminInitError` 非空 | 检查 Vault 是否 sealed、`VS/token` 是否 0600 可读、KMS 网络；**不要**临时改回 `env` provider | `kms.available`、`kms.error` |
| 推理端口被非回环访问 | 立即确认 `ss -ltnp` 绑定为 `127.0.0.1`；若非回环，停服并按 §3 重启 | 启动脚本/部署配置是否被改动 |
| 磁盘出现 `*.gguf`/`*.safetensors` 明文 | 立即覆盖擦除（随机写 + fsync + unlink），检查 core dump 与缓存路径 | `ulimit -c`、临时缓存、构建流程 |
| 中继出现明文/未知字段 | 校验失败应已拒绝；若落盘则隔离该命名空间并清理 | 信封校验代码是否被绕过 |
| 公开面暴露绝对路径/密钥片段 | 热修响应脱敏 → 重新发布 → 跑一致性套件 ON.3/ON.12 | 新接口是否绕过了脱敏 |
| 资产归档无法解密（如误用 KEK） | 用 `.prev` 密钥恢复并重新 seal；核对 `assets-master.key` 是否独立于管理 KEK | 变更是否复用了管理密钥 |

## 7. 变更与发布检查单

1. 修改代码/文档 → 本地测试（自测 + `conformance/runner.mjs --self-test` + 相关 e2e）；
2. 发布门禁：白名单登记新公开文件（默认拒绝），凭据扫描无命中；
3. 重新发布（重启会重新解包 tmpfs、重建构建清单）；
4. 线上核验：`/api/cp/health`、`/build-attestation.json` 版本、`conformance --base <线上> --level L2`、关键 e2e；
5. 提交并推送；核对 Pages 版本标记一致；
6. 回滚：保留上一版本发布目录或重新发布上一提交；密钥类变更按 §4 的反向流程回退。

## 8. 已知缺口（诚实列出）

- 单机单副本：无自动故障转移；中继与控制面无跨节点复制。
- `assets-master.key` 无在线轮换（§4.5）。
- Vault unseal key 在本机 0600 文件，未接云 HSM Auto-unseal。
- 备份加密与异地存放依赖外部流程，仓库未内置。
- 云 KMS 仅 mock 验收，真实账号切换需按 §4.3 执行。

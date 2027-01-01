# 一致性套件（Conformance）

零第三方依赖，用于判定实现是否满足 `MEM/1.0` 的 L0–L2。

## 用法

```bash
# 离线 L0：schema / 样例 / 规范化 JSON / Merkle 根 / 错误码登记
node conformance/runner.mjs --self-test

# 在线（只读为主），默认 L2
node conformance/runner.mjs --base http://127.0.0.1:3000
node conformance/runner.mjs --base "https://<host>/?sharecode=<code>" --level L1

# 机器可读
node conformance/runner.mjs --base <url> --json
```

## 检查项

**L0（离线，14 项）**：schema 可解析且为 2020-12；错误码无重复且字段完整；pack/密文包/同步信封/记忆记录/健康响应样例通过 schema；清单计数一致；`content_hash` 可重算；Merkle 根可重算且与清单/审计段一致；`policyHash` 可重算；篡改正文后根改变；`grants` 为空；规范文档齐全并声明 `MEM/1.0`。

**在线（只读）**：`/api/cp/health` 200 且符合 schema、服务全部在线、响应不含部署路径；`/sbom.json` 为 CycloneDX 1.5；`/build-attestation.json` 含根哈希与相对路径清单；未鉴权访问 `/api/cp/assets`、`/metrics`、`/api/mcp` 为 401/403；`?admin_token=` 被 400 拒绝；公开响应错误码均在登记表；端侧核心声明 `memoryPack=memory-pack/2` 且健康响应不含绝对路径；中继拒收明文/未知字段、非法 ns/key；空命名空间状态查询。

**L2 追加（写入）**：在 `conf-<随机>` 命名空间推入合规密文信封并回读逐字节比对、计数递增、夹带未知字段仍被拒、响应不回显载荷。写入仅发生在 conformance 命名空间，不触碰用户数据。

## 退出码

`0` 全部通过；`1` 有失败（`--json` 时输出 `{level, base, passed, failed, results}`）。

## 局限（诚实边界）

- 自动化覆盖 L0–L2 的**外部可观测**行为；L3 的运维要求（备份恢复、轮换演练、事故响应）需按 `docs/OPERATIONS.md` 人工审计。
- 不测试第三方实现的内部实现细节（如本地库结构）；只测规范定义的交换格式与线路行为。
- L1 的记忆增删查/导入导出目前由参考实现自身的自测与 e2e 覆盖，在线套件只读探针不写入用户数据；第三方实现可用 `sdk/node/agi-memory.mjs` 与自己的隔离实例做 L1 端到端验证。

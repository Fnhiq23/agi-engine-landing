# ADR-0003：运行时资产密文落盘 + tmpfs 明文运行

- 状态：已接受（2027-01）
- 相关：`spec/MEM-3-trust-and-erasure.md` §4.2、`docs/THREAT-MODEL.md` §3.4

## 背景

服务端推理需要权重（LLM gguf、PLM safetensors、bridge 权重、向量模型）在本地可读。此前权重以明文放在部署目录，任何能读文件系统或经过 HTTP 路径穿越的进程都可能拷走；构建缓存与旧 staging 目录还留有 1.5GB 明文副本。

## 决策

1. **磁盘只留密文包**：`runtime-assets.mjs pack` 把运行时资产打成 `runtime-assets.pack`，逐条目 AES-256-GCM、随机 IV、AAD 绑定路径（`agi-runtime-v1:<path>`），密钥由独立 `assets-master.key` 经 HKDF 派生。
2. **启动时解包到 tmpfs**：`start.sh` 检查 `/dev/shm` 容量（≥1.6GB，可 remount 3G 或独立挂载），不足则拒绝启动；解包目录 0700 并在完成后 `chmod -R go-rwx`；写 `.ready` 作为推理服务与核心的启动条件。
3. **推理只在回环**：PLM(8716)/LLM(8717)/bridge(8710)/fabric(8718) 全部绑 `127.0.0.1`，由 Node 网关反代对外。
4. **减少落盘副产物**：`ulimit -c 0` 禁止 core dump；`PYTHONDONTWRITEBYTECODE=1`；swap 检测（默认告警，`AGI_REQUIRE_NO_SWAP=1` 时拒绝）；启动清理旧 tmpfs 目录。
5. **清除历史明文**：构建缓存、旧 staging 目录中的权重副本覆盖随机字节 + fsync + unlink；仓库侧以 `.gitignore` 与白名单门禁阻止回流。

## 后果

- 正面：磁盘静态泄露（备份、快照、误挂载）不再直接得到权重；HTTP 面即使出现读文件漏洞也拿不到明文权重；模型加载延迟换来了可验证的存储边界。
- 负面：启动需要额外 1–2 分钟解包；内存占用增加（tmpfs 约 1.3GB）；容器需要 `shm` 足够或特权 remount。
- 约束：更新权重必须重新 `pack`（`verify` 校验后替换）；`assets-master.key` 丢失将无法解包（需随备份保管）。

## 备选与否决

- **整盘/目录加密（fscrypt/LUKS）**：依赖宿主配置，容器内不可控；否决为主方案，可叠加。
- **运行时按需拉取并只在内存**：网络依赖与冷启动更差，且仍需本地缓存；否决。
- **仅靠文件权限 0600**：同机构建用户/备份进程仍可读；否决。

## 诚实边界

tmpfs 明文对同机 root / 容器逃逸可见（`/dev/shm` 与 `/proc/<pid>/mem`）；若宿主强制 swap，tmpfs 页可能被换出（已加检测与 fail-closed 开关）；推理 API 可按设计被查询，不能阻止黑盒蒸馏。

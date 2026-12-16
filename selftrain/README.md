# 每日自训练续训 runner · 交付文档

> 对象：`app.html` 中的 `SelfTrainingLayer`（`agi-self-training/1`）
> 定位：把一个浏览器本地训练层的"每天自动开启 + checkpoint 跨天累积"封装成幂等闭环
> 依赖：Python 3.11 + Playwright（无其他第三方依赖）

---

## 0. 诚实边界（务必随交付保留，不可删改）

这是浏览器本地的**确定性符号/结构演化功能类比**，**非神经网络训练、非权重更新、非意识、非 AGI**。
"变强"= 结构覆盖与连接数可核验增长，且固定能力探针不退化。

训练有界（`MAX_TRIPLES=400`、`MAX_STEPS=200`）且去重收敛，**不可能也无意义字面挂满 23 小时**——跑到上限后再跑不长新结构。实测约 26 步、31 条边即收敛。本方案真正做到的是：**每天自动开启一次训练会话，后台跑到有界收敛，checkpoint 跨天累积续训**。

语料只取 `app.html` 内置语料场 / 知识向量 / 代码能力账本 / 反喂反馈闭环；没有真实本机数据时不注入、不编造。以 `file://` 加载，零外部网络。

---

## 1. 它做什么（执行流程）

1. 无头 Chromium 以 `file://` 加载 `app.html`（零网络）。
2. 若同目录已有 `checkpoint.json`，在页面建立 `file://` origin 后注入并 reload，让训练层从上次结构续训（跨天累积）。若直接 `add_init_script` 在 opaque origin 阶段写 localStorage 会被丢弃——已改用"建立 origin 后显式注入 + reload"的可靠方式。
3. 调用 `SelfTrainingLayer.trainStep()` 跑到**有界收敛**即停：连续 25 步无新边判定收敛，同时受 200 步 / 15 分钟上限约束。
4. 导出 `localStorage['agi_selftrain_v1']` 到 `checkpoint.json`（权威源），按时间戳备份到 `checkpoint.history/`（保留最近 14 份）。
5. 跑 7 项断言，**全过才写回 checkpoint**；失败如实报错、不写回。

### 7 项断言

| 断言 | 含义 |
|---|---|
| 步骤单调不减 | `after.steps >= before.steps` |
| 边数不退化 | `after.edges >= before.edges` |
| 探针不退化 | `after.probe.rate >= before.probe.rate`（训练不可污染固定探针） |
| checkpoint 存在 | localStorage 有导出内容 |
| checkpoint 无长正文 | 结构快照不含对话原文 |
| 零 pageerror | 页面无未捕获异常 |
| 零外部网络 | 无训练层发起的外网请求（`workbuddy.host` 的平台探测按项目 E2E 惯例排除） |

---

## 2. 交付文件清单

| 文件 | 入库 | 说明 |
|---|---|---|
| `daily-train.py` | 是 | 可移植 runner 本体，自动向上定位 `app.html`（最多 5 级） |
| `README.md` | 是 | 本文档 |
| `.gitignore` | 是 | 排除运行态产物 |
| `checkpoint.json` | 否 | 结构 checkpoint（运行时生成，权威源，无正文） |
| `checkpoint.history/` | 否 | checkpoint 时间戳备份（运行时生成，最近 14 份） |
| `profile/` | 否 | Chromium 持久化 profile（运行时生成，含 localStorage） |
| `daily-train.log` | 否 | 每行一次运行的 JSON 摘要（运行时生成） |

运行态产物随本机训练累积，不作为交付物入库。

---

## 3. 用法

```bash
# 依赖（一次性）
pip install playwright && playwright install chromium

# 默认：自动向上定位 app.html，跑到收敛或 200 步 / 15 分钟
python3 daily-train.py

# 显式指定 app.html（自动定位失败时）
python3 daily-train.py --app /path/to/app.html

# 只体检，不写 checkpoint
python3 daily-train.py --dry-run

# 调参
python3 daily-train.py --max-steps 200 --max-seconds 900 --stagnant-limit 25
```

脚本从自身目录向上逐级找 `app.html`，因此把 `selftrain/` 整个目录放到任意工程根下即可用。运行态产物都产生在脚本所在目录。

日志末行为一行 JSON，字段含：`at / ok / stepsBefore / stepsAfter / stepsDelta / edges / nodes / probeRate / converged / injectedFromDisk / checks / checkpointSha16`。

---

## 4. 定时调度方案（三种，按可靠性排序）

### 方案 A — WorkBuddy 内置定时任务（当前采用，推荐）

项目已配置 automation「每日自训练续训（SelfTrainingLayer）」，ID `18067299`，每天 12:00（`cron 0 0 12 * * *`），ACTIVE。它到点唤醒一个 agent 会话执行：

```bash
cd /workspace/agi-engine-landing/internal/selftrain && \
  python3.11 daily-train.py --max-steps 200 --max-seconds 900
```

然后读 `daily-train.log` 末行汇报。这是**平台级调度，不受沙箱休眠影响**，是当前环境唯一可靠的自动触发方式。

> 状态核实（2026-12-17 02:50）：`nextRunAt = 12:00`，尚未到首次自动运行时间。日志现有 6 条均为凌晨手动验证/复现产生，无 12:00 记录。判据：到中午后看日志末行时间戳是否变为 `T12:xx`，若出现即证明自动调度落地。

### 方案 B — 沙箱内自建 cron / 常驻进程（不可行）

在沙箱内自建调度**不可靠，不采用**，原因经实测：

- 无 `cron` / `crontab` / `anacron` 命令，cron 服务不存在；
- 沙箱不活跃时**自动休眠**，任何常驻 loop 会随之中断；
- 平台禁止 detach 后台进程（`nohup` / `setsid` / `disown` / 尾随 `&`）。

结论：沙箱内没有可靠的独立调度层，只能依赖平台级 automation（方案 A）或外部常驻机（方案 C）。

### 方案 C — 自己的常驻机器 / 服务器（跨环境独立部署）

若要在自己的工作机上脱离本平台独立运行，用系统 cron：

```cron
0 12 * * * cd /path/to/selftrain && python3 daily-train.py >> cron.log 2>&1
```

需要一台不休眠、cron 常驻的机器（如云服务器、NAS、always-on 主机）。把 `selftrain/` 整个目录拷过去即可，脚本会自动定位同工程的 `app.html`。

---

## 5. 验证记录（2026-12-17）

| 项 | 结果 |
|---|---|
| 首次训练（从零） | `steps 0→26`，edges 31，7/7 PASS |
| 磁盘续训 | `steps 26→51`，`injectedFromDisk=true`，证明跨会话累积生效 |
| 交付版 dry-run | 自动定位到 `app.html`，7/7 PASS |
| 复现定时任务原命令 | `steps 51→76`，7/7 PASS，日志 mtime 更新 |
| git 入库范围 | `git add -n` 仅含 `.gitignore` / `README.md` / `daily-train.py` |
| 手动 `run_now` 触发 | 返回 finished 但日志无新增行，**未落地执行**（见下方待观察） |

### 待观察项

- 手动 `run_now`（约 02:38）返回成功，但日志无对应新增行，`resultPaths` 指向的结果文件在沙箱内不可见。判断为该次 agent 会话未实际执行脚本。
- 由于 12:00 尚未到，**首次真实自动运行无法预先验证**。中午后按方案 A 的判据核实；若 12:00 日志仍不动，则平台调度的 shell 执行链路存在问题，需改用方案 C。

---

## 6. 故障排查

| 现象 | 原因 / 处理 |
|---|---|
| `FATAL: 未找到 app.html` | 用 `--app` 显式指定路径 |
| `FATAL: 缺少 playwright` | `pip install playwright && playwright install chromium` |
| `SelfTrainingLayer 未定义` | `app.html` 被裁剪或损坏，检查文件完整性 |
| `RESULT: FAIL` | 看逐项断言与日志 `checks` 字段，定位不退化/网络/正文泄露哪项失败；失败时 checkpoint 不写回，结构不受污染 |
| 12:00 日志无新增 | 平台调度未落地 shell，转方案 C 自建 cron |
| `探针 1/6` | 探针依赖的其他层在该浏览器加载时序下只过 1 项，训练前后一致即满足"不退化"，非训练引入的回归 |

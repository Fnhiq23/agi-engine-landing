# AGI Engine — APP 构建与交付说明

> 版本：1.0.0 · 构建日期：2026-12-13 · 壳层基于 Electron 28.3.3
> 纪律依据：`CONSTITUTION.md` 第一条（算力来源最高机密）、第三条（诚实优先）、第四条（话术边界）、第七条（人授权主体）

## 一、交付了什么

本项目原本就是**本机优先的 PWA**：`app.html` 单文件 SPA + `manifest.webmanifest` + `sw.js` + 图标。本轮在其之上新增**桌面 APP 壳层**，把同一个 `app.html` 包装为可安装的桌面应用，不改动核心引擎、不新增业务端点。

| 形态 | 状态 | 产物位置 | 适用 |
|---|---|---|---|
| 桌面 APP（Linux x64） | ✅ 已构建并验证独立启动 | `app-dist/AGI-Engine-linux-x64.tar.gz` / `.zip` | Linux 桌面，双击即用 |
| PWA（可安装 Web App） | ✅ 基础设施已就绪（manifest + SW v50） | 线上站点，浏览器"安装应用" | 全平台浏览器 |
| Electron 壳源码 | ✅ 已落盘 | `app-electron/main.js`、`package.json` | 复现构建 / 审计 |
| Windows / macOS / Android APK | ⏸ 未构建 | — | 需明确指定平台后再打包 |

## 二、桌面 APP 安装与运行（Linux x64）

### 2.1 安装

```bash
# 方式 A：tar.gz
tar -xzf AGI-Engine-linux-x64.tar.gz
cd AGI-Engine-linux-x64
./AGI-Engine

# 方式 B：zip
unzip AGI-Engine-linux-x64.zip
cd AGI-Engine-linux-x64
./AGI-Engine
```

### 2.2 运行说明

- **普通桌面环境**：直接双击 `AGI-Engine` 或从终端运行即可。
- **root / 容器环境**：Electron 拒绝以 root 运行，需加 `--no-sandbox`：
  ```bash
  ./AGI-Engine --no-sandbox
  ```
- **无显示器 / 服务器环境**：需虚拟显示（`xvfb-run -a ./AGI-Engine --no-sandbox`），仅用于自动化验证，非日常使用方式。

### 2.3 校验和（SHA-256）

| 文件 | SHA-256 |
|---|---|
| `AGI-Engine-linux-x64.tar.gz` | `2b29861dfb37ceff19342904ca78d76df785a2959774a6e77f1a4c35541d67b8` |
| `AGI-Engine-linux-x64.zip` | `8bf41d9e338091ca0abb0157eab6873b83f4a00d0a043fa08a76d4cffb005cb1` |
| 内置 `app.html` | `8c36c025c9821f34e75461fae129078e9ba701eb2c353d3659cb1903a115c23c` |

## 三、壳层安全设计

- `nodeIntegration: false`、`contextIsolation: true`：渲染进程不注入 Node 能力。
- `webSecurity: true`、`allowRunningInsecureContent: false`：不允许混合内容。
- 外部链接经 `setWindowOpenHandler` 交由系统浏览器打开，应用内不导航；精简菜单去掉外链入口。
- 图标路径做多候选探测，兼容开发态与打包态目录结构。
- **壳层不读取、不上传用户数据，不暴露任何算力来源或端点。**

## 四、诚实声明（宪法第三条、第四条）

按宪法纪律，必须明确以下边界，不做夸大表述：

1. **壳层零业务端点、零遥测**：桌面壳本身不内置任何 API 地址、算力端点或上报逻辑；所有联网行为都来自 `app.html` 内部**用户主动触发**的算力节点（BYOK 或免费通道），属于用户授权动作，与壳层无关。
2. **已主动禁用 Chromium 后台网络探测**：在 `main.js` 中通过启动开关关闭了组件更新、后台网络、默认应用、同步、翻译/媒体路由等（`disable-background-networking`、`disable-component-update` 等）。
3. **不能宣称"完全零网络"**：Electron/Chromium 运行时底层仍可能在进程启动瞬间产生极少数组件探测（本次构建环境日志中观察到 `redirector.gvt1.com`，被环境代理拦截而失败）。这是 Chromium 自带行为，不携带任何业务数据或用户信息，但按宪法第四条，**不使用"完全离线/零网络"的不实话术**。
4. **登录授权与判定主体是人**（宪法第七条）：任何对外分享、下载 gated 产物、外部动作仍需通过项目既有的授权闸（`openAuthGate` / `policyEngine`），APP 壳不改变这一纪律。
5. **目标≠现状**（宪法 7.4）：本项目以 AGI 为目标之一，APP 是交付形态之一，不代表已实现 AGI 或自主意识。

## 五、发布状态

- 本轮仅完成**本地构建与打包**，**未发布到任何在线链接**。
- 在线发布/上线需用户在**当轮明确授权**（发布技能授权不跨轮次继承）；"构建 APP" 不等于 "发布 APP"。如需在线分享链接，请明确告知。

## 六、复现构建（开发者）

```bash
cd app-electron          # 壳源码
# 打包依赖：electron@28.3.3 + electron-packager@17.1.2（构建环境已装在 .appbuild）
cd .appbuild
node ./node_modules/electron-packager/bin/electron-packager.js \
  src AGI-Engine --platform=linux --arch=x64 \
  --electron-version=28.3.3 --out=dist --overwrite
# 产物在 dist/AGI-Engine-linux-x64/
```

> 打包源 `.appbuild/src/` 含：`app.html`（与根目录同源）、`assets/`、`main.js`、`package.json`。
> `.appbuild/` 为构建中间件（含 Electron 二进制约 177MB），不作为交付物，不纳入版本库。

## 七、验证记录

- Electron 加载本地 `app.html`：通过（`ELECTRON_LOAD_OK`，`hasGAME=true`、`hasSkill=true`）。
- 打包产物独立启动：通过（xvfb 下持续运行，无加载失败/文件缺失类错误）。
- 内置资源完整性：`resources/app/app.html` 2,067,053 字节，图标与安全配置就位。
- 后台网络最小化开关：已内置于打包产物 `resources/app/main.js`。

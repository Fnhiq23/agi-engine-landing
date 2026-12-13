# 全项目 VI 迁移审计报告（第68轮）

日期：2026-12-14
范围：git 追踪的全部源文件（121 个），排除构建产物（.appbuild/ app-dist/ node_modules/）
依据：第67轮第一性原理 VI 系统（brand/VI-STRATEGY.md + color-tokens.json + 6版 Logo）

## 一、审计发现（迁移前）

### 1. Logo 系统
| 位置 | 迁移前 | 问题 |
|---|---|---|
| `index.html`（首页） | CSS 字符 `◈` 作 logo | 未用 VI 锚点符号 |
| `app.html`（核心应用） | `assets/logo.svg`（旧版，锚点 r=8） | 旧几何，非参数化 |
| `promo.html` | `assets/logo.svg` | 旧几何 |
| `manifest.webmanifest` | `assets/logo.svg` | 旧几何 |
| `sw.js` SHELL | `assets/logo.svg` | 旧几何 |
| `assets/*.png`（图标/启动图/og-image） | 旧 Logo 渲染 | 旧几何 |

旧 Logo 与新 VI 主符号**几何同源**（同为 120° 连线 + 中心锚点 + 封闭外框），差异仅在于锚点半径（8 vs 10）、内核点、边框线宽（3 vs 2.5）与连点位置。因此迁移是**精确升级**，不是推倒重来，符合第67轮"不推倒原 Logo，参数化升华"的裁定。

### 2. 配色系统（4 套并存）
| 分组 | 文件 | 迁移前 | 与 VI 冲突 |
|---|---|---|---|
| A（已合规） | index.html / promo.html | `--bg:#0a0d12 --acc:#00e5a0 --acc2:#38bdf8` | 无，已是 VI 色 |
| B（旧绿） | faq / privacy / terms / refund | `--bg:#0b0f14 --acc:#6ee7b7 --amb:#f5c26b` | 旧绿非 VI mint；旧琥珀非 VI amber |
| C（紫+霓虹） | pricing / verify / transparency / killcriteria | `--pur:#a855f7 --red:#ff5c7a --amb:#ffb800`，且 `.dot{box-shadow:0 0 12px}` | 紫色 VI 不存在；霓虹发光违反 P3"拒绝炫光" |
| D（应用内） | app.html | 语法高亮色 `#58a6ff/#c678dd...` | 属代码编辑器配色，非品牌色，保留 |

### 3. PWA 主题
`manifest.webmanifest` 的 `theme_color/background_color` 为 `#06060c`，VI 规定深色底 `#0a0d12`。

## 二、迁移决策（第一性原理约束）

- **不推倒已上线功能**：60 语言字典（约 1.9MB）、E2E 47 套、诚实边界、宪法红线全部不动。
- **Logo 精确替换**：用新 VI 参数化 SVG 覆盖 `assets/logo.svg` / `logo-horizontal.svg` / `logo-maskable.svg`；首页字符 `◈` 换成 VI 锚点符号（用 SVG data URI 或内联，保持零外部依赖）。
- **配色归一**：B/C 组 CSS 变量映射到 VI token（mint/sky/amber/red + 中性）；C 组紫色→sky 渐变、去掉霓虹发光（遵守 P3）；D 组代码高亮色保留（非品牌语义）。
- **主题色归一**：manifest 改 VI `#0a0d12`。
- **诚实边界**：VI 手册已把"诚实"写入 Brand Core，迁移不得引入任何"已实现 AGI/零网络/代币"等表述。

## 三、迁移后验证项

1. 7 版 SVG 语法 + 视觉一致性（锚点几何精确）。
2. 全部 HTML 无破图、无横向溢出、零 pageerror。
3. 配色：B/C 组已映射到 VI token；C 组零霓虹发光；零 VI 外紫色 `#a855f7`。
4. 全量 E2E 47/47 零回退。
5. 诚实边界/端点保密检查通过。

## 四、诚实说明

- 本次是**视觉一致性迁移**，不改变任何功能、数据、承诺。
- V67 的 VI 手册已是自包含单文件（18 图内联），本次不动它，避免回归。
- 位图（图标/启动图/og-image）用新 VI 几何精确重绘，保持尺寸规格不变。

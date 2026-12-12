# 免费部署：把真实端点藏进服务端（Cloudflare Workers 免费层）

> 目标：浏览器从此只看到你自己的 Worker 地址，看不到任何第三方端点。
> 成本：**0 元**。Workers 免费层 100,000 请求/天、不计出站流量费、支持 SSE 流式。
> 前提：一个 Cloudflare 账号（免费注册）。全程约 5 分钟。

---

## 为什么这样能保密

过去端点写在 `app.html` 里，任何人查看网页源码就能拿到。现在：
- 真实端点存在 Worker 的 **Secret**（`CHANNELS_JSON`）里，服务端持有；
- 浏览器里的 `app.html` 只有代号（如 `ovh` / `kilo`），没有真实 URL；
- Worker 代码本文件也**不含任何真实端点**，公开也无所谓。

**必须诚实的边界**：前端仍需带一个访问令牌才能调你的 Worker，而这个令牌在浏览器里是可被逆向看到的。所以这个方案能藏住"端点来源"（核心资产），但挡不住有人拿你的令牌盗用你的免费额度——故加了 IP 限流 + Origin 白名单。要彻底防盗用需付费方案或用户系统，属于另一层问题。

---

## 步骤

### 1. 安装 wrangler（一次性）

```bash
npm install -g wrangler
wrangler login        # 浏览器授权你的 Cloudflare 账号
```

### 2. 进入目录、生成配置

```bash
cd relay-worker
cp wrangler.toml.example wrangler.toml
```

把 `wrangler.toml` 里 `name = "agi-relay"` 改成你想要的名字（决定最终域名）。

### 3. 写入 Secret（真实端点只在这里出现一次）

`CHANNELS_JSON` 是端点表。格式如下，把你实际使用的通道填进去（不要提交到仓库）：

```bash
wrangler secret put CHANNELS_JSON
# 粘贴下面这段 JSON（按你实际启用的通道填；不需要的删掉）：
```

```json
{
  "ovh":     { "endpoint": "OVH 的 /v1/chat/completions 完整地址", "model": "DeepSeek-V4.1-Flash-1017", "apiKey": "", "stream": false, "max_tokens": 4096 },
  "kilo":    { "endpoint": "Kilo gateway 完整地址", "model": "kilo-auto/free", "apiKey": "public", "stream": false, "max_tokens": 4096 },
  "base":    { "endpoint": "你的 Workers AI 底座完整地址", "model": "模型名", "apiKey": "", "stream": true, "max_tokens": 4096 },
  "pollin":  { "endpoint": "Pollinations 完整地址", "model": "模型名", "apiKey": "", "stream": true, "max_tokens": 4096 },
  "horde":   { "endpoint": "AI Horde 完整地址", "model": "模型名", "apiKey": "0000000000", "stream": false, "max_tokens": 900 }
}
```

> 端点真实值从当前 `app.html` 的 `RELAY_CFG` / `DIRECT_FREE` 中逐一复制。填完后不要在聊天、截图、文档里再出现。

设置其余 Secret：

```bash
wrangler secret put AUTH_TOKEN       # 自定义一个长随机串，例如 openssl rand -hex 24
wrangler secret put ALLOWED_ORIGINS  # https://fnhiq23.github.io,http://localhost:8000
```

### 4. 部署

```bash
wrangler deploy
# 输出类似：https://agi-relay.<你的账号>.workers.dev
```

### 5. 在 App 里启用代理

把上一步的 Worker 地址、以及 `AUTH_TOKEN` 的值，填入 App「设置 → 算力代理」：

- 代理地址：`https://agi-relay.<你的账号>.workers.dev`
- 访问令牌：第 3 步设置的 `AUTH_TOKEN`
- 打开"启用服务端代理"

启用后，前端会把所有免费通道请求发到你的 Worker；浏览器开发者工具里只能看到你自己的域名。

### 6. 验证

在 App 里发一条消息，确认能正常回答；再打开浏览器 Network 面板，确认请求的域名是你的 Worker，而不是任何第三方。

---

## 成本与限制（诚实）

| 项 | 免费层 |
|---|---|
| 请求数 | 100,000 / 天 |
| 出站流量 | 不计费用 |
| CPU | 10ms / 请求（代理主要等 I/O，够用） |
| 流式 SSE | 支持 |
| 超出后 | $0.30 / 百万请求（Pro $5/月，非必需） |

对个人/小产品，免费层基本够。长文（400 段）会消耗较多请求，注意观察用量。

## 回滚

App 侧"启用服务端代理"开关可随时关闭，关闭后立即恢复原来的直连方式，不依赖 Worker 是否在线。

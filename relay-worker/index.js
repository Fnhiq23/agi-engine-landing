/**
 * AGI Engine — 免费算力代理 Worker（Cloudflare Workers · 免费层即可运行）
 *
 * 作用：把真实上游端点藏在服务端。浏览器只知道本 Worker 地址，看不到任何第三方端点。
 * 安全设计：
 *   1. 端点表不写在本文件里，全部来自 Secret CHANNELS_JSON —— 本文件即便公开也不泄露端点。
 *   2. 共享令牌 AUTH_TOKEN：前端请求必须带 Authorization: Bearer <token>，否则 401。
 *      注意：令牌在前端可见，只能防匿名滥用、不能防逆向（这是代理的固有边界）。
 *   3. Origin 白名单 ALLOWED_ORIGINS：只放行你的站点，进一步减少盗用。
 *   4. 每 IP 简单限流（内存计数，Worker 重启即清零；仅作软防护）。
 *   5. 支持普通 JSON 与 SSE 流式透传；只转发白名单字段，不记录内容。
 *
 * 部署：见同目录 DEPLOY.md。免费层 100,000 请求/天、不计 egress、支持 streaming。
 */

const DEFAULT_MODELS = {}; // 模型由 CHANNELS_JSON 指定，此处不放任何默认值

export default {
  async fetch(request, env, ctx) {
    const cors = buildCors(request, env);
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
    if (request.method !== 'POST') return json({ error: 'method not allowed' }, 405, cors);

    // 1) Origin 白名单
    if (!originAllowed(request, env)) return json({ error: 'origin not allowed' }, 403, cors);

    // 2) 共享令牌校验 —— 宪法第八条 fail-closed：未配置 AUTH_TOKEN 视为部署未完成，
    //    直接拒绝，避免 fork/漏配 Secret 时本 Worker 沦为无鉴权的公开免费代理被刷量。
    if (!env.AUTH_TOKEN) return json({ error: 'relay not configured' }, 503, cors);
    {
      const auth = request.headers.get('Authorization') || '';
      if (auth !== 'Bearer ' + env.AUTH_TOKEN) return json({ error: 'unauthorized' }, 401, cors);
    }

    // 3) 通道白名单 —— 前端只传代号，真实端点在服务端查表
    const channelId = (request.headers.get('X-Relay-Channel') || '').trim().slice(0, 40);
    let channels = {};
    try { channels = JSON.parse(env.CHANNELS_JSON || '{}'); } catch (e) {}
    const ch = channels[channelId];
    if (!ch || !/^https:\/\//i.test(ch.endpoint || '')) {
      return json({ error: 'unknown channel' }, 400, cors);
    }

    // 4) 轻量每 IP 限流（软防护）
    if (env.RATE_PER_MIN) {
      const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
      if (!rateOk(ip, Number(env.RATE_PER_MIN))) {
        return json({ error: 'rate limited' }, 429, cors);
      }
    }

    // 5) 构造最小转发体：只透传允许的字段，注入服务端模型
    let incoming = {};
    try { incoming = await request.json(); } catch (e) { return json({ error: 'bad json' }, 400, cors); }
    const messages = sanitizeMessages(incoming.messages);
    if (!messages.length) return json({ error: 'no messages' }, 400, cors);

    const body = {
      model: ch.model || incoming.model,
      messages,
      stream: !!ch.stream,
      max_tokens: clampInt(incoming.max_tokens, 1, Number(ch.max_tokens) || 4096)
    };
    if (ch.noStream) body.stream = false;

    const headers = { 'Content-Type': 'application/json' };
    if (ch.stream || incoming.stream) headers['Accept'] = 'text/event-stream';
    if (ch.apiKey) headers['Authorization'] = 'Bearer ' + ch.apiKey;

    // 6) 转发上游（超时 25s，SSE 直接透传）
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), 25000);
    let upstream;
    try {
      upstream = await fetch(ch.endpoint, {
        method: 'POST', headers, body: JSON.stringify(body), signal: ctl.signal
      });
    } catch (e) {
      clearTimeout(timer);
      return json({ error: 'upstream failed' }, 502, cors);
    }

    const ctype = upstream.headers.get('content-type') || '';
    // 限流/错误：脱敏后回传状态码，不暴露上游细节
    if (!upstream.ok) {
      clearTimeout(timer);
      const code = upstream.status === 429 || upstream.status === 402 ? 429 : 502;
      try { await upstream.body && upstream.body.cancel(); } catch (e) {}
      return json({ error: code === 429 ? 'channel busy' : 'upstream error' }, code, cors);
    }

    clearTimeout(timer);
    // SSE 流式透传：包装成带 CORS 头的新 Response，边到边发
    if (ctype.indexOf('text/event-stream') >= 0 && upstream.body) {
      return new Response(upstream.body, {
        status: 200,
        headers: {
          'Content-Type': 'text/event-stream; charset=utf-8',
          'Cache-Control': 'no-cache, no-transform',
          'X-Accel-Buffering': 'no',
          ...cors
        }
      });
    }

    // 普通 JSON：读取后原样回传（上游已是标准 OpenAI 结构）
    const txt = await upstream.text();
    return new Response(txt, {
      status: 200,
      headers: { 'Content-Type': ctype || 'application/json; charset=utf-8', ...cors }
    });
  }
};

function buildCors(request, env) {
  const origin = request.headers.get('Origin') || '';
  const allowed = (env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).filter(Boolean);
  const allow = allowed.length ? (allowed.indexOf(origin) >= 0 ? origin : allowed[0]) : '*';
  return {
    'Access-Control-Allow-Origin': allow,
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, Authorization, X-Relay-Channel',
    'Access-Control-Max-Age': '86400'
  };
}

function originAllowed(request, env) {
  const allowed = (env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).filter(Boolean);
  // 宪法第八条 fail-closed：未配置白名单不再放行所有来源（防止漏配时成为公开代理）。
  if (!allowed.length) return false;
  const origin = (request.headers.get('Origin') || '').replace(/\/$/, '');
  return allowed.indexOf(origin) >= 0;
}

function json(obj, status, headers) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', ...(headers || {}) }
  });
}

function sanitizeMessages(messages) {
  if (!Array.isArray(messages)) return [];
  const roles = ['system', 'user', 'assistant'];
  return messages.slice(-30).map(m => ({
    role: roles.indexOf(m && m.role) >= 0 ? m.role : 'user',
    content: String((m && m.content) || '').slice(0, 60000)
  }));
}

function clampInt(v, min, max) {
  const n = parseInt(v, 10);
  if (!isFinite(n)) return min;
  return Math.max(min, Math.min(max, n));
}

// 进程内软限流：每 IP 每分钟 N 次。Worker 无状态、实例间不共享，仅作基础防护。
const rateBucket = new Map();
function rateOk(ip, perMin) {
  const now = Date.now();
  const cur = rateBucket.get(ip);
  if (!cur || now - cur.t > 60000) {
    rateBucket.set(ip, { t: now, n: 1 });
    if (rateBucket.size > 5000) rateBucket.clear();
    return true;
  }
  if (cur.n >= perMin) return false;
  cur.n++;
  return true;
}

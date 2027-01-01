// 平台控制面 HTTP 入口：/api/cp/*、/api/mcp、/metrics、/sbom.json、/build-attestation.json。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { ControlPlane, SERVICE_NAMES } from './service-host.mjs';
import { Metrics } from './metrics.mjs';
import { MCP_TOOLS, callMcpTool, jsonRpcOk, jsonRpcErr } from './mcp-tools.mjs';
import { createKms, tokenFingerprint, sealedPath, legacyTokenPath, atomicWriteFile, shredFile } from './lib/kms.mjs';

function jr(obj, status = 200, extraHeaders) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: Object.assign({
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      'x-content-type-options': 'nosniff',
      'referrer-policy': 'no-referrer',
    }, extraHeaders || {}),
  });
}

export function createPlatform({ dataDir, rootDir }) {
  const metrics = new Metrics();
  const cp = new ControlPlane({ dataDir, rootDir });
  let healthCache = { at: 0, data: null };

  // ---- v5.19 管理令牌：控制面写操作 / MCP / metrics 必须持有 admin token ----
  // ---- v5.20 接 KMS：明文不落盘，静态只保存 KMS 封装的密文（admin-token.sealed, 0600）----
  // 来源优先级：AGI_ADMIN_TOKEN（外部 Secret Manager/KMS 注入）> KMS 封装文件（local-kek / vault-transit）。
  // 传递方式仅限请求头（x-agi-admin-token 或 Authorization: Bearer），query 中的令牌一律拒绝，避免落入访问日志。
  // 公开只读仅限 /api/cp/health、/sbom.json、/build-attestation.json。
  let adminToken = null;
  let adminTokenSource = 'none';
  let adminTokenOrigin = 'none';
  let adminTokenRotatedAt = null;
  let adminInitError = null;
  let kms = null;
  let kmsProvider = 'none';
  let kmsKeyId = null;
  let kmsKeySource = null;

  const SEALED_FILE = sealedPath(dataDir);
  const LEGACY_FILE = legacyTokenPath(dataDir);

  function persistSealed(blob) {
    fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 });
    atomicWriteFile(SEALED_FILE, JSON.stringify(blob) + '\n', 0o600);
  }

  const readyPromise = (async () => {
    try {
      kms = createKms({ dataDir, env: process.env });
      kmsProvider = kms.provider;
      kmsKeyId = kms.keyId || null;
      kmsKeySource = kms.keySource || null;
      if (kms.provider === 'env') {
        if (kms.available) {
          adminToken = kms.directToken;
          adminTokenSource = 'env';
          adminTokenOrigin = 'env';
        } else {
          adminInitError = kms.reason || 'env_token_missing';
        }
        return;
      }
      if (!kms.available) {
        adminInitError = kms.reason || 'kms_unavailable';
        return;
      }
      if (fs.existsSync(SEALED_FILE)) {
        const blob = JSON.parse(fs.readFileSync(SEALED_FILE, 'utf8'));
        const pt = await kms.unwrap(blob);
        const t = pt.toString('utf8').trim();
        if (t.length < 16) throw new Error('sealed_token_too_short');
        try { fs.chmodSync(SEALED_FILE, 0o600); } catch (e) {}
        adminToken = t;
        adminTokenSource = 'kms:' + kms.provider;
        adminTokenOrigin = 'sealed';
        adminTokenRotatedAt = blob.rotatedAt || null;
        return;
      }
      // 迁移：旧版明文 admin-token 文件 → KMS 封装 → 覆盖擦除明文
      let t = '';
      let origin = 'generated';
      if (fs.existsSync(LEGACY_FILE)) {
        try {
          const old = fs.readFileSync(LEGACY_FILE, 'utf8').trim();
          if (old.length >= 16) { t = old; origin = 'migrated'; }
        } catch (e) {}
      }
      if (!t) t = crypto.randomBytes(32).toString('hex');
      const blob = await kms.wrap(Buffer.from(t, 'utf8'));
      persistSealed(blob);
      if (fs.existsSync(LEGACY_FILE)) shredFile(LEGACY_FILE);
      adminToken = t;
      adminTokenSource = 'kms:' + kms.provider;
      adminTokenOrigin = origin;
      if (origin === 'generated') {
        console.log('[controlplane] admin token generated and sealed via ' + kms.provider + ' (plaintext never written to disk; retrieve via platform/admin-token.mjs export)');
      } else {
        console.log('[controlplane] legacy plaintext admin token sealed via ' + kms.provider + ' and removed');
      }
    } catch (e) {
      adminToken = null;
      adminTokenSource = 'none';
      adminInitError = String((e && e.message) || e).slice(0, 80);
      console.error('[controlplane] admin token init failed (fail-closed): ' + adminInitError);
    }
  })();

  function hget(h, name) {
    if (!h) return '';
    if (typeof h.get === 'function') return h.get(name) || '';
    const v = h[name] != null ? h[name] : h[name.toLowerCase()];
    return typeof v === 'string' ? v : '';
  }
  function presentedToken(req) {
    const h = req.headers || {};
    let v = String(hget(h, 'x-agi-admin-token') || '').trim();
    if (!v) v = String(hget(h, 'authorization') || '').replace(/^Bearer\s+/i, '').trim();
    return v;
  }
  function adminOk(req) {
    if (!adminToken) return false;
    const v = presentedToken(req);
    if (!v) return false;
    // 先做定长摘要再比较，避免长度侧信道
    const a = crypto.createHash('sha256').update(v).digest();
    const b = crypto.createHash('sha256').update(adminToken).digest();
    try { return crypto.timingSafeEqual(a, b); } catch (e) { return false; }
  }
  const PUBLIC_GET = new Set(['/api/cp/health', '/sbom.json', '/build-attestation.json']);
  function assetsManifest() {
    const dir = process.env.AGI_PRIVATE_ASSETS || path.join(process.cwd(), 'private-assets');
    try { return JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8')); } catch (e) { return null; }
  }

  async function callSvc(service, action, body = {}, query = {}, timeoutMs) {
    const b = Object.assign({}, body || {});
    if (service === 'observability' && action === 'slo') {
      b.samples = metrics.samples;
      b.metricsSummary = metrics.summary();
    }
    if (service === 'observability' && action === 'traces') b.samples = metrics.samples;
    const t = timeoutMs || (action === 'attestation' || action === 'sbom' ? 20000 : 9000);
    const r = await cp.call(service, action, b, query, t);
    metrics.inc('cp_' + service + '_' + action);
    return r;
  }

  function tokenMeta() {
    return {
      adminProtected: !!adminToken,
      adminTokenSource,
      adminTokenOrigin,
      adminTokenFingerprint: adminToken ? tokenFingerprint(adminToken) : null,
      adminTokenRotatedAt,
      kms: {
        provider: kmsProvider,
        keyId: kmsKeyId,
        keySource: kmsKeySource,
        sealedFile: 'admin-token.sealed',
        remote: !!(kms && kms.remote),
        error: adminInitError,
      },
    };
  }

  async function aggregateHealth(force) {
    await readyPromise;
    if (!force && healthCache.data && Date.now() - healthCache.at < 2000) return healthCache.data;
    const services = [];
    for (const n of SERVICE_NAMES) {
      const proc = cp.procs.get(n);
      const h = await cp.call(n, 'health', {}, {}, 4000);
      services.push({ name: n, health: h, worker: proc ? proc.status() : null });
    }
    const up = services.filter((s) => s.health && s.health.ok).length;
    const data = Object.assign({
      ok: up === SERVICE_NAMES.length,
      architecture: 'in-process worker_threads control plane (9 isolated services)',
      serviceCount: SERVICE_NAMES.length,
      up,
      services,
      metrics: metrics.summary(),
      generatedAt: new Date().toISOString(),
    }, tokenMeta());
    healthCache = { at: Date.now(), data };
    return data;
  }

  async function rotateAdminToken() {
    if (!adminToken) return jr({ ok: false, error: 'admin_token_unavailable' }, 503);
    if (kmsProvider === 'env') {
      return jr({ ok: false, error: 'rotation_managed_externally', hint: '令牌由外部密钥管理系统注入，请在 KMS/Secret Manager 侧轮换后重启服务' }, 409);
    }
    if (!kms || !kms.available) return jr({ ok: false, error: 'kms_unavailable' }, 503);
    const t = crypto.randomBytes(32).toString('hex');
    const now = new Date().toISOString();
    const blob = await kms.wrap(Buffer.from(t, 'utf8'));
    blob.rotatedAt = now;
    persistSealed(blob);
    adminToken = t;
    adminTokenSource = 'kms:' + kms.provider;
    adminTokenOrigin = 'rotated';
    adminTokenRotatedAt = now;
    healthCache = { at: 0, data: null };
    // 明文只在本响应返回一次，不缓存、不记录日志
    return jr({
      ok: true, token: t, fingerprint: tokenFingerprint(t), rotatedAt: now,
      note: '新令牌仅在本响应返回一次，请立即更新调用方；旧令牌已失效',
    });
  }

  async function handle(req, url) {
    await readyPromise;
    const p = url.pathname;
    // 拒绝 query 中的管理令牌（会落入访问日志/代理日志/Referer）
    if (url.searchParams.has('admin_token')) {
      return jr({ ok: false, error: 'token_in_query_rejected', hint: '管理令牌只能通过 x-agi-admin-token 或 Authorization: Bearer 请求头传递' }, 400);
    }
    // 统一鉴权闸门：除公开只读三端点外，其余控制面接口一律要求 admin token。
    const isPublic = req.method === 'GET' && PUBLIC_GET.has(p);
    if (!isPublic && !adminOk(req)) {
      return jr({ ok: false, error: 'admin_token_required', hint: 'send x-agi-admin-token header or Authorization: Bearer <token>' }, 401);
    }
    if (p === '/api/cp/health' && req.method === 'GET') {
      return jr(await aggregateHealth(false));
    }
    if (p === '/api/cp/admin/rotate' && req.method === 'POST') {
      return rotateAdminToken();
    }
    if (p === '/api/cp/assets' && req.method === 'GET') {
      const man = assetsManifest();
      return jr({ ok: true, note: '核心资产由服务端私有卷持有，不随公开仓库分发', manifest: man });
    }
    if (p === '/metrics' && req.method === 'GET') {
      return new Response(metrics.prometheus(), { status: 200, headers: {
        'content-type': 'text/plain; version=0.0.4; charset=utf-8', 'cache-control': 'no-store' } });
    }
    if (p === '/sbom.json' && req.method === 'GET') {
      const r = await callSvc('gateway', 'sbom', {});
      return jr(r, r && r.ok ? 200 : 500);
    }
    if (p === '/build-attestation.json' && req.method === 'GET') {
      const r = await callSvc('gateway', 'attestation', {});
      return jr(r, r && r.ok ? 200 : 500);
    }
    if (p === '/api/mcp') {
      if (req.method !== 'POST') return jr({ ok: false, error: 'method_not_allowed' }, 405);
      let msg;
      try { msg = await req.json(); } catch (e) { return jr(jsonRpcErr(null, -32700, 'parse_error')); }
      if (Array.isArray(msg)) {
        const out = [];
        for (const m of msg) { const r = await handleMcp(m); if (r) out.push(r); }
        return jr(out);
      }
      const r = await handleMcp(msg);
      return jr(r || { jsonrpc: '2.0', id: null, result: {} });
    }
    if (p.startsWith('/api/cp/')) {
      const rest = p.slice('/api/cp/'.length).split('/').filter(Boolean);
      const svc = rest[0], action = rest.slice(1).join('/') || (req.method === 'GET' ? 'health' : '');
      if (!svc || !SERVICE_NAMES.includes(svc)) return jr({ ok: false, error: 'unknown_service', service: svc }, 404);
      let body = {};
      if (req.method === 'POST' || req.method === 'PUT') {
        try {
          const t = await req.text();
          if (t && t.length > 4 * 1024 * 1024) return jr({ ok: false, error: 'payload_too_large' }, 413);
          body = t ? JSON.parse(t) : {};
        } catch (e) { return jr({ ok: false, error: 'bad_json' }, 400); }
      }
      const query = {};
      for (const [k, v] of url.searchParams.entries()) query[k] = v;
      const r = await callSvc(svc, action || 'health', body, query);
      const status = r && r.ok === false ? (r.error === 'not_found' ? 404 : (r.error === 'unknown_service' ? 404 : (r.error === 'unknown_action' ? 404 : 400))) : 200;
      return jr(r, status);
    }
    return null;
  }

  async function handleMcp(msg) {
    if (!msg || typeof msg !== 'object') return jsonRpcErr(null, -32600, 'invalid_request');
    const id = msg.id;
    const m = msg.method;
    if (m === 'initialize') return jsonRpcOk(id, { protocolVersion: '2024-11-05',
      capabilities: { tools: { listChanged: false } }, serverInfo: { name: 'agi-engine-platform', version: '1.0.0' } });
    if (m === 'notifications/initialized' || m === 'notifications/cancelled') return null;
    if (m === 'ping') return jsonRpcOk(id, {});
    if (m === 'tools/list') return jsonRpcOk(id, { tools: MCP_TOOLS });
    if (m === 'tools/call') {
      const name = msg.params && msg.params.name;
      const args = (msg.params && msg.params.arguments) || {};
      try {
        const out = await callMcpTool(name, args, (svc, action, body) => callSvc(svc, action, body));
        return jsonRpcOk(id, { content: [{ type: 'text', text: JSON.stringify(out) }], isError: !!(out && out.ok === false) });
      } catch (e) {
        return jsonRpcOk(id, { content: [{ type: 'text', text: JSON.stringify({ ok: false, error: String(e && e.message || e) }) }], isError: true });
      }
    }
    return jsonRpcErr(id, -32601, 'method_not_found');
  }

  return {
    handle, metrics, cp, callSvc, aggregateHealth, ready: readyPromise,
    tokenMeta,
    shutdown() { cp.stop(); },
  };
}

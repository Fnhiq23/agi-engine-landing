// 平台控制面 HTTP 入口：/api/cp/*、/api/mcp、/metrics、/sbom.json、/build-attestation.json。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { ControlPlane, SERVICE_NAMES } from './service-host.mjs';
import { Metrics } from './metrics.mjs';
import { MCP_TOOLS, callMcpTool, jsonRpcOk, jsonRpcErr } from './mcp-tools.mjs';

function jr(obj, status = 200) {
  return new Response(JSON.stringify(obj), { status, headers: { 'content-type': 'application/json; charset=utf-8' } });
}

export function createPlatform({ dataDir, rootDir }) {
  const metrics = new Metrics();
  const cp = new ControlPlane({ dataDir, rootDir });
  let healthCache = { at: 0, data: null };

  // ---- v5.19 管理令牌：控制面写操作 / MCP / metrics 必须持有 admin token ----
  // 来源：AGI_ADMIN_TOKEN 环境变量；缺省时在数据目录生成 admin-token（0600），
  // 只有服务端持有，前端/公仓永不内联。公开只读仅限 /api/cp/health、/sbom.json、/build-attestation.json。
  let adminToken = null, adminTokenSource = 'none';
  (function () {
    const envT = (process.env.AGI_ADMIN_TOKEN || '').trim();
    if (envT.length >= 8) { adminToken = envT; adminTokenSource = 'env'; return; }
    try {
      fs.mkdirSync(dataDir, { recursive: true });
      const f = path.join(dataDir, 'admin-token');
      let t = '';
      try { t = fs.readFileSync(f, 'utf8').trim(); } catch (e) {}
      if (!t || t.length < 16) {
        t = crypto.randomBytes(24).toString('hex');
        fs.writeFileSync(f, t + '\n', { mode: 0o600 });
        try { fs.chmodSync(f, 0o600); } catch (e) {}
      }
      adminToken = t; adminTokenSource = 'file';
    } catch (e) { adminToken = null; adminTokenSource = 'none'; }
  })();
  function presentedToken(req, url) {
    const h = req.headers || {};
    let v = '';
    const x = h['x-agi-admin-token'];
    if (typeof x === 'string') v = x.trim();
    if (!v) { const a = h['authorization']; if (typeof a === 'string') v = a.replace(/^Bearer\s+/i, '').trim(); }
    if (!v) { const q = url.searchParams.get('admin_token'); if (q) v = q.trim(); }
    return v;
  }
  function adminOk(req, url) {
    if (!adminToken) return false;
    const v = presentedToken(req, url);
    if (!v || v.length !== adminToken.length) return false;
    try { return crypto.timingSafeEqual(Buffer.from(v), Buffer.from(adminToken)); } catch (e) { return false; }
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

  async function aggregateHealth(force) {
    if (!force && healthCache.data && Date.now() - healthCache.at < 2000) return healthCache.data;
    const services = [];
    for (const n of SERVICE_NAMES) {
      const proc = cp.procs.get(n);
      const h = await cp.call(n, 'health', {}, {}, 4000);
      services.push({ name: n, health: h, worker: proc ? proc.status() : null });
    }
    const up = services.filter((s) => s.health && s.health.ok).length;
    const data = {
      ok: up === SERVICE_NAMES.length,
      architecture: 'in-process worker_threads control plane (9 isolated services)',
      serviceCount: SERVICE_NAMES.length,
      up,
      services,
      metrics: metrics.summary(),
      adminProtected: !!adminToken,
      adminTokenSource,
      generatedAt: new Date().toISOString(),
    };
    healthCache = { at: Date.now(), data };
    return data;
  }

  async function handle(req, url) {
    const p = url.pathname;
    // v5.19 统一鉴权闸门：除公开只读三端点外，其余控制面接口一律要求 admin token。
    const isPublic = req.method === 'GET' && PUBLIC_GET.has(p);
    if (!isPublic && !adminOk(req, url)) {
      return jr({ ok: false, error: 'admin_token_required', hint: 'send x-agi-admin-token header (or Authorization: Bearer / ?admin_token=)' }, 401);
    }
    if (p === '/api/cp/assets' && req.method === 'GET') {
      const man = assetsManifest();
      return jr({ ok: true, note: '核心资产由服务端私有卷持有，不随公开仓库分发', manifest: man });
    }
    if (p === '/metrics' && req.method === 'GET') {
      return new Response(metrics.prometheus(), { status: 200, headers: {
        'content-type': 'text/plain; version=0.0.4; charset=utf-8', 'cache-control': 'no-store' } });
    }
    if (p === '/api/cp/health' && req.method === 'GET') {
      return jr(await aggregateHealth(false));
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
    handle, metrics, cp, callSvc, aggregateHealth,
    shutdown() { cp.stop(); },
  };
}

#!/usr/bin/env node
// AGI Engine MCP Server（stdio JSON-RPC 2.0，MCP 2024-11-05 兼容）。
// 用法: AGI_PLATFORM_URL=http://127.0.0.1:3000 AGI_ADMIN_TOKEN=<admin-token> node platform/mcp-server.mjs
// v5.19：控制面接口需要 admin token（平台页或服务端 admin-token 文件），缺省时仅 platform_health 可用。
import readline from 'node:readline';
import { MCP_TOOLS, jsonRpcOk, jsonRpcErr } from './mcp-tools.mjs';

const RAW_BASE = process.env.AGI_PLATFORM_URL || 'http://127.0.0.1:3000';
let BASE = RAW_BASE, BASE_QUERY = '';
try { const u = new URL(RAW_BASE); BASE = u.origin; BASE_QUERY = u.search || ''; } catch (e) { BASE = RAW_BASE.replace(/\/$/, ''); }
function withQuery(p) { return BASE_QUERY ? p + (p.includes('?') ? '&' : '?') + BASE_QUERY.slice(1) : p; }

const ADMIN_TOKEN = (process.env.AGI_ADMIN_TOKEN || '').trim();
function adminHeaders(extra) {
  const h = Object.assign({}, extra || {});
  if (ADMIN_TOKEN) h['x-agi-admin-token'] = ADMIN_TOKEN;
  return h;
}
async function post(path, body) {
  const r = await fetch(BASE + withQuery(path), { method: 'POST', headers: adminHeaders({ 'content-type': 'application/json' }), body: JSON.stringify(body || {}) });
  return r.json();
}
async function get(path) {
  const r = await fetch(BASE + withQuery(path), { headers: adminHeaders({}) });
  return r.json();
}

async function callTool(name, args) {
  const a = args || {};
  if (name === 'platform_health') return get('/api/cp/health');
  if (name === 'services_list') return post('/api/cp/gateway/services', {});
  if (name === 'content_analyze') return post('/api/cp/content/analyze', { text: a.text, targetPerson: a.targetPerson, media: a.media });
  if (name === 'crdt_merge') return post('/api/cp/sync/crdt-merge', { docs: a.docs });
  if (name === 'slo_status') return get('/api/cp/observability/slo');
  if (name === 'build_attestation') return post('/api/cp/gateway/attestation', {});
  throw new Error('unknown_tool:' + name);
}

async function handle(msg) {
  const id = msg.id;
  const method = msg.method;
  if (method === 'initialize') {
    return jsonRpcOk(id, { protocolVersion: '2024-11-05',
      capabilities: { tools: { listChanged: false } },
      serverInfo: { name: 'agi-engine-platform', version: '1.0.0' } });
  }
  if (method === 'notifications/initialized' || method === 'notifications/cancelled') return null;
  if (method === 'ping') return jsonRpcOk(id, {});
  if (method === 'tools/list') return jsonRpcOk(id, { tools: MCP_TOOLS });
  if (method === 'tools/call') {
    const name = msg.params && msg.params.name;
    const args = (msg.params && msg.params.arguments) || {};
    try {
      const out = await callTool(name, args);
      return jsonRpcOk(id, { content: [{ type: 'text', text: JSON.stringify(out) }], isError: false });
    } catch (e) {
      return jsonRpcOk(id, { content: [{ type: 'text', text: JSON.stringify({ ok: false, error: String(e && e.message || e) }) }], isError: true });
    }
  }
  return jsonRpcErr(id, -32601, 'method_not_found');
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on('line', async (line) => {
  const t = line.trim();
  if (!t) return;
  let msg;
  try { msg = JSON.parse(t); } catch (e) { process.stdout.write(JSON.stringify(jsonRpcErr(null, -32700, 'parse_error')) + '\n'); return; }
  const batch = Array.isArray(msg) ? msg : [msg];
  const out = [];
  for (const m of batch) {
    const r = await handle(m);
    if (r) out.push(r);
  }
  if (out.length) process.stdout.write((Array.isArray(msg) ? JSON.stringify(out) : JSON.stringify(out[0])) + '\n');
});

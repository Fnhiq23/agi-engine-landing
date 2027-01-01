#!/usr/bin/env node
// MEM/1.0 一致性套件（零第三方依赖）
// 用法：
//   node conformance/runner.mjs --self-test                 # L0：离线校验 schema / 样例 / 规范化 JSON / Merkle
//   node conformance/runner.mjs --base <url>                # L0 + 在线只读探针（L1/L2 的只读部分）
//   node conformance/runner.mjs --base <url> --level L1     # 要求端侧核心可用
//   node conformance/runner.mjs --base <url> --level L2     # 追加密文中继写入-回读（仅写 conformance 命名空间）
// 选项：--json 输出机器可读结果；--timeout <ms> 单请求超时（默认 8000）。
// 约定：只读优先；任何写操作仅发生在 `conf-<随机>` 命名空间，不回显令牌，不打印明文记忆。

import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SPEC = path.join(ROOT, 'spec');

const argv = process.argv.slice(2);
const opt = (name, def = null) => {
  const i = argv.indexOf(name);
  return i >= 0 ? (argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : true) : def;
};
const BASE = opt('--base', null);
const LEVEL = String(opt('--level', BASE ? 'L2' : 'L0')).toUpperCase();
const JSON_OUT = argv.includes('--json');
const TIMEOUT = Number(opt('--timeout', 8000));

const results = [];
function chk(name, cond, detail = '') {
  results.push({ name, pass: !!cond, detail: typeof detail === 'string' ? detail : JSON.stringify(detail).slice(0, 240) });
}

// ---------- 规范化 JSON / 哈希（独立实现，用于证明规范可被第三方复现） ----------
const sha256hex = (s) => crypto.createHash('sha256').update(s, 'utf8').digest('hex');
function cmpCodePoint(a, b) {
  let i = 0, j = 0;
  while (i < a.length && j < b.length) {
    const ca = a.codePointAt(i), cb = b.codePointAt(j);
    if (ca !== cb) return ca - cb;
    i += ca > 0xffff ? 2 : 1;
    j += cb > 0xffff ? 2 : 1;
  }
  return a.length - b.length;
}
function canonicalJson(v) {
  if (v === null || v === undefined) return 'null';
  const t = typeof v;
  if (t === 'number') return Number.isFinite(v) ? JSON.stringify(v) : 'null';
  if (t === 'string' || t === 'boolean') return JSON.stringify(v);
  if (t !== 'object') return 'null';
  if (Array.isArray(v)) return '[' + v.map((x) => canonicalJson(x === undefined ? null : x)).join(',') + ']';
  const keys = Object.keys(v).filter((k) => {
    const x = v[k];
    return x !== undefined && typeof x !== 'function' && typeof x !== 'symbol';
  }).sort(cmpCodePoint);
  return '{' + keys.map((k) => JSON.stringify(k) + ':' + canonicalJson(v[k])).join(',') + '}';
}
function merkleRoot(leaves) {
  if (!leaves.length) return sha256hex('');
  let level = leaves.slice();
  while (level.length > 1) {
    const next = [];
    for (let i = 0; i < level.length; i += 2) {
      const a = level[i], b = i + 1 < level.length ? level[i + 1] : level[i];
      next.push(sha256hex(a + '|' + b));
    }
    level = next;
  }
  return level[0];
}

// ---------- 最小 JSON Schema 校验器（支持本规范用到的子集） ----------
function typeOf(v) {
  if (v === null) return 'null';
  if (Array.isArray(v)) return 'array';
  if (Number.isInteger(v)) return 'integer';
  return typeof v;
}
function validateSchema(schema, data, at = '$', errs = []) {
  if (schema.const !== undefined && JSON.stringify(data) !== JSON.stringify(schema.const)) {
    errs.push(`${at}: const 不符`);
    return errs;
  }
  if (schema.enum && !schema.enum.some((e) => JSON.stringify(e) === JSON.stringify(data))) {
    errs.push(`${at}: 不在 enum 内`);
    return errs;
  }
  if (schema.type) {
    const want = Array.isArray(schema.type) ? schema.type : [schema.type];
    const got = typeOf(data);
    const ok = want.some((t) => t === got || (t === 'number' && got === 'integer'));
    if (!ok) { errs.push(`${at}: 类型应为 ${want.join('|')}，实际 ${got}`); return errs; }
  }
  if (typeof data === 'string') {
    if (schema.minLength !== undefined && data.length < schema.minLength) errs.push(`${at}: 长度 < ${schema.minLength}`);
    if (schema.maxLength !== undefined && data.length > schema.maxLength) errs.push(`${at}: 长度 > ${schema.maxLength}`);
    if (schema.pattern && !new RegExp(schema.pattern).test(data)) errs.push(`${at}: 不匹配 ${schema.pattern}`);
  }
  if (typeof data === 'number') {
    if (schema.minimum !== undefined && data < schema.minimum) errs.push(`${at}: < ${schema.minimum}`);
    if (schema.maximum !== undefined && data > schema.maximum) errs.push(`${at}: > ${schema.maximum}`);
  }
  if (Array.isArray(data)) {
    if (schema.minItems !== undefined && data.length < schema.minItems) errs.push(`${at}: 元素数 < ${schema.minItems}`);
    if (schema.maxItems !== undefined && data.length > schema.maxItems) errs.push(`${at}: 元素数 > ${schema.maxItems}`);
    if (schema.items) data.forEach((x, i) => validateSchema(schema.items, x, `${at}[${i}]`, errs));
  }
  if (data && typeof data === 'object' && !Array.isArray(data)) {
    for (const req of schema.required || []) {
      if (!(req in data)) errs.push(`${at}: 缺少必需字段 ${req}`);
    }
    const props = schema.properties || {};
    for (const [k, v] of Object.entries(data)) {
      if (props[k]) validateSchema(props[k], v, `${at}.${k}`, errs);
      else if (schema.additionalProperties === false) errs.push(`${at}: 不允许的字段 ${k}`);
    }
  }
  return errs;
}

const readJson = (rel) => JSON.parse(fs.readFileSync(path.join(ROOT, rel), 'utf8'));
const schema = (name) => readJson(`spec/schemas/${name}.schema.json`);

// ---------- L0：离线自检 ----------
function selfTest() {
  const schemaFiles = fs.readdirSync(path.join(SPEC, 'schemas')).filter((f) => f.endsWith('.json'));
  chk('L0.1 规范 schema 可解析且声明 2020-12', schemaFiles.length >= 5 && schemaFiles.every((f) => {
    const s = readJson(`spec/schemas/${f}`);
    return s.$schema && s.$schema.includes('2020-12') && s.$id;
  }), schemaFiles.join(','));

  const errs = readJson('spec/errors.json');
  const codes = (errs.errors || []).map((e) => e.code);
  chk('L0.2 错误码登记表：无重复、字段完整', codes.length >= 20 && new Set(codes).size === codes.length
    && errs.errors.every((e) => e.code && Number.isInteger(e.http) && e.layer && e.summary), `${codes.length} codes`);
  globalThis.__ERR_CODES = new Set(codes);

  const pack = readJson('spec/examples/pack-v2.example.json');
  const pErr = validateSchema(schema('memory-pack'), pack);
  chk('L0.3 样例 pack-v2 通过 memory-pack schema', pErr.length === 0, pErr.join('; '));

  const ep = readJson('spec/examples/encrypted-pack.example.json');
  const eErr = validateSchema(schema('encrypted-pack'), ep);
  chk('L0.4 样例密文包通过 encrypted-pack schema', eErr.length === 0, eErr.join('; '));

  const se = readJson('spec/examples/sync-envelope.example.json');
  const sErr = validateSchema(schema('sync-envelope'), se.env || {});
  chk('L0.5 样例同步信封通过 sync-envelope schema（且拒绝未知字段）',
    sErr.length === 0 && validateSchema(schema('sync-envelope'), { ...(se.env || {}), text: 'x' }).length > 0, sErr.join('; '));

  const record = {
    id: 'mem_fixture_001', content: '示例记录', content_hash: sha256hex('示例记录'), tags: ['示例'],
    category: 'note', kind: 'text', source: 'manual', created_at: '2027-01-01T00:00:00.000Z',
    occurred_at: '2027-01-01T00:00:00.000Z', confidence: 0.8, taint_level: 0, sensitivity: 'private',
    version: 1, updated_at_ms: 1798770000000,
  };
  const rErr = validateSchema(schema('memory-record'), record);
  chk('L0.6 样例记忆记录通过 memory-record schema', rErr.length === 0, rErr.join('; '));

  const healthFixture = {
    ok: true, serviceCount: 1, up: 1,
    services: [{ name: 'sync', health: { ok: true }, worker: { up: true, restarts: 0, calls: 1, errors: 0, lastLatencyMs: 1 } }],
    adminTokenSource: 'kms:vault-transit', kms: { provider: 'vault-transit', available: true, keyId: 'transit/agi-admin-token' }, adminInitError: null,
  };
  chk('L0.7 健康响应样例通过 control-plane-health schema', validateSchema(schema('control-plane-health'), healthFixture).length === 0);

  const sem = pack.semantic.items, epi = pack.episodic.items, pro = pack.procedural.items;
  chk('L0.8 清单计数与条目数一致', pack.manifest.counts.semantic === sem.length && pack.manifest.counts.episodic === epi.length
    && pack.manifest.counts.procedural === pro.length && pack.manifest.counts.leaves === sem.length + epi.length + pro.length);

  chk('L0.9 语义条目 content_hash = SHA-256(content)', sem.every((u) => sha256hex(u.content) === u.content_hash));

  const units = [...sem, ...epi, ...pro];
  const leaves = units.map((u) => sha256hex(canonicalJson(u)));
  const root = merkleRoot(leaves);
  chk('L0.10 重算 Merkle 根与样例一致', root === pack.manifest.merkleRoot && root === pack.audit.root
    && JSON.stringify(pack.audit.leaves) === JSON.stringify(leaves), root.slice(0, 16));

  const policy = { algorithm: 'sha256-merkle', exportScope: 'live-only', grantsExcluded: true, taintIsolation: true };
  chk('L0.11 policyHash 可重算', pack.manifest.policyHash === sha256hex(canonicalJson(policy)));

  const tampered = JSON.parse(JSON.stringify(pack));
  tampered.semantic.items[0].content += '（被篡改）';
  const tLeaves = [...tampered.semantic.items, ...tampered.episodic.items, ...tampered.procedural.items]
    .map((u) => sha256hex(canonicalJson(u)));
  chk('L0.12 篡改正文后重算根与样例根不同（检测有效）', merkleRoot(tLeaves) !== root);

  chk('L0.13 授权策略不外带（grants.items 为空）', Array.isArray(pack.grants.items) && pack.grants.items.length === 0
    && pack.manifest.privacy.grantsExcluded === true);

  const docs = ['MEM-1-memory-model.md', 'MEM-2-wire-protocol.md', 'MEM-3-trust-and-erasure.md', 'README.md'];
  const docOk = docs.every((f) => fs.existsSync(path.join(SPEC, f)) && fs.readFileSync(path.join(SPEC, f), 'utf8').includes('MEM/1.0'));
  chk('L0.14 规范文档齐全且声明 MEM/1.0', docOk);

  // v5.26：规范化 JSON 边缘语义（与 JSON.stringify 一致）与码点序
  const cjEdge = canonicalJson({ b: 1, a: undefined, c: NaN, d: [undefined, Infinity, 'x'] });
  const cjOrder = canonicalJson({ '😀': 1, '\uE000': 2, 'a': 3 });
  chk('L0.15 规范化 JSON 边缘语义与键码点序正确',
    cjEdge === '{"b":1,"c":null,"d":[null,null,"x"]}' && cjOrder === '{"a":3,"\uE000":2,"😀":1}', cjEdge + ' | ' + cjOrder);

  chk('L0.16 错误码登记表 http 状态码合法且 layer 非空', (errs.errors || []).every((e) => Number.isInteger(e.http) && e.http >= 100 && e.http <= 599 && typeof e.layer === 'string' && e.layer.length > 0), '');
}

// ---------- 在线探针 ----------
function joinUrl(base, p) {
  const u = new URL(base);
  const [pPath, pQuery] = p.split('?');
  let qs = [u.search ? u.search.slice(1) : '', pQuery || ''].filter(Boolean).join('&');
  return `${u.protocol}//${u.host}${pPath}${qs ? '?' + qs : ''}`;
}
async function req(method, p, body) {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), TIMEOUT);
  try {
    const r = await fetch(joinUrl(BASE, p), {
      method,
      headers: body !== undefined ? { 'content-type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: ctl.signal,
    });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch {}
    return { status: r.status, json, text };
  } finally { clearTimeout(t); }
}
const NO_LEAK = [/\/workspace\//, /\/root\//, /\/dev\/shm\//, /\.publish-runtime\//, /AGI_RUNTIME_DIR/, /runtime-assets\.pack/];
const knownError = (j) => j && typeof j.error === 'string' && globalThis.__ERR_CODES && globalThis.__ERR_CODES.has(j.error);

async function online() {
  const levelN = { L0: 0, L1: 1, L2: 2 }[LEVEL] ?? 2;

  // 1. 控制面健康
  const h = await req('GET', '/api/cp/health');
  const hErr = h.json ? validateSchema(schema('control-plane-health'), h.json) : ['no json'];
  chk('ON.1 /api/cp/health 200 且符合 schema', h.status === 200 && hErr.length === 0, hErr.join('; ') || h.status);
  chk('ON.2 控制面服务全部在线', h.json && h.json.up === h.json.serviceCount && h.json.serviceCount >= 9,
    h.json ? `${h.json.up}/${h.json.serviceCount}` : '');
  chk('ON.3 公开健康响应不含部署路径/密钥', !NO_LEAK.some((re) => re.test(h.text)) && !/token\"\s*:\s*\"/.test(h.text));

  // 2. 供应链
  const sb = await req('GET', '/sbom.json');
  chk('ON.4 /sbom.json 为 CycloneDX 1.5', sb.status === 200 && sb.json && sb.json.ok === true
    && sb.json.sbom && sb.json.sbom.bomFormat === 'CycloneDX' && sb.json.sbom.specVersion === '1.5', sb.status);
  const at = await req('GET', '/build-attestation.json');
  const man = at.json && at.json.manifest;
  chk('ON.5 /build-attestation.json 含构建清单与根哈希', at.status === 200 && man && /^[0-9a-f]{64}$/.test(man.rootHash || '')
    && man.artifactCount > 0 && Array.isArray(man.artifacts) && man.artifacts.every((a) => a && typeof a.path === 'string' && !a.path.startsWith('/')),
    man ? man.version : at.status);

  // 3. 管理面默认拒绝
  for (const [name, p, method, body] of [
    ['ON.6 未鉴权 /api/cp/assets → 401', '/api/cp/assets', 'GET', undefined],
    ['ON.7 未鉴权 /metrics → 401/403', '/metrics', 'GET', undefined],
    ['ON.8 未鉴权 /api/mcp → 401/403', '/api/mcp', 'POST', { jsonrpc: '2.0', id: 1, method: 'tools/list' }],
  ]) {
    const r = await req(method, p, body);
    chk(name, [401, 403].includes(r.status), `${r.status} ${r.json && r.json.error || ''}`);
  }
  const q = await req('GET', '/api/cp/assets?admin_token=probe');
  chk('ON.9 ?admin_token= 查询参数被拒（400 token_in_query_rejected）', q.status === 400 && q.json && q.json.error === 'token_in_query_rejected', q.status);

  // 4. 错误码登记
  const observed = [h, sb, at, q].map((r) => r.json && r.json.error).filter(Boolean);
  chk('ON.10 公开响应中的错误码均在 spec/errors.json 登记', observed.every((c) => globalThis.__ERR_CODES.has(c)), observed.join(','));

  // 5. 端侧核心
  const core = await req('GET', '/api/core/health');
  if (core.status === 200) {
    const caps = core.json && core.json.capabilities || {};
    chk('ON.11 端侧核心声明 memoryPack=memory-pack/2', caps.memoryPack === 'memory-pack/2', caps.memoryPack);
    chk('ON.12 核心健康不含部署绝对路径', !NO_LEAK.some((re) => re.test(core.text)) && !(String(core.json.db || '').includes('/')), core.json && core.json.db);
  } else {
    chk('ON.11 端侧核心可用（L1 必需）', levelN < 1 && core.status === 503 && core.json && core.json.error === 'core-unavailable',
      `${core.status} ${core.json && core.json.error || ''}`);
  }
  if (levelN >= 1) chk('ON.13 L1 要求端侧核心 200', core.status === 200, core.status);

  // 6. 同步中继：负向探针（不写数据）
  const ns = 'conf-' + crypto.randomBytes(4).toString('hex');
  const key = 'conf-block-' + crypto.randomBytes(8).toString('hex');
  const plain = await req('POST', '/api/sync/push', { ns, key, env: { format: 'memory-pack/2-enc', text: '明文不应被接收' } });
  chk('ON.14 中继拒收明文/未知字段（400 ciphertext_envelope_required）',
    plain.status === 400 && plain.json && plain.json.error === 'ciphertext_envelope_required', `${plain.status} ${plain.json && plain.json.error || ''}`);
  const badNs = await req('POST', '/api/sync/push', { ns: 'bad ns', key, env: {} });
  chk('ON.15 非法命名空间被拒（400 bad_namespace）', badNs.status === 400 && badNs.json && badNs.json.error === 'bad_namespace', badNs.status);
  const badKey = await req('POST', '/api/sync/push', { ns, key: 'short', env: {} });
  chk('ON.16 非法块键被拒（400 bad_key）', badKey.status === 400 && badKey.json && badKey.json.error === 'bad_key', badKey.status);
  const st = await req('GET', `/api/sync/status?ns=${ns}`);
  chk('ON.17 空命名空间状态查询 200 且 blocks=0', st.status === 200 && st.json && st.json.ok === true && st.json.blocks === 0, `${st.status}`);

  // 7. L2：密文中继写入-回读（仅 conformance 命名空间）
  if (levelN >= 2) {
    const env = {
      format: 'memory-pack/2-enc', v: 1, alg: 'aes-256-gcm', kdf: 'pbkdf2', iter: 210000,
      salt: crypto.randomBytes(16).toString('base64'), iv: crypto.randomBytes(12).toString('base64'),
      data: crypto.randomBytes(120).toString('base64'),
    };
    const envErr = validateSchema(schema('sync-envelope'), env);
    const before = Date.now();
    const push = await req('POST', '/api/sync/push', { ns, key, env, at: before });
    chk('ON.18 合规密文信封写入成功', envErr.length === 0 && push.status === 200 && push.json && push.json.ok === true && push.json.size > 0,
      `${push.status} ${push.json && push.json.error || ''}`);
    const raw = await req('POST', '/api/sync/push', { ns, key: key + '-raw', env: { ...env, payload: 'leak' } });
    chk('ON.19 夹带未知字段的信封仍被拒', raw.status === 400 && raw.json && raw.json.error === 'ciphertext_envelope_required', raw.status);
    const pull = await req('GET', `/api/sync/pull?ns=${ns}&since=${before - 1}`);
    const got = pull.json && Array.isArray(pull.json.blocks) ? pull.json.blocks.find((b) => b.key === key) : null;
    chk('ON.20 回读信封与写入逐字节一致', pull.status === 200 && !!got && JSON.stringify(got.env) === JSON.stringify(env)
      && validateSchema(schema('sync-envelope'), got.env).length === 0, `${pull.status}`);
    const st2 = await req('GET', `/api/sync/status?ns=${ns}`);
    chk('ON.21 命名空间块计数递增', st2.status === 200 && st2.json && st2.json.blocks >= 1 && st2.json.bytes >= push.json.size,
      st2.json ? st2.json.blocks : '');
    chk('ON.22 中继响应不回显明文载荷', !/明文不应被接收|payload/.test(String(pull.text)));
  }
}

// ---------- 主流程 ----------
try {
  selfTest();
  if (BASE) await online();
} catch (e) {
  chk('RUN 未捕获异常', false, String(e && e.message || e));
}

const passed = results.filter((r) => r.pass).length;
const failed = results.length - passed;
if (JSON_OUT) {
  console.log(JSON.stringify({ level: BASE ? LEVEL : 'L0', base: BASE || null, passed, failed, results }, null, 2));
} else {
  for (const r of results) console.log(`${r.pass ? 'PASS' : 'FAIL'}  ${r.name}${r.pass ? '' : '  → ' + r.detail}`);
  console.log(`\n[MEM/1.0] ${BASE ? 'online ' + LEVEL : 'offline L0'}: ${passed} passed, ${failed} failed`);
}
process.exit(failed ? 1 : 0);

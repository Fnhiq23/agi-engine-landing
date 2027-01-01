// AGI Engine MEM/1.0 参考客户端（Node.js ≥ 18，零第三方依赖）
// 覆盖：Memory Pack v2 校验（规范化 JSON / Merkle 根）、端侧核心 / 同步中继 HTTP 调用、Ed25519 管理签名。
// 定位：规范性行为的最小可读实现，供第三方对照与集成；生产调用仍建议做超时/重试/审计封装。
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const PACK_FORMAT = 'memory-pack/2';
export const PACK_ENC_FORMAT = 'memory-pack/2-enc';
export const PROTOCOL = 'MEM/1.0';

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

/** 规范化 JSON（MEM-1 §4.1）：键按码点序递归排序、数组保序、无多余空白；与 JSON 语义对齐（省略 undefined 对象属性、非有限数→null） */
export function canonicalJson(v) {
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

export function leafHash(item) { return sha256hex(canonicalJson(item)); }

export function merkleRoot(leaves) {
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

/** 校验 Memory Pack v2（不依赖服务端）：格式、计数、内容哈希、Merkle 根、grants 隔离 */
export function verifyPack(pack) {
  const fail = (reason) => ({ ok: false, reason });
  if (!pack || typeof pack !== 'object') return fail('not_object');
  if (pack.format !== PACK_FORMAT) return fail('format_mismatch');
  const mf = pack.manifest;
  if (!mf || typeof mf !== 'object') return fail('manifest_missing');
  const sem = pack.semantic?.items || [], epi = pack.episodic?.items || [], pro = pack.procedural?.items || [];
  if (!Array.isArray(sem) || !Array.isArray(epi) || !Array.isArray(pro)) return fail('items_malformed');
  // v5.26：清单计数必填且四项全核（原先 counts 缺失直接跳过计数校验）
  const counts = mf.counts;
  if (!counts || typeof counts !== 'object') return fail('counts_missing');
  for (const [k, arr] of [['semantic', sem], ['episodic', epi], ['procedural', pro]]) {
    if (typeof counts[k] !== 'number' || counts[k] !== arr.length) return fail('count_' + k);
  }
  const units = [...sem, ...epi, ...pro];
  if (typeof counts.leaves === 'number' && counts.leaves !== units.length) return fail('count_leaves');
  const leaves = units.map(leafHash);
  const root = merkleRoot(leaves);
  if (!mf.merkleRoot || mf.merkleRoot !== root) return fail('merkle_root_mismatch');
  // v5.26：审计叶序列也必须逐项一致（原先只比 root，漏检 audit.leaves 篡改/缺失）
  if (!pack.audit || typeof pack.audit !== 'object' || !Array.isArray(pack.audit.leaves)) return fail('audit_missing');
  if (pack.audit.root !== root) return fail('audit_root_mismatch');
  if (pack.audit.leaves.length !== leaves.length) return fail('audit_leaves_mismatch');
  for (let i = 0; i < leaves.length; i++) if (pack.audit.leaves[i] !== leaves[i]) return fail('audit_leaves_mismatch');
  for (let i = 0; i < sem.length; i++) {
    const u = sem[i];
    if (!u || typeof u.content !== 'string' || sha256hex(u.content) !== u.content_hash) return fail('content_hash_' + (i + 1));
  }
  // v5.26：grants 必填且必须为空数组（原先整个 grants 缺失也判通过）
  if (!pack.grants || !Array.isArray(pack.grants.items)) return fail('grants_must_be_empty');
  if (pack.grants.items.length) return fail('grants_must_be_empty');
  return { ok: true, root, counts: { semantic: sem.length, episodic: epi.length, procedural: pro.length } };
}

/** 合并两个进程内的记忆记录（LWW：updated_at_ms 主序，version 次序；相等保留先到者） */
export function lwwMerge(a, b) {
  if (!a) return b; if (!b) return a;
  if (a.updated_at_ms !== b.updated_at_ms) return a.updated_at_ms > b.updated_at_ms ? a : b;
  return (b.version || 0) > (a.version || 0) ? b : a;
}

/** 构造 Ed25519 管理签名头（MEM-2 §3.2）；body 为对象或字符串，GET 时传 undefined */
export function signAdminRequest({ method, pathname, body, keyId, privateKeyPem, timestamp = Math.floor(Date.now() / 1000), nonce = crypto.randomBytes(16).toString('hex') }) {
  const bodyStr = body === undefined ? '' : (typeof body === 'string' ? body : JSON.stringify(body));
  const canonical = ['AGI-ADMIN-V1', method.toUpperCase(), pathname, String(timestamp), nonce, sha256hex(bodyStr)].join('\n');
  const signature = crypto.sign(null, Buffer.from(canonical, 'utf8'), privateKeyPem).toString('base64');
  return {
    'x-agi-admin-key': keyId,
    'x-agi-admin-timestamp': String(timestamp),
    'x-agi-admin-nonce': nonce,
    'x-agi-admin-signature': signature,
  };
}

export class MemClient {
  constructor({ base, adminToken = null, timeoutMs = 15000 } = {}) {
    if (!base) throw new Error('base required');
    this.base = base; this.adminToken = adminToken; this.timeoutMs = timeoutMs;
  }
  url(p) {
    const u = new URL(this.base);
    const [pPath, pQuery] = p.split('?');
    const qs = [u.search ? u.search.slice(1) : '', pQuery || ''].filter(Boolean).join('&');
    return `${u.protocol}//${u.host}${pPath}${qs ? '?' + qs : ''}`;
  }
  async call(method, p, body, headers = {}) {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), this.timeoutMs);
    try {
      const h = { ...headers };
      if (body !== undefined) h['content-type'] = 'application/json';
      if (this.adminToken && !h['x-agi-admin-token'] && !h['x-agi-admin-session']) h['x-agi-admin-token'] = this.adminToken;
      const r = await fetch(this.url(p), { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body), signal: ctl.signal });
      const text = await r.text();
      let json = null; try { json = JSON.parse(text); } catch {}
      if (!r.ok) {
        const err = new Error(`HTTP ${r.status} ${json?.error || ''}`.trim());
        err.status = r.status; err.body = json; throw err;
      }
      return json;
    } finally { clearTimeout(t); }
  }
  health() { return this.call('GET', '/api/core/health'); }
  remember(record) { return this.call('POST', '/api/core/memories', record); }
  search(q, k = 5) { return this.call('GET', `/api/core/search?q=${encodeURIComponent(q)}&k=${Number(k)}`); }
  forget(id) { return this.call('POST', '/api/core/memories/delete', { id }); }
  exportPack(lang = 'zh-CN') { return this.call('POST', '/api/core/export-pack', { lang }); }
  importPack(pack, source = 'sdk') { return this.call('POST', '/api/core/import-pack', { pack, source }); }

  // ---- 同步中继（MEM-2 §5）：只发密文信封 ----
  async syncPush(ns, key, env, at = Date.now()) {
    if (!env || typeof env !== 'object' || Array.isArray(env)) throw new Error('envelope required');
    const allowed = new Set(['format', 'v', 'alg', 'kdf', 'iter', 'm', 't', 'p', 'salt', 'iv', 'data']);
    for (const k of Object.keys(env)) if (!allowed.has(k)) throw new Error('envelope has unknown field: ' + k);
    return this.call('POST', '/api/sync/push', { ns, key, env, at });
  }
  syncPull(ns, since = 0) { return this.call('GET', `/api/sync/pull?ns=${encodeURIComponent(ns)}&since=${Number(since) || 0}`); }
  syncStatus(ns) { return this.call('GET', `/api/sync/status?ns=${encodeURIComponent(ns)}`); }

  // ---- 管理面（需令牌或会话；推荐改用 signAdminRequest 走签名） ----
  cpHealth() { return this.call('GET', '/api/cp/health'); }
  assets() { return this.call('GET', '/api/cp/assets'); }
  createSession(label = 'sdk', ttlSec = 900) { return this.call('POST', '/api/cp/admin/session', { label, ttlSec }); }
}

// 自检：node sdk/node/agi-memory.mjs --selftest
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url) && process.argv.includes('--selftest')) {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
  const pack = JSON.parse(fs.readFileSync(path.join(root, 'spec/examples/pack-v2.example.json'), 'utf8'));
  const v = verifyPack(pack);
  let pass = 0, fail = 0;
  const chk = (name, cond, d = '') => { cond ? pass++ : fail++; console.log(`${cond ? 'PASS' : 'FAIL'}  ${name}${cond ? '' : '  ' + d}`); };
  chk('SDK.1 样例 pack 校验通过且根一致', v.ok && v.root === pack.manifest.merkleRoot, JSON.stringify(v));
  const bad = JSON.parse(JSON.stringify(pack)); bad.semantic.items[0].content += '改';
  chk('SDK.2 篡改正文被拒', verifyPack(bad).ok === false && verifyPack(bad).reason === 'merkle_root_mismatch', JSON.stringify(verifyPack(bad)));
  const bad2 = JSON.parse(JSON.stringify(pack)); bad2.grants.items.push({ id: 'g1' });
  chk('SDK.3 非空 grants 被拒', verifyPack(bad2).ok === false && verifyPack(bad2).reason === 'grants_must_be_empty');
  const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519');
  const h = signAdminRequest({ method: 'post', pathname: '/api/cp/admin/session', body: { label: 't' }, keyId: 'k1', privateKeyPem: privateKey });
  const canonical = ['AGI-ADMIN-V1', 'POST', '/api/cp/admin/session', h['x-agi-admin-timestamp'], h['x-agi-admin-nonce'], sha256hex(JSON.stringify({ label: 't' }))].join('\n');
  chk('SDK.4 签名可被公钥验证（规范串一致）', crypto.verify(null, Buffer.from(canonical, 'utf8'), publicKey, Buffer.from(h['x-agi-admin-signature'], 'base64')));
  const merged = lwwMerge({ id: 'x', updated_at_ms: 1, version: 1, content: 'a' }, { id: 'x', updated_at_ms: 2, version: 1, content: 'b' });
  chk('SDK.5 LWW 合并取更新时间较新者', merged.content === 'b');
  const cj1 = canonicalJson({ b: 1, a: undefined, c: NaN, d: [undefined, Infinity, 'x'] });
  chk('SDK.6 规范化 JSON 对 undefined/非有限数语义与 JSON 对齐', cj1 === '{"b":1,"c":null,"d":[null,null,"x"]}', cj1);
  const cj2 = canonicalJson({ '😀': 1, '\uE000': 2, 'a': 3 });
  chk('SDK.7 规范化 JSON 键按码点序（非 UTF-16 码元序）', cj2 === '{"a":3,"\uE000":2,"😀":1}', cj2);
  const noCounts = JSON.parse(JSON.stringify(pack)); delete noCounts.manifest.counts;
  chk('SDK.8 缺失 counts 的 pack 被拒', verifyPack(noCounts).ok === false && verifyPack(noCounts).reason === 'counts_missing', JSON.stringify(verifyPack(noCounts)));
  const noGrants = JSON.parse(JSON.stringify(pack)); delete noGrants.grants;
  chk('SDK.9 缺失 grants 的 pack 被拒', verifyPack(noGrants).ok === false && verifyPack(noGrants).reason === 'grants_must_be_empty', JSON.stringify(verifyPack(noGrants)));
  const badLeaves = JSON.parse(JSON.stringify(pack)); badLeaves.audit.leaves[0] = '0'.repeat(64);
  chk('SDK.10 audit.leaves 被篡改时被拒', verifyPack(badLeaves).ok === false && verifyPack(badLeaves).reason === 'audit_leaves_mismatch', JSON.stringify(verifyPack(badLeaves)));
  console.log(`\n[SDK MEM/1.0] ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
}

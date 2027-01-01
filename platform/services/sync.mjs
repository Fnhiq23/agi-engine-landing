// 控制面服务 3/9 · sync：密文块中继（只收加密信封，拒绝明文/未知字段）+ 无状态 CRDT 合并校验。
import path from 'node:path';
import { loadStateCached, saveStateGrouped } from '../lib/store.mjs';
import { mergeMany, digestDoc, statsDoc } from '../lib/crdt.mjs';

export const meta = { name: 'sync', version: '1.0.0', description: '密文块中继 + CRDT 合并（仅存密文）' };
const ENV_KEYS = new Set(['format', 'v', 'alg', 'kdf', 'iter', 'm', 't', 'p', 'salt', 'iv', 'data']);
const MAX_BLOCK = 512 * 1024;
const MAX_BLOCKS = 128;
// v5.26：状态文件全局配额，防止命名空间/块数/密文总量无界增长拖垮 JSON 状态读写
const MAX_NAMESPACES = 128;
const MAX_TOTAL_BLOCKS = 2048;
const MAX_TOTAL_BYTES = 16 * 1024 * 1024;

function sf(dp) { return path.join(path.dirname(dp), 'sync.json'); }
function load(dp) { return loadStateCached(sf(dp), { namespaces: {} }); }
function nsOk(ns) { return /^[A-Za-z0-9_-]{8,80}$/.test(String(ns || '')); }
function keyOk(k) { return /^[A-Za-z0-9_.:-]{8,128}$/.test(String(k || '')); }
function envOk(env) {
  if (!env || typeof env !== 'object' || Array.isArray(env)) return false;
  for (const k of Object.keys(env)) if (!ENV_KEYS.has(k)) return false;
  const data = typeof env.data === 'string' ? env.data : '';
  if (!/^[A-Za-z0-9+/=]+$/.test(data) || data.length < 48 || data.length % 4 !== 0) return false;
  if (typeof env.iv !== 'string' || !/^[A-Za-z0-9+/=]+$/.test(env.iv)) return false;
  if (typeof env.salt !== 'string' || !/^[A-Za-z0-9+/=]+$/.test(env.salt)) return false;
  if (Buffer.byteLength(data, 'utf8') > MAX_BLOCK) return false;
  return true;
}

export async function handle({ action, body = {}, query = {}, dataPath: dp }) {
  const st = load(dp);
  if (action === 'health') {
    const namespaces = Object.keys(st.namespaces || {});
    let blocks = 0;
    for (const n of namespaces) blocks += (st.namespaces[n].blocks || []).length;
    return { ok: true, service: 'sync', namespaces: namespaces.length, blocks };
  }
  if (action === 'push') {
    const ns = String(body.ns || ''), key = String(body.key || ''), env = body.env;
    if (!nsOk(ns)) return { ok: false, error: 'bad_namespace' };
    if (!keyOk(key)) return { ok: false, error: 'bad_key' };
    if (!envOk(env)) return { ok: false, error: 'ciphertext_envelope_required' };
    const isNewNs = !st.namespaces[ns];
    if (isNewNs && Object.keys(st.namespaces).length >= MAX_NAMESPACES) {
      return { ok: false, error: 'quota_exceeded', scope: 'namespaces', limit: MAX_NAMESPACES };
    }
    const nso = st.namespaces[ns] || (st.namespaces[ns] = { blocks: [], createdAt: new Date().toISOString() });
    const atNum = Number(body.at);
    const at = Number.isFinite(atNum) && atNum > 0 ? Math.trunc(atNum) : Date.now();
    const rec = { key, at, size: Buffer.byteLength(JSON.stringify(env), 'utf8'), env };
    const idx = nso.blocks.findIndex((b) => b.key === key);
    if (idx >= 0) nso.blocks[idx] = rec; else nso.blocks.push(rec);
    nso.blocks.sort((a, b) => (a.at || 0) - (b.at || 0));
    if (nso.blocks.length > MAX_BLOCKS) nso.blocks = nso.blocks.slice(-MAX_BLOCKS);
    let totalBlocks = 0, totalBytes = 0;
    for (const n of Object.keys(st.namespaces)) {
      for (const b of (st.namespaces[n].blocks || [])) { totalBlocks++; totalBytes += Number(b.size) || 0; }
    }
    if (totalBlocks > MAX_TOTAL_BLOCKS || totalBytes > MAX_TOTAL_BYTES) {
      return { ok: false, error: 'quota_exceeded', scope: totalBlocks > MAX_TOTAL_BLOCKS ? 'blocks' : 'bytes',
        limits: { namespaces: MAX_NAMESPACES, blocks: MAX_TOTAL_BLOCKS, bytes: MAX_TOTAL_BYTES } };
    }
    await saveStateGrouped(sf(dp), st);
    return { ok: true, ns, key, at, size: rec.size, blocks: nso.blocks.length };
  }
  if (action === 'pull') {
    const ns = String(query.ns || body.ns || '');
    if (!nsOk(ns)) return { ok: false, error: 'bad_namespace' };
    const since = Number(query.since || body.since || 0) || 0;
    const nso = st.namespaces[ns];
    if (!nso) return { ok: true, ns, blocks: [], count: 0 };
    const blocks = (nso.blocks || []).filter((x) => (x.at || 0) > since);
    let bytes = 0; for (const b of blocks) bytes += b.size || 0;
    return { ok: true, ns, blocks, count: blocks.length, bytes };
  }
  if (action === 'status') {
    const ns = String(query.ns || body.ns || '');
    if (ns && !nsOk(ns)) return { ok: false, error: 'bad_namespace' };
    if (ns) {
      const nso = st.namespaces[ns] || { blocks: [] };
      let bytes = 0; for (const b of nso.blocks || []) bytes += b.size || 0;
      return { ok: true, ns, blocks: (nso.blocks || []).length, bytes };
    }
    let blocks = 0, bytes = 0;
    for (const n of Object.keys(st.namespaces || {})) {
      for (const b of st.namespaces[n].blocks || []) { blocks++; bytes += b.size || 0; }
    }
    return { ok: true, namespaces: Object.keys(st.namespaces || {}).length, blocks, bytes };
  }
  if (action === 'crdt-merge') {
    const docs = Array.isArray(body.docs) ? body.docs.slice(0, 32) : [];
    if (!docs.length) return { ok: false, error: 'docs_required' };
    const merged = mergeMany(docs);
    return { ok: true, merged, digest: digestDoc(merged), stats: statsDoc(merged),
      note: '合并为确定性 LWW-Element-Map（HLC + 墓碑），交换律/结合律/幂等' };
  }
  return { ok: false, error: 'unknown_action', action };
}

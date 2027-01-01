// 控制面服务 7/9 · audit：只追加审计链（每条含 prev/hash），提供 Merkle 根与区间查询。
import crypto from 'node:crypto';
import path from 'node:path';
import { loadStateCached, saveStateGrouped } from '../lib/store.mjs';

export const meta = { name: 'audit', version: '1.0.0', description: '只追加审计链 + Merkle 根（不含内容正文）' };

function sf(dp) { return path.join(path.dirname(dp), 'audit.json'); }
function load(dp) { return loadStateCached(sf(dp), { entries: [], seq: 0, head: '0000000000000000', anchor: '0000000000000000' }); }
function sha(s) { return crypto.createHash('sha256').update(s).digest('hex'); }
function entryHash(prev, e) { return sha(prev + '|' + e.seq + '|' + e.ts + '|' + e.kind + '|' + JSON.stringify(e.meta)); }

function merkleRoot(leaves) {
  if (!leaves.length) return sha('empty');
  let level = leaves.slice();
  while (level.length > 1) {
    const next = [];
    for (let i = 0; i < level.length; i += 2) next.push(sha(level[i] + (level[i + 1] || level[i])));
    level = next;
  }
  return level[0];
}

export async function handle({ action, body = {}, query = {}, dataPath: dp }) {
  const st = load(dp);
  if (action === 'health') return { ok: true, service: 'audit', entries: st.entries.length, head: (st.head || '').slice(0, 16) };
  if (action === 'append') {
    const kind = String(body.kind || 'event').slice(0, 60);
    const meta = (body.meta && typeof body.meta === 'object') ? body.meta : {};
    const clean = {};
    for (const [k, v] of Object.entries(meta).slice(0, 16)) {
      const kk = String(k).slice(0, 40);
      clean[kk] = (v && typeof v === 'object') ? '[object]' : String(v).slice(0, 160);
    }
    const seq = (st.seq || 0) + 1;
    const e = { seq, ts: Date.now(), kind, meta: clean };
    e.prev = st.head || 'genesis';
    e.hash = entryHash(e.prev, e);
    st.entries.push(e);
    if (st.entries.length > 5000) {
      const dropped = st.entries.slice(0, st.entries.length - 5000);
      st.entries = st.entries.slice(-5000);
      // v5.26：截断后记录锚点，避免 verify 在首条记录处必然失配
      st.anchor = dropped[dropped.length - 1].hash;
    }
    st.seq = seq; st.head = e.hash;
    await saveStateGrouped(sf(dp), st);
    return { ok: true, entry: e };
  }
  if (action === 'query') {
    const limit = Math.max(1, Math.min(500, Number(query.limit || body.limit) || 50));
    const kind = String(query.kind || body.kind || '');
    let out = st.entries;
    if (kind) out = out.filter((x) => x.kind === kind);
    return { ok: true, entries: out.slice(-limit), count: out.length };
  }
  if (action === 'proof') {
    const leaves = st.entries.map((e) => e.hash);
    return { ok: true, entries: st.entries.length, merkleRoot: merkleRoot(leaves), head: st.head,
      note: 'Merkle 根仅覆盖本服务审计条目，不含正文/用户标识' };
  }
  if (action === 'verify') {
    let prev = st.anchor || '0000000000000000', ok = true, badAt = -1;
    for (const e of st.entries) {
      if (e.prev !== prev || entryHash(e.prev, e) !== e.hash) { ok = false; badAt = e.seq; break; }
      prev = e.hash;
    }
    if (ok && st.entries.length && prev !== st.head) { ok = false; badAt = st.entries[st.entries.length - 1].seq; }
    return { ok, entries: st.entries.length, badAt, anchor: (st.anchor || '0000000000000000').slice(0, 16), head: prev.slice(0, 16),
      merkleRoot: merkleRoot(st.entries.map((e) => e.hash)) };
  }
  return { ok: false, error: 'unknown_action', action };
}

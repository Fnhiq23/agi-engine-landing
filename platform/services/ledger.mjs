// 控制面服务 6/9 · ledger：仅本机/平台内演示型用量账本（哈希链），非资金通道、非代币、不可提现。
import crypto from 'node:crypto';
import path from 'node:path';
import { loadStateCached, saveStateGrouped } from '../lib/store.mjs';

export const meta = { name: 'ledger', version: '1.0.0', description: '演示型用量账本（哈希链，无资金通道）' };

function sf(dp) { return path.join(path.dirname(dp), 'ledger.json'); }
function load(dp) { return loadStateCached(sf(dp), { entries: [], seq: 0, head: 'genesis', anchor: 'genesis' }); }
function h(prev, e) {
  return crypto.createHash('sha256').update(prev + '|' + e.seq + '|' + e.ts + '|' + e.account + '|' + e.kind + '|' + e.delta + '|' + e.memo).digest('hex');
}

export async function handle({ action, body = {}, query = {}, dataPath: dp }) {
  const st = load(dp);
  if (action === 'health') return { ok: true, service: 'ledger', entries: st.entries.length, head: (st.head || '').slice(0, 16),
    note: '演示记账，无真实资金通道/无代币/不可提现' };
  if (action === 'append') {
    const account = String(body.account || 'anon').slice(0, 80);
    const kind = String(body.kind || 'usage').slice(0, 40);
    const delta = Math.max(-1000000, Math.min(1000000, Number(body.delta) || 0));
    const memo = String(body.memo || '').slice(0, 120);
    const seq = (st.seq || 0) + 1;
    const e = { seq, ts: Date.now(), account, kind, delta, memo };
    e.prev = st.head || 'genesis';
    e.hash = h(e.prev, e);
    st.entries.push(e);
    if (st.entries.length > 2000) {
      const dropped = st.entries.slice(0, st.entries.length - 2000);
      st.entries = st.entries.slice(-2000);
      // v5.26：截断后记录锚点；否则 verify 从 'genesis' 起算永远在首条失配
      st.anchor = dropped[dropped.length - 1].hash;
    }
    st.seq = seq; st.head = e.hash;
    await saveStateGrouped(sf(dp), st);
    return { ok: true, entry: e, balanceHint: st.entries.filter((x) => x.account === account).reduce((a, x) => a + x.delta, 0),
      note: '演示积分记账，非资金/非代币/不可提现' };
  }
  if (action === 'list') {
    const account = String(query.account || body.account || '');
    let out = st.entries;
    if (account) out = out.filter((x) => x.account === account);
    return { ok: true, entries: out.slice(-100), count: out.length };
  }
  if (action === 'verify') {
    let prev = st.anchor || 'genesis', ok = true, badAt = -1;
    for (const e of st.entries) {
      if (e.prev !== prev || h(e.prev, e) !== e.hash) { ok = false; badAt = e.seq; break; }
      prev = e.hash;
    }
    if (ok && st.entries.length && prev !== st.head) { ok = false; badAt = st.entries[st.entries.length - 1].seq; }
    return { ok, entries: st.entries.length, badAt, anchor: (st.anchor || 'genesis').slice(0, 16), head: prev.slice(0, 16),
      note: '仅校验本地账本哈希链完整性；非审计机构鉴证' };
  }
  return { ok: false, error: 'unknown_action', action };
}

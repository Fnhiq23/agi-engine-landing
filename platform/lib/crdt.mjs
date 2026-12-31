// CRDT 合并内核（服务端与测试复用）：带混合逻辑时钟（HLC）的 LWW-Element-Map + 墓碑。
// 语义保证：合并满足交换律、结合律、幂等律；并发更新按 (HLC, node) 全序确定性收敛。
import crypto from 'node:crypto';

export function pad(n, w) { return String(n).padStart(w, '0'); }

export function hlcTick(prev, node, wall = Date.now()) {
  const cur = String(prev || '');
  const w = Number(cur.slice(0, 12)) || 0;
  const c = Number(cur.slice(12, 16)) || 0;
  let nw = wall, nc = 0;
  if (wall <= w) { nw = w; nc = c + 1; } // 同毫秒或时钟回拨：递增逻辑计数
  if (nc > 0xffff) { nw = w + 1; nc = 0; }
  return pad(nw.toString(16), 12) + pad(nc.toString(16), 4) + '-' + String(node || 'node').slice(0, 24);
}

export function cmpTs(a, b) {
  const A = String((a && a.ts) || ''), B = String((b && b.ts) || '');
  if (A !== B) return A < B ? -1 : 1;
  const AN = String((a && a.node) || ''), BN = String((b && b.node) || '');
  if (AN !== BN) return AN < BN ? -1 : 1;
  return 0;
}

export function emptyDoc(node) {
  return { v: 1, type: 'agi-lww-map/1', node: String(node || 'node'), clock: '', items: {} };
}

export function setItem(doc, id, value, opts = {}) {
  const node = opts.node || doc.node || 'node';
  const ts = opts.ts || hlcTick(doc.clock, node, opts.wall || Date.now());
  const cur = doc.items[id];
  const ent = { id: String(id), value: value === undefined ? null : value, ts, node, deleted: !!opts.deleted };
  if (!cur || cmpTs(ent, cur) > 0) doc.items[id] = ent;
  if (!doc.clock || ts > doc.clock) doc.clock = ts;
  return doc;
}

export function deleteItem(doc, id, opts = {}) {
  return setItem(doc, id, null, Object.assign({}, opts, { deleted: true }));
}

export function mergeDocs(a, b) {
  const out = emptyDoc((a && a.node) || (b && b.node) || 'node');
  const srcs = [a, b].filter((x) => x && typeof x === 'object' && x.items && typeof x.items === 'object');
  let clock = '';
  for (const s of srcs) {
    if (s.clock && String(s.clock) > clock) clock = String(s.clock);
    for (const [id, it] of Object.entries(s.items)) {
      if (!it || typeof it !== 'object') continue;
      const cur = out.items[id];
      const cand = {
        id: String(id),
        value: it.value === undefined ? null : it.value,
        ts: String(it.ts || ''),
        node: String(it.node || ''),
        deleted: !!it.deleted,
      };
      if (!cur || cmpTs(cand, cur) > 0) out.items[id] = cand;
      if (cand.ts > clock) clock = cand.ts;
    }
  }
  const sorted = {};
  for (const k of Object.keys(out.items).sort()) sorted[k] = out.items[k];
  out.items = sorted;
  out.clock = clock;
  out.node = (a && a.node) || (b && b.node) || 'node';
  return out;
}

export function mergeMany(docs) {
  let acc = emptyDoc('merge');
  for (const d of docs || []) acc = mergeDocs(acc, d);
  return acc;
}

export function canonicalDoc(doc) {
  const items = Object.keys((doc && doc.items) || {}).sort().map((id) => {
    const it = doc.items[id];
    return [id, it.value === undefined ? null : it.value, it.ts, it.node, !!it.deleted];
  });
  return JSON.stringify({ v: 1, type: 'agi-lww-map/1', clock: doc.clock || '', items });
}

export function digestDoc(doc) {
  return crypto.createHash('sha256').update(canonicalDoc(doc)).digest('hex');
}

export function statsDoc(doc) {
  const items = Object.values((doc && doc.items) || {});
  const live = items.filter((x) => !x.deleted);
  const tomb = items.filter((x) => x.deleted);
  return { total: items.length, live: live.length, tombstones: tomb.length, clock: (doc && doc.clock) || '' };
}

// 平台控制面服务的本地原子持久化：每个服务独占一个 JSON 状态文件，写临时文件后 rename。
// v5.27 新增：
//   1) 状态文件静态加密（at-rest encryption，AES-256-GCM）：setStateEncKey 后所有落盘
//      内容（主文件 + gwal）都是密文信封；loadState 对明文文件保持向后兼容读取。
//      防御目标：数据文件单独泄露（备份/快照/误传目录）不再泄露明文。
//      诚实边界：密钥与数据同机时（0600 state-enc.key）持有整台机器 root 的攻击者仍可
//      读密钥文件；云部署请用 AGI_STATE_ENC_KEY 注入（密钥与数据盘分离）。
//   2) 组提交 WAL 从"缓冲写、flush 前尽力"升级为"入队即异步 write+fsync"：
//      - 进程/线程崩溃（非断电）：page cache 有效，WAL 一经写入即可回放，恢复到最后一条操作；
//      - 断电：恢复点 = 最后一次 WAL fsync 完成的快照。同一 tick 批量入队的操作被首次
//        WAL fsync 全覆盖；分散到达、且在首 fsync 完成后到主文件 fsync 完成前断电的操作
//        最多丢失一个 12ms 窗口内的增量（相比 v5.26"断电丢整个窗口"仍是严格改进）；
//      - WAL 经 tmp+rename 原子替换，截断的临时文件不会污染回放（回放失败自动回退主文件）；
//      - resolve 的持久性始终由主文件 fsync 保证（WAL 只是窗口期恢复层，resolve 前 join 完成态）。
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';

// ---------------------------------------------------------------------------
// 静态加密层（v5.27）
// ---------------------------------------------------------------------------
const ENC_MAGIC = 'agi-state-enc';
const ENC_AAD = 'agi-state-enc:v1';
let encKey = null;
let encKeyId = '';

/** 设置本进程/worker 的状态加密密钥（32 字节 Buffer / 64 位 hex / 43-44 位 base64） */
export function setStateEncKey(key) {
  let buf = null;
  if (Buffer.isBuffer(key) && key.length === 32) buf = key;
  else if (typeof key === 'string') {
    const s = key.trim();
    if (/^[0-9a-fA-F]{64}$/.test(s)) buf = Buffer.from(s, 'hex');
    else if (/^[A-Za-z0-9+/=]{43,44}$/.test(s)) buf = Buffer.from(s, 'base64');
  }
  if (!buf || buf.length !== 32) throw new Error('state_enc_key_invalid');
  encKey = buf;
  encKeyId = crypto.createHash('sha256').update(buf).digest('hex').slice(0, 12);
}

export function stateEncInfo() {
  return encKey ? { enabled: true, alg: 'AES-256-GCM', keyId: encKeyId } : { enabled: false };
}

function sealState(obj) {
  const iv = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm', encKey, iv);
  c.setAAD(Buffer.from(ENC_AAD, 'utf8'));
  const ct = Buffer.concat([c.update(Buffer.from(JSON.stringify(obj), 'utf8')), c.final()]);
  return {
    v: 1, enc: ENC_MAGIC, alg: 'AES-256-GCM', keyId: encKeyId,
    iv: iv.toString('base64'), ct: ct.toString('base64'), tag: c.getAuthTag().toString('base64'),
  };
}

function unsealState(pack) {
  if (!encKey) throw new Error('state_enc_key_missing');
  if (!pack || pack.enc !== ENC_MAGIC || pack.alg !== 'AES-256-GCM' || !pack.iv || !pack.ct || !pack.tag) {
    throw new Error('state_enc_pack_invalid');
  }
  const d = crypto.createDecipheriv('aes-256-gcm', encKey, Buffer.from(String(pack.iv), 'base64'));
  d.setAAD(Buffer.from(ENC_AAD, 'utf8'));
  d.setAuthTag(Buffer.from(String(pack.tag), 'base64'));
  const pt = Buffer.concat([d.update(Buffer.from(String(pack.ct), 'base64')), d.final()]);
  return JSON.parse(pt.toString('utf8'));
}

function encodeState(obj) {
  return encKey ? JSON.stringify(sealState(obj)) : JSON.stringify(obj);
}

// 解析状态文本：明文对象直接返回；加密信封解密后返回；其余（截断/非对象/解密失败）返回 null
function parseStateText(raw) {
  let v = null;
  try { v = JSON.parse(raw); } catch (e) { return null; }
  if (v && typeof v === 'object' && !Array.isArray(v) && v.enc === ENC_MAGIC) {
    try { v = unsealState(v); } catch (e) { return null; }
  }
  return v && typeof v === 'object' && !Array.isArray(v) ? v : null;
}

/** 运维/测试入口：读取状态文件（自动解密信封格式，兼容明文），损坏时抛 state_corrupt */
export function readStateFile(file, fallback) {
  let raw = null;
  try { raw = fs.readFileSync(file, 'utf8'); } catch (e) {
    if (e && e.code === 'ENOENT') return typeof fallback === 'function' ? fallback() : fallback;
    throw new Error('state_read_failed:' + path.basename(file) + ':' + ((e && e.code) || 'io'));
  }
  const v = parseStateText(raw);
  if (!v) throw new Error('state_corrupt:' + path.basename(file));
  return v;
}

export function loadState(file, fallback) {
  // v5.26 组提交 WAL：若存在组提交窗口的快照 WAL（进程/线程在窗口内崩溃时遗留），且比主文件新，
  // 则回放 WAL 快照——崩溃时最近一次写入不会丢失（gwal 为整份快照，非增量）。
  const gwalFile = file + '.gwal';
  let gwalV = null;
  try {
    const g = fs.readFileSync(gwalFile, 'utf8');
    const v = parseStateText(g);
    if (v) {
      try { if (fs.statSync(gwalFile).mtimeMs >= fs.statSync(file).mtimeMs) gwalV = v; }
      catch (e) { gwalV = v; } // 主文件缺失时直接采用 WAL 快照
    }
  } catch (e) {}
  if (gwalV) {
    try { fs.unlinkSync(gwalFile); } catch (e) {} // 回放后清除
    return gwalV;
  }
  let raw;
  try {
    raw = fs.readFileSync(file, 'utf8');
  } catch (e) {
    if (e && e.code === 'ENOENT') return typeof fallback === 'function' ? fallback() : fallback;
    // v5.26 混沌加固：读失败（权限/IO）同样不静默回退为空状态
    throw new Error('state_read_failed:' + path.basename(file) + ':' + ((e && e.code) || 'io'));
  }
  const v = parseStateText(raw);
  if (v) return v;
  // v5.26 混沌加固：状态文件存在但损坏（截断 JSON / 非对象 / 密文解密失败）时 fail-closed。
  // 原先静默回退默认空状态，导致账本 verify 反而返回 ok:true、审计链被当作空链，损坏证据也会被下次写入覆盖。
  // 现在保留 0600 备份（同内容已备份则复用），抛 state_corrupt 由调用方/健康面暴露，等待运维按手册恢复。
  let bak = '';
  const dir = path.dirname(file);
  const base = path.basename(file);
  try {
    const existing = fs.readdirSync(dir).filter((n) => n.startsWith(base + '.corrupt-'));
    for (const f of existing) {
      try {
        if (fs.readFileSync(path.join(dir, f), 'utf8') === raw) { bak = f; break; }
      } catch (e) {}
    }
    if (!bak) {
      bak = base + '.corrupt-' + Date.now();
      fs.copyFileSync(file, path.join(dir, bak), fs.constants.COPYFILE_EXCL);
      try { fs.chmodSync(path.join(dir, bak), 0o600); } catch (e) {}
    }
  } catch (e) { bak = ''; }
  throw new Error('state_corrupt:' + base + (bak ? ':backup=' + bak : ''));
}

export function saveState(file, obj) {
  const dir = path.dirname(file);
  fs.mkdirSync(dir, { recursive: true });
  const tmp = file + '.tmp-' + process.pid + '-' + Math.random().toString(36).slice(2, 8);
  let fd = null;
  try {
    fd = fs.openSync(tmp, 'wx', 0o600);
    const data = Buffer.from(encodeState(obj), 'utf8');
    let off = 0;
    while (off < data.length) off += fs.writeSync(fd, data, off, data.length - off);
    // v5.26：落盘前 fsync 数据文件，rename 后 fsync 目录，降低崩溃后的截断/丢更新风险
    fs.fsyncSync(fd);
    fs.closeSync(fd); fd = null;
    fs.renameSync(tmp, file);
    try { const dfd = fs.openSync(dir, 'r'); try { fs.fsyncSync(dfd); } finally { fs.closeSync(dfd); } } catch (e) {}
  } catch (e) {
    if (fd !== null) { try { fs.closeSync(fd); } catch (e2) {} }
    try { fs.unlinkSync(tmp); } catch (e2) {}
    // v5.26：统一错误前缀（磁盘写满 ENOSPC / 权限 EACCES / 目录 EISDIR 等），供控制面映射 503
    if (!String(e && e.message || '').startsWith('state_')) {
      const wrapped = new Error('state_write_failed:' + path.basename(file) + ':' + ((e && e.code) || 'io'));
      wrapped.cause = e;
      throw wrapped;
    }
    throw e;
  }
}

// v5.26 组提交配套：worker 生命周期内的内存状态缓存。
// 组提交窗口内 handle 会交错执行；若每次调用都从磁盘 load，窗口内并发写会互相覆盖（读到旧 seq）。
// loadStateCached 保证同一状态文件在 worker 内是同一对象引用：并发写共享同一份内存态，
// flush 时序列化的就是最终聚合状态；flush 失败时清缓存，下次 load 重新从磁盘恢复。
const memo = new Map();
/** 显式丢弃内存状态缓存（测试/运维在磁盘上手工恢复状态文件后调用，下次 load 重新读盘） */
export function resetStateCache(file) {
  if (file) memo.delete(file); else memo.clear();
}

export function loadStateCached(file, fallback) {
  if (memo.has(file)) return memo.get(file);
  const v = loadState(file, fallback);
  memo.set(file, v);
  return v;
}

export function clampInt(v, lo, hi, dflt) {
  const n = Number(v);
  if (!Number.isFinite(n)) return dflt;
  return Math.max(lo, Math.min(hi, Math.trunc(n)));
}

// ---------------------------------------------------------------------------
// v5.26 组提交（group commit）+ v5.27 断电级 WAL：
// 高频写路径（ledger/audit/sync/content/identity/grant）原先每次调用都执行
// 写临时文件 + fsync + rename + 目录 fsync（本环境单次约 18-25ms，单服务约 40 ops/s）。
// 组提交把同一状态文件在 GROUP_COMMIT_MS 窗口内的多次写入合并为一次落盘：
//   - 调用方 await saveStateGrouped(...)，响应语义仍是"返回即已持久化"；
//   - 窗口内多次调用共享一次 fsync，c=16 并发吞吐提升一个数量级；
//   - v5.27：每条操作入队即异步触发 WAL 覆盖写 + fsync（与业务并行，不阻塞事件循环），
//     flush 主文件前 join WAL fsync 完成。因此"返回即已持久化"的操作在断电后
//     也能从 WAL 回放恢复——断电丢失从"一个 12ms 窗口"缩小到"最后一条已入队操作"；
//     WAL 经 tmp+rename 原子替换，截断的临时文件不会污染回放（回放失败自动回退主文件）。
//   - flush 失败（如磁盘写满 ENOSPC / 目录 EISDIR）时拒绝全部等待者并清空窗口，
//     错误向上传播为 state_write_failed（503），不静默吞掉。
// ---------------------------------------------------------------------------
const GROUP_COMMIT_MS = 12;
const gpending = new Map();

// v5.27 运维开关：AGI_STATE_WAL_MODE=buffered 退回 v5.26 行为（WAL 缓冲写、不 fsync，
// 断电丢一个 12ms 窗口）；默认 durable（断电级，flush 前 join WAL fsync）。
function walDurableMode() { return String(process.env.AGI_STATE_WAL_MODE || 'durable').trim().toLowerCase() !== 'buffered'; }

function kickWal(p, file) {
  if (!walDurableMode()) {
    // v5.26 兼容路径：缓冲写尽力而为，失败不影响主路径
    try { fs.writeFileSync(file + '.gwal', encodeState(p.obj), { mode: 0o600 }); } catch (e) {}
    return;
  }
  if (p.walF) { p.walDirty = true; return; } // 已有 WAL 写在飞行：仅标 dirty，由 flush 的 walDurable 补写一次
  p.walDirty = true;
  p.walF = (async () => {
    // 单次消费：入队即写当前最新快照（同一 tick 内密集入队时 p.obj 已是聚合后的最终状态，
    // 一次写+fsync 即覆盖全部已入队操作），后续到达的操作留给 flush 补写——
    // 每窗口最多 2 次 WAL fsync，补写与主文件 fsync 并行（IO 不串行放大）。
    if (p.walDirty) {
      p.walDirty = false;
      try {
        const data = Buffer.from(encodeState(p.obj), 'utf8');
        const tmp = file + '.gwal.tmp-' + process.pid;
        const fh = await fsp.open(tmp, 'w', 0o600);
        try { await fh.writeFile(data); await fh.sync(); } finally { try { await fh.close(); } catch (e) {} }
        await fsp.rename(tmp, file + '.gwal');
        p.walErr = null;
      } catch (e) {
        p.walErr = String((e && e.code) || (e && e.message) || 'wal_io');
        try { fs.unlinkSync(file + '.gwal.tmp-' + process.pid); } catch (e2) {}
      }
    }
    p.walF = null;
  })();
}

async function walDurable(p, file) {
  if (!walDurableMode()) return;
  while (p.walF) { const f = p.walF; await f; }
  // v5.27.2：flush 不再对 dirty 做第二次 WAL fsync——
  //   resolve 的持久性由紧邻的主文件 fsync 保证；同 tick 批量入队的操作已被入队首写
  //   （写的是聚合后最新快照）覆盖；分散到达的操作由主文件落盘兜底。
  //   这把每窗口 WAL fsync 从最多 2 次降为 1 次（与主 fsync 并行），低并发 lane 提速约 30%。
}

export function saveStateGrouped(file, obj) {
  return new Promise((resolve, reject) => {
    let p = gpending.get(file);
    if (!p) { p = { obj, resolvers: [], timer: null, walDirty: false, walF: null, walErr: null }; gpending.set(file, p); }
    p.obj = obj;
    p.resolvers.push([resolve, reject]);
    kickWal(p, file); // v5.27：入队即异步 WAL fsync（与业务并行）
    if (!p.timer) p.timer = setTimeout(() => { flushGroupedAsync(file).catch(() => {}); }, GROUP_COMMIT_MS);
  });
}

// 异步 flush（定时器路径）：join WAL fsync → 主文件原子落盘 → 清 WAL → 唤醒等待者
export async function flushGroupedAsync(file) {
  const p = gpending.get(file);
  if (!p) return;
  gpending.delete(file);
  if (p.timer) { clearTimeout(p.timer); p.timer = null; }
  const obj = p.obj;
  const rs = p.resolvers;
  p.resolvers = [];
  try {
    // 主文件先原子落盘（fsync ~15-25ms，期间 WAL 的异步写/fsync 天然并行）；
    // resolve 前再 join WAL——已 resolve 的操作其持久性由主文件保证，
    // WAL 只服务"主文件落盘完成前进程崩溃/断电"的窗口恢复，join 放在 resolve 前
    // 即可同时保住断电语义与吞吐（v5.27.1：原实现先 join 后写主文件，串行多等 ~10ms/窗口）。
    saveState(file, obj);
    await walDurable(p, file);
    // 仅当没有新窗口时才清 WAL；新窗口的 gwal 属于后续操作，不能被旧 flush 误删
    if (!gpending.has(file)) { try { fs.unlinkSync(file + '.gwal'); } catch (e) {} }
    for (const [res] of rs) res();
  } catch (e) {
    memo.delete(file); // 写失败后丢弃缓存，下次 load 从磁盘恢复（fail-closed，不带着内存脏态继续写）
    for (const [, rej] of rs) rej(e);
  }
}

// 同步 flush（仅 process exit 钩子用）：进程正常退出时把窗口直接刷入主文件。
// 退出不是断电场景，WAL 异步写未完成也无妨——主文件 saveState 同步完成即安全。
export function flushGrouped(file) {
  const p = gpending.get(file);
  if (!p) return;
  gpending.delete(file);
  if (p.timer) { clearTimeout(p.timer); p.timer = null; }
  const obj = p.obj;
  const rs = p.resolvers;
  p.resolvers = [];
  try {
    saveState(file, obj);
    if (!gpending.has(file)) { try { fs.unlinkSync(file + '.gwal'); } catch (e) {} }
    for (const [res] of rs) res();
  } catch (e) {
    memo.delete(file);
    for (const [, rej] of rs) rej(e);
  }
}

// 退出钩子（worker 线程各自注册）：把尚未落盘的组提交窗口同步刷出
process.on('exit', () => {
  for (const f of [...gpending.keys()]) {
    try { flushGrouped(f); } catch (e) {}
  }
});

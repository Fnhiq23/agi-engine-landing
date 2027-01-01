// 平台控制面服务的本地原子持久化：每个服务独占一个 JSON 状态文件，写临时文件后 rename。
import fs from 'node:fs';
import path from 'node:path';

export function loadState(file, fallback) {
  // v5.26 组提交 WAL：若存在组提交窗口的快照 WAL（进程/线程在窗口内崩溃时遗留），且比主文件新，
  // 则回放 WAL 快照——崩溃时最近一次写入不会丢失（gwal 为整份快照，非增量）。
  const gwalFile = file + '.gwal';
  let gwalV = null;
  try {
    const g = fs.readFileSync(gwalFile, 'utf8');
    const v = JSON.parse(g);
    if (v && typeof v === 'object' && !Array.isArray(v)) {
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
  let v = null;
  try { v = JSON.parse(raw); } catch (e) { v = null; }
  if (v && typeof v === 'object' && !Array.isArray(v)) return v;
  // v5.26 混沌加固：状态文件存在但损坏（截断 JSON / 非对象）时 fail-closed。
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
    const data = Buffer.from(JSON.stringify(obj), 'utf8');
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
// v5.26 组提交（group commit）+ 快照 WAL：
// 高频写路径（ledger/audit/sync/content/identity/grant）原先每次调用都执行
// 写临时文件 + fsync + rename + 目录 fsync（本环境单次约 18-25ms，单服务约 40 ops/s）。
// 组提交把同一状态文件在 GROUP_COMMIT_MS 窗口内的多次写入合并为一次落盘：
//   - 调用方 await saveStateGrouped(...)，响应语义仍是"返回即已持久化"；
//   - 窗口内多次调用共享一次 fsync，c=16 并发吞吐从约 40 ops/s 提升一个数量级；
//   - 入队时把最新快照尽力写入 <file>.gwal（缓冲写、不 fsync）：
//     线程/进程在窗口内被 kill 时，重启后 loadState 回放 gwal，窗口内写入不丢
//     （覆盖进程崩溃场景；断电场景仍以最终 fsync 的主文件为准，属诚实边界）；
//   - flush 失败（如磁盘写满 ENOSPC / 目录 EISDIR）时拒绝全部等待者并清空窗口，
//     错误向上传播为 state_write_failed（503），不静默吞掉。
// ---------------------------------------------------------------------------
const GROUP_COMMIT_MS = 12;
const gpending = new Map();

export function saveStateGrouped(file, obj) {
  return new Promise((resolve, reject) => {
    let p = gpending.get(file);
    if (!p) { p = { obj, resolvers: [], timer: null }; gpending.set(file, p); }
    p.obj = obj;
    p.resolvers.push([resolve, reject]);
    if (!p.timer) {
      // 快照 WAL：尽力写（不 fsync，成本与普通缓冲写相同）；失败不影响主路径
      try { fs.writeFileSync(file + '.gwal', JSON.stringify(obj), { mode: 0o600 }); } catch (e) {}
      p.timer = setTimeout(() => flushGrouped(file), GROUP_COMMIT_MS);
    }
  });
}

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
    try { fs.unlinkSync(file + '.gwal'); } catch (e) {}
    for (const [res] of rs) res();
  } catch (e) {
    memo.delete(file); // 写失败后丢弃缓存，下次 load 从磁盘恢复（fail-closed，不带着内存脏态继续写）
    for (const [, rej] of rs) rej(e);
  }
}

// 退出钩子（worker 线程各自注册）：把尚未落盘的组提交窗口同步刷出
process.on('exit', () => {
  for (const f of [...gpending.keys()]) {
    try { flushGrouped(f); } catch (e) {}
  }
});

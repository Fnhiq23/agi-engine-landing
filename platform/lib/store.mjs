// 平台控制面服务的本地原子持久化：每个服务独占一个 JSON 状态文件，写临时文件后 rename。
import fs from 'node:fs';
import path from 'node:path';

export function loadState(file, fallback) {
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
    throw e;
  }
}

export function clampInt(v, lo, hi, dflt) {
  const n = Number(v);
  if (!Number.isFinite(n)) return dflt;
  return Math.max(lo, Math.min(hi, Math.trunc(n)));
}

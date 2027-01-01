// 平台控制面服务的本地原子持久化：每个服务独占一个 JSON 状态文件，写临时文件后 rename。
import fs from 'node:fs';
import path from 'node:path';

export function loadState(file, fallback) {
  try {
    const raw = fs.readFileSync(file, 'utf8');
    const v = JSON.parse(raw);
    if (v && typeof v === 'object') return v;
  } catch (e) {}
  return typeof fallback === 'function' ? fallback() : fallback;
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

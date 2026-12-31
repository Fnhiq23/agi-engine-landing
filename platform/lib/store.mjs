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
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = file + '.tmp-' + process.pid + '-' + Math.random().toString(36).slice(2, 8);
  fs.writeFileSync(tmp, JSON.stringify(obj), { mode: 0o600 });
  fs.renameSync(tmp, file);
}

export function clampInt(v, lo, hi, dflt) {
  const n = Number(v);
  if (!Number.isFinite(n)) return dflt;
  return Math.max(lo, Math.min(hi, Math.trunc(n)));
}

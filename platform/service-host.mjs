// 控制面服务宿主：9 个服务各自运行在独立 worker_threads 中（独立 V8 isolate），
// 网关只通过消息 RPC 调用；单服务崩溃/超时不影响其它服务。
import { Worker } from 'node:worker_threads';
import path from 'node:path';
import fs from 'node:fs';
import crypto from 'node:crypto';

export const SERVICE_NAMES = ['identity', 'grant', 'sync', 'content', 'agent', 'ledger', 'audit', 'observability', 'gateway'];

// v5.27 状态文件静态加密：密钥解析顺序
//   1) AGI_STATE_ENC_KEY（64 位 hex，热注入，推荐云部署用——密钥与数据盘分离）
//   2) AGI_STATE_ENC_KEY_FILE 指向的 0600 文件
//   3) <dataDir>/state-enc.key（0600，缺失时自动生成）
// 解析失败（文件存在但无效 / 无写权限）时返回 ''：明文模式并给出警告，不阻塞启动。
function resolveStateEncKeyHex(dataDir) {
  // v5.27 运维开关：AGI_STATE_ENC=0 显式禁用静态加密（明文落盘）
  if (String(process.env.AGI_STATE_ENC || '').trim() === '0') return '';
  const envHex = String(process.env.AGI_STATE_ENC_KEY || '').trim();
  if (/^[0-9a-fA-F]{64}$/.test(envHex)) return envHex;
  let kf = String(process.env.AGI_STATE_ENC_KEY_FILE || '').trim();
  if (!kf) {
    try { fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 }); } catch (e) {}
    kf = path.join(dataDir, 'state-enc.key');
  }
  try {
    const raw = fs.readFileSync(kf, 'utf8').trim();
    if (/^[0-9a-fA-F]{64}$/.test(raw)) return raw;
    console.warn('[service-host] state-enc key 文件无效，状态文件将以明文落盘:', kf);
    return '';
  } catch (e) {
    if (e && e.code === 'ENOENT') {
      try {
        const hex = crypto.randomBytes(32).toString('hex');
        const tmp = kf + '.tmp-' + crypto.randomBytes(4).toString('hex');
        fs.writeFileSync(tmp, hex + '\n', { mode: 0o600 });
        try { fs.chmodSync(tmp, 0o600); } catch (e2) {}
        fs.renameSync(tmp, kf);
        return hex;
      } catch (e2) {
        console.warn('[service-host] state-enc key 生成失败，状态文件将以明文落盘:', String(e2 && e2.message || e2));
        return '';
      }
    }
    console.warn('[service-host] state-enc key 读取失败，状态文件将以明文落盘:', String(e && e.message || e));
    return '';
  }
}

class SvcProc {
  constructor(name, dataDir, rootDir, stateEncKeyHex) {
    this.name = name;
    this.dataDir = dataDir;
    this.rootDir = rootDir;
    this.stateEncKeyHex = stateEncKeyHex || '';
    this.worker = null;
    this.ready = null;
    this.pending = new Map();
    this.nextId = 1;
    this.restarts = 0;
    this.startedOnce = false;
    this.calls = 0;
    this.errors = 0;
    this.lastLatencyMs = 0;
    this.stopping = false;
  }
  spawn() {
    if (this.worker) return this.ready;
    this.stopping = false;
    const moduleUrl = new URL(`./services/${this.name}.mjs`, import.meta.url).href;
    const dataPath = path.join(this.dataDir, this.name + '.json');
    const w = new Worker(new URL('./service-worker.mjs', import.meta.url), {
      workerData: { name: this.name, moduleUrl, dataPath, rootDir: this.rootDir, stateEncKey: this.stateEncKeyHex || '' },
    });
    this.worker = w;
    this.ready = new Promise((resolve) => {
      let settled = false;
      const finishReady = (ok) => { if (settled) return; settled = true; clearTimeout(timer); resolve(ok); };
      const timer = setTimeout(() => {
        finishReady(false);
        if (this.worker === w) this._fail(new Error('ready_timeout'));
      }, 4000);
      w.on('message', (m) => {
        if (m && m.type === 'ready') { finishReady(true); return; }
        this._onMessage(m);
      });
      w.on('error', () => {
        finishReady(false);
        if (this.worker === w) this._fail(new Error('worker_error'));
      });
      w.on('exit', (code) => {
        if (this.worker !== w) return;
        finishReady(false);
        if (this.stopping) { this.worker = null; this.ready = null; return; }
        // v5.26：无论退出码为何都视为失效；原先只处理非 0 退出，worker 以 0 意外退出会留下死句柄，
        // 后续所有调用 postMessage 到已退出线程而一直超时。
        this._fail(new Error('exit_' + code));
      });
    });
    return this.ready;
  }
  _onMessage(m) {
    if (!m || m.type === 'ready' || m.id == null) return;
    const p = this.pending.get(m.id);
    if (!p) return;
    this.pending.delete(m.id);
    clearTimeout(p.timer);
    this.lastLatencyMs = Date.now() - p.t0;
    if (m.ok) p.resolve(m.result);
    else { this.errors++; p.resolve({ ok: false, error: m.error || 'service_error' }); }
  }
  _fail(err) {
    const w = this.worker;
    this.worker = null; this.ready = null;
    for (const [, p] of this.pending) { clearTimeout(p.timer); p.resolve({ ok: false, error: 'service_crashed' }); }
    this.pending.clear();
    try { w && w.terminate(); } catch (e) {}
  }
  async call(action, body, query, timeoutMs = 9000) {
    if (this.stopping) return { ok: false, error: 'service_unavailable' };
    const ensure = async () => {
      if (!this.worker) {
        this.spawn();
        const ok = await this.ready;
        if (!ok) return false;
        // v5.26：首次启动不计入 restarts（原先首启即显示 restarts=1）
        if (this.startedOnce) this.restarts++;
        this.startedOnce = true;
        return true;
      }
      const ok = await this.ready;
      if (ok && this.worker) return true;
      // 就绪超时或等待期间线程已失效：清理后重建一次
      if (this.worker) this._fail(new Error('not_ready'));
      this.spawn();
      const ok2 = await this.ready;
      if (!ok2) return false;
      if (this.startedOnce) this.restarts++;
      this.startedOnce = true;
      return true;
    };
    if (!(await ensure())) return { ok: false, error: 'service_unavailable' };
    this.calls++;
    const id = this.nextId++;
    return new Promise((resolve) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        this.errors++;
        resolve({ ok: false, error: 'service_timeout', action });
      }, timeoutMs);
      this.pending.set(id, { resolve, timer, t0: Date.now() });
      try { this.worker.postMessage({ id, action, body: body || {}, query: query || {} }); }
      catch (e) { clearTimeout(timer); this.pending.delete(id); resolve({ ok: false, error: 'post_failed' }); }
    });
  }
  status() {
    return { name: this.name, up: !!this.worker, restarts: this.restarts, calls: this.calls,
      errors: this.errors, lastLatencyMs: this.lastLatencyMs };
  }
  stop() { this.stopping = true; const w = this.worker; this.worker = null; this.ready = null; try { w && w.terminate(); } catch (e) {} }
}

export class ControlPlane {
  constructor({ dataDir, rootDir }) {
    this.dataDir = dataDir;
    this.rootDir = rootDir;
    // v5.27：静态加密密钥在本实例构造时解析一次，所有 worker 共享
    this.stateEncKeyHex = resolveStateEncKeyHex(dataDir);
    this.stateEncryption = this.stateEncKeyHex
      ? { enabled: true, alg: 'AES-256-GCM', keyFile: String(process.env.AGI_STATE_ENC_KEY_FILE || '') || path.join(dataDir, 'state-enc.key') }
      : { enabled: false };
    this.procs = new Map();
    for (const n of SERVICE_NAMES) this.procs.set(n, new SvcProc(n, dataDir, rootDir, this.stateEncKeyHex));
  }
  async call(service, action, body = {}, query = {}, timeoutMs) {
    const p = this.procs.get(service);
    if (!p) return { ok: false, error: 'unknown_service', service };
    return p.call(action || 'health', body, query, timeoutMs);
  }
  statuses() { return Array.from(this.procs.values()).map((p) => p.status()); }
  stop() { for (const p of this.procs.values()) p.stop(); }
}

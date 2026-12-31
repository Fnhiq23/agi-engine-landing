// 控制面服务宿主：9 个服务各自运行在独立 worker_threads 中（独立 V8 isolate），
// 网关只通过消息 RPC 调用；单服务崩溃/超时不影响其它服务。
import { Worker } from 'node:worker_threads';
import path from 'node:path';

export const SERVICE_NAMES = ['identity', 'grant', 'sync', 'content', 'agent', 'ledger', 'audit', 'observability', 'gateway'];

class SvcProc {
  constructor(name, dataDir, rootDir) {
    this.name = name;
    this.dataDir = dataDir;
    this.rootDir = rootDir;
    this.worker = null;
    this.ready = null;
    this.pending = new Map();
    this.nextId = 1;
    this.restarts = 0;
    this.startedOnce = false;
    this.calls = 0;
    this.errors = 0;
    this.lastLatencyMs = 0;
  }
  spawn() {
    if (this.worker) return this.ready;
    const moduleUrl = new URL(`./services/${this.name}.mjs`, import.meta.url).href;
    const dataPath = path.join(this.dataDir, this.name + '.json');
    this.worker = new Worker(new URL('./service-worker.mjs', import.meta.url), {
      workerData: { name: this.name, moduleUrl, dataPath, rootDir: this.rootDir },
    });
    this.ready = new Promise((resolve) => {
      const onMsg = (m) => { if (m && m.type === 'ready') { this.worker.off('message', onMsg); resolve(true); } };
      this.worker.on('message', onMsg);
      setTimeout(() => resolve(false), 4000);
      this.worker.on('message', (m) => this._onMessage(m));
      this.worker.on('error', (e) => this._fail(e));
      this.worker.on('exit', (code) => { if (code !== 0) this._fail(new Error('exit_' + code)); });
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
    if (this.worker) await this.ready;
    if (!this.worker) {
      this.spawn();
      const ok = await this.ready;
      if (!ok) return { ok: false, error: 'service_unavailable' };
      this.restarts++;
    }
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
  stop() { try { this.worker && this.worker.terminate(); } catch (e) {} this.worker = null; }
}

export class ControlPlane {
  constructor({ dataDir, rootDir }) {
    this.dataDir = dataDir;
    this.rootDir = rootDir;
    this.procs = new Map();
    for (const n of SERVICE_NAMES) this.procs.set(n, new SvcProc(n, dataDir, rootDir));
  }
  async call(service, action, body = {}, query = {}, timeoutMs) {
    const p = this.procs.get(service);
    if (!p) return { ok: false, error: 'unknown_service', service };
    return p.call(action || 'health', body, query, timeoutMs);
  }
  statuses() { return Array.from(this.procs.values()).map((p) => p.status()); }
  stop() { for (const p of this.procs.values()) p.stop(); }
}

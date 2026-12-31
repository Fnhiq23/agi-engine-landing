// Agent WASM 沙箱：仅接受无导入（零宿主能力）模块，在隔离 worker 中限时执行。
// 诚实边界：不提供指令级 fuel 计量，靠 worker 超时终止；不保证防御 CPU 侧信道。
import { Worker } from 'node:worker_threads';
import { fileURLToPath } from 'node:url';

const WORKER_URL = new URL('../wasm-worker.mjs', import.meta.url);
const MAX_BYTES = 256 * 1024;

export function inspectWasm(b64) {
  const s = String(b64 || '').trim();
  if (!s || !/^[A-Za-z0-9+/=\s]+$/.test(s)) return { ok: false, error: 'bad_base64' };
  let bytes;
  try { bytes = Buffer.from(s, 'base64'); } catch (e) { return { ok: false, error: 'bad_base64' }; }
  if (!bytes.length) return { ok: false, error: 'empty_module' };
  if (bytes.length > MAX_BYTES) return { ok: false, error: 'module_too_large', bytes: bytes.length, max: MAX_BYTES };
  if (!WebAssembly.validate(bytes)) return { ok: false, error: 'invalid_wasm', bytes: bytes.length };
  let mod;
  try { mod = new WebAssembly.Module(bytes); } catch (e) { return { ok: false, error: 'compile_failed' }; }
  const imports = WebAssembly.Module.imports(mod).map((x) => ({ module: x.module, name: x.name, kind: x.kind }));
  const exports = WebAssembly.Module.exports(mod).map((x) => ({ name: x.name, kind: x.kind }));
  if (imports.length) {
    return { ok: false, error: 'imports_denied', imports, exports, bytes: bytes.length,
      note: '沙箱拒绝任何宿主导入（无文件/网络/时钟/环境能力）' };
  }
  return { ok: true, bytes: bytes.length, imports, exports };
}

export function runWasm(b64, input = 0, timeoutMs = 400) {
  const ins = inspectWasm(b64);
  if (!ins.ok) return Promise.resolve(ins);
  const bytes = Buffer.from(String(b64).trim(), 'base64');
  const ms = Math.max(20, Math.min(2000, Number(timeoutMs) || 400));
  return new Promise((resolve) => {
    let done = false;
    let w;
    const finish = (r) => { if (done) return; done = true; try { w && w.terminate(); } catch (e) {} resolve(r); };
    try {
      w = new Worker(WORKER_URL, {
        workerData: { bytes: Array.from(bytes), input: Number(input) || 0 },
        resourceLimits: { maxOldGenerationSizeMb: 48, maxYoungGenerationSizeMb: 16, stackSizeMb: 2 },
      });
    } catch (e) { return resolve({ ok: false, error: 'worker_spawn_failed' }); }
    const timer = setTimeout(() => finish({ ok: false, error: 'timeout', timeoutMs: ms,
      note: '执行超过时限，worker 已强制终止（防死循环）' }), ms);
    w.on('message', (msg) => {
      clearTimeout(timer);
      if (msg && msg.ok) finish({ ok: true, result: msg.result, exports: ins.exports, elapsedMs: msg.elapsedMs });
      else finish({ ok: false, error: (msg && msg.error) || 'run_failed' });
    });
    w.on('error', () => { clearTimeout(timer); finish({ ok: false, error: 'worker_error' }); });
    w.on('exit', (code) => { if (!done) { clearTimeout(timer); finish({ ok: false, error: 'worker_exit_' + code }); } });
  });
}

// 生成一个最小合法示例模块：(module (func (export "run") (param i32) (result i32) local.get 0 i32.const 1 i32.add))
export function sampleWasmBase64() {
  const b = [
    0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00, // magic + version
    0x01, 0x06, 0x01, 0x60, 0x01, 0x7f, 0x01, 0x7f, // type: (i32)->i32
    0x03, 0x02, 0x01, 0x00,                         // func 0
    0x07, 0x07, 0x01, 0x03, 0x72, 0x75, 0x6e, 0x00, 0x00, // export "run" func 0
    0x0a, 0x09, 0x01, 0x07, 0x00, 0x20, 0x00, 0x41, 0x01, 0x6a, 0x0b, // code: local.get 0; i32.const 1; i32.add; end
  ];
  return Buffer.from(b).toString('base64');
}

// 生成带导入的非法示例（验证 sandbox 拒绝宿主能力）：(module (import "env" "x" (func)) ...)
export function importedWasmBase64() {
  const b = [
    0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00,
    0x01, 0x04, 0x01, 0x60, 0x00, 0x00,
    0x02, 0x09, 0x01, 0x03, 0x65, 0x6e, 0x76, 0x01, 0x78, 0x00, 0x00,
  ];
  return Buffer.from(b).toString('base64');
}

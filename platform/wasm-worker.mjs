import { parentPort, workerData } from 'node:worker_threads';

try {
  const bytes = Uint8Array.from(workerData.bytes || []);
  const mod = new WebAssembly.Module(bytes);
  const inst = new WebAssembly.Instance(mod, {});
  const ex = inst.exports || {};
  const fn = typeof ex.run === 'function' ? ex.run : (typeof ex.main === 'function' ? ex.main : null);
  if (!fn) { parentPort.postMessage({ ok: false, error: 'no_run_export' }); }
  else {
    const t0 = performance.now();
    const out = fn(Number(workerData.input) || 0);
    const elapsedMs = Math.round((performance.now() - t0) * 1000) / 1000;
    let result = out;
    if (typeof out === 'bigint') result = out.toString();
    parentPort.postMessage({ ok: true, result, elapsedMs });
  }
} catch (e) {
  parentPort.postMessage({ ok: false, error: (e && e.message) || 'run_failed' });
}

// 控制面服务 5/9 · agent：WASM 零导入沙箱（isolated worker + 超时终止）+ MCP 工具面元数据。
import path from 'node:path';
import { loadStateCached, saveStateGrouped } from '../lib/store.mjs';
import { inspectWasm, runWasm, sampleWasmBase64, importedWasmBase64 } from '../lib/wasm.mjs';

export const meta = { name: 'agent', version: '1.0.0', description: 'WASM 沙箱（无导入/限时）+ MCP 工具元数据' };

function sf(dp) { return path.join(path.dirname(dp), 'agent.json'); }
function load(dp) { return loadStateCached(sf(dp), { runs: 0, denied: 0, lastAt: '' }); }

export async function handle({ action, body = {}, dataPath: dp }) {
  const st = load(dp);
  if (action === 'health') {
    return { ok: true, service: 'agent', wasmSandbox: true, importsAllowed: false, timeoutMs: 400,
      mcp: true, runs: st.runs || 0, denied: st.denied || 0 };
  }
  if (action === 'wasm-inspect') {
    return Object.assign({ ok: true }, inspectWasm(body.wasm));
  }
  if (action === 'wasm-sample') {
    return { ok: true, runnable: sampleWasmBase64(), withImports: importedWasmBase64() };
  }
  if (action === 'wasm-run') {
    const r = await runWasm(body.wasm, body.input == null ? 0 : body.input, body.timeoutMs);
    if (r.ok) st.runs = (st.runs || 0) + 1; else if (r.error === 'imports_denied' || r.error === 'invalid_wasm') st.denied = (st.denied || 0) + 1;
    st.lastAt = new Date().toISOString();
    await saveStateGrouped(sf(dp), st);
    return Object.assign({ ok: true, sandbox: { importsAllowed: false, isolatedWorker: true, timeoutMs: 400 }, result: r },
      r.ok ? {} : { });
  }
  if (action === 'tools') {
    return { ok: true, mcp: { protocol: '2024-11-05', transport: ['stdio', 'http-jsonrpc'],
      tools: ['platform_health', 'services_list', 'content_analyze', 'crdt_merge', 'slo_status', 'build_attestation'],
      config: { command: 'node', args: ['platform/mcp-server.mjs'], env: { AGI_PLATFORM_URL: 'http://127.0.0.1:3000' } } } };
  }
  return { ok: false, error: 'unknown_action', action };
}

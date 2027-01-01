// 控制面服务 8/9 · observability：SLO 计算/轨迹摘要（指标采集在网关主进程，服务层负责预算判定）。
import path from 'node:path';
import { loadStateCached, saveStateGrouped } from '../lib/store.mjs';

export const meta = { name: 'observability', version: '1.0.0', description: 'SLO/错误预算/轨迹摘要（Prometheus /metrics 由网关暴露）' };
export const SLO_DEFS = [
  { id: 'availability', target: 0.995, window: '最近 2000 请求', unit: 'ratio' },
  { id: 'latency-p95-ms', target: 800, window: '最近 2000 请求', unit: 'ms' },
];

function sf(dp) { return path.join(path.dirname(dp), 'observability.json'); }
function load(dp) { return loadStateCached(sf(dp), { evaluated: 0, lastEval: '' }); }

export function computeSlo(samples) {
  const arr = Array.isArray(samples) ? samples : [];
  const n = arr.length;
  if (!n) return { samples: 0, availability: 1, p95ms: 0, errorRate: 0, slo: [] };
  const ok = arr.filter((s) => s.status < 500).length;
  const availability = ok / n;
  const sorted = arr.map((s) => Number(s.ms) || 0).sort((a, b) => a - b);
  const p95 = sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.95))];
  const latencyOk = sorted.filter((ms) => ms <= 800).length / n;
  const slo = [
    { id: 'availability', target: 0.995, actual: Math.round(availability * 1000000) / 1000000,
      ok: availability >= 0.995, budgetRemaining: Math.max(0, Math.round((availability - 0.995) / 0.005 * 1000) / 10) },
    { id: 'latency-p95-ms', target: 800, actual: p95, ok: p95 <= 800,
      budgetRemaining: Math.max(0, Math.round((1 - (1 - latencyOk) / 0.005) * 1000) / 10) },
  ];
  return { samples: n, availability: Math.round(availability * 1000000) / 1000000, p95ms: p95,
    errorRate: Math.round((1 - availability) * 1000000) / 1000000, slo };
}

export async function handle({ action, body = {}, query = {}, dataPath: dp }) {
  const st = load(dp);
  if (action === 'health') return { ok: true, service: 'observability', evaluated: st.evaluated || 0, metricsEndpoint: '/metrics',
    otel: 'json-trace-ring', slo: SLO_DEFS };
  if (action === 'slo') {
    const r = computeSlo(body.samples || []);
    st.evaluated = (st.evaluated || 0) + 1;
    st.lastEval = new Date().toISOString();
    await saveStateGrouped(sf(dp), st);
    return Object.assign({ ok: true, evaluatedAt: st.lastEval, definitions: SLO_DEFS,
      metrics: body.metricsSummary || null, note: '窗口为本进程内存最近请求；重启归零，非持久化 TSDB' }, r);
  }
  if (action === 'traces') {
    return { ok: true, traces: (body.samples || []).slice(-50).reverse(),
      count: (body.samples || []).length, note: '轻量 JSON trace 环（内存），不是完整 OTel 后端' };
  }
  return { ok: false, error: 'unknown_action', action };
}

// 轻量指标：进程内计数/延迟环（最近 2000 条），输出 Prometheus 文本格式。
const MAX_SAMPLES = 2000;

export class Metrics {
  constructor() { this.counters = new Map(); this.samples = []; this.started = Date.now(); }
  recordHttp(method, route, status, ms) {
    // v5.25：路由标签归一化，避免任意 404 路径/动态段打爆 counters 与 Prometheus 标签基数
    route = normalizeRoute(route);
    if (this.counters.size >= 4096) this.counters.set('c|metrics_route_overflow', (this.counters.get('c|metrics_route_overflow') || 0) + 1);
    else {
      const key = method + '|' + route + '|' + status;
      this.counters.set(key, (this.counters.get(key) || 0) + 1);
    }
    this.samples.push({ ms: Math.round(ms * 100) / 100, status: Number(status) || 0, route, method, at: Date.now() });
    if (this.samples.length > MAX_SAMPLES) this.samples.splice(0, this.samples.length - MAX_SAMPLES);
  }
  inc(name, n = 1) { this.counters.set('c|' + name, (this.counters.get('c|' + name) || 0) + n); }
  summary() {
    const routes = {};
    for (const s of this.samples) {
      const r = routes[s.route] || (routes[s.route] = { count: 0, errors: 0, totalMs: 0, maxMs: 0 });
      r.count++; if (s.status >= 500) r.errors++; r.totalMs += s.ms; r.maxMs = Math.max(r.maxMs, s.ms);
    }
    return { samples: this.samples.length, uptimeSec: Math.floor((Date.now() - this.started) / 1000), routes };
  }
  prometheus() {
    const lines = [];
    lines.push('# HELP agi_http_requests_total Total HTTP requests by method, route and status.');
    lines.push('# TYPE agi_http_requests_total counter');
    for (const [k, v] of this.counters) {
      if (k.startsWith('c|')) continue;
      const [method, route, status] = k.split('|');
      lines.push(`agi_http_requests_total{method="${esc(method)}",route="${esc(route)}",status="${esc(status)}"} ${v}`);
    }
    lines.push('# HELP agi_http_request_duration_ms HTTP request duration in milliseconds (recent window).');
    lines.push('# TYPE agi_http_request_duration_ms histogram');
    const buckets = [10, 50, 100, 250, 500, 1000, 3000];
    const times = this.samples.map((s) => s.ms);
    for (const b of buckets) {
      const c = times.filter((t) => t <= b).length;
      lines.push(`agi_http_request_duration_ms_bucket{le="${b}"} ${c}`);
    }
    lines.push(`agi_http_request_duration_ms_bucket{le="+Inf"} ${times.length}`);
    lines.push(`agi_http_request_duration_ms_count ${times.length}`);
    lines.push(`agi_http_request_duration_ms_sum ${Math.round(times.reduce((a, b) => a + b, 0))}`);
    lines.push('# HELP agi_process_uptime_seconds Process uptime in seconds.');
    lines.push('# TYPE agi_process_uptime_seconds gauge');
    lines.push(`agi_process_uptime_seconds ${Math.floor((Date.now() - this.started) / 1000)}`);
    lines.push('# HELP agi_http_requests_window_current Requests in current rolling window.');
    lines.push('# TYPE agi_http_requests_window_current gauge');
    lines.push(`agi_http_requests_window_current ${this.samples.length}`);
    return lines.join('\n') + '\n';
  }
}
function normalizeRoute(route) {
  let r = String(route == null ? '' : route).split('?')[0];
  if (!r) return '/unknown';
  if (!r.startsWith('/api/')) return '/static';
  r = r.replace(/[^A-Za-z0-9_\/.-]/g, '_');
  const segs = r.split('/').filter(Boolean);
  // 保留 /api/<ns> 与最多两级动作，其余折叠
  if (segs.length > 4) r = '/' + segs.slice(0, 4).join('/');
  return r.slice(0, 96);
}
function esc(s) { return String(s == null ? '' : s).replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, ' '); }

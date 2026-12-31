// MCP 工具面（stdio 与 HTTP JSON-RPC 共用定义）：只暴露只读/无副作用或显式请求的工具。
export const MCP_TOOLS = [
  { name: 'platform_health', description: '聚合查询 9 个控制面服务健康状态与策略摘要',
    inputSchema: { type: 'object', properties: {} } },
  { name: 'services_list', description: '列出控制面 9 个服务及其职责',
    inputSchema: { type: 'object', properties: {} } },
  { name: 'content_analyze', description: '对文本/媒体做确定性内容管线分析（人格权/风险/AI 标识/多模态校验），不落库',
    inputSchema: { type: 'object', properties: {
      text: { type: 'string', description: '待分析文本' },
      targetPerson: { type: 'string', description: '可选：涉及的真实人物标识' },
      media: { type: 'array', items: { type: 'object' }, description: '可选：媒体元数据数组' },
    }, required: ['text'] } },
  { name: 'crdt_merge', description: '合并多个 LWW-Element-Map CRDT 文档（HLC + 墓碑，确定性）',
    inputSchema: { type: 'object', properties: { docs: { type: 'array', items: { type: 'object' } } }, required: ['docs'] } },
  { name: 'slo_status', description: '查询当前进程 SLO（可用性/延迟 p95）与错误预算',
    inputSchema: { type: 'object', properties: {} } },
  { name: 'build_attestation', description: '获取签名构建清单（Ed25519 JWS + 工件 SHA-256）',
    inputSchema: { type: 'object', properties: {} } },
];

export async function callMcpTool(name, args, call) {
  const a = args && typeof args === 'object' ? args : {};
  if (name === 'platform_health') {
    const names = ['identity', 'grant', 'sync', 'content', 'agent', 'ledger', 'audit', 'observability', 'gateway'];
    const out = {};
    for (const n of names) out[n] = await call(n, 'health', {});
    return out;
  }
  if (name === 'services_list') return await call('gateway', 'services', {});
  if (name === 'content_analyze') return await call('content', 'analyze', { text: String(a.text || ''), targetPerson: a.targetPerson, media: a.media });
  if (name === 'crdt_merge') return await call('sync', 'crdt-merge', { docs: a.docs });
  if (name === 'slo_status') return await call('observability', 'slo', {});
  if (name === 'build_attestation') return await call('gateway', 'attestation', {});
  throw new Error('unknown_tool:' + name);
}

export function jsonRpcOk(id, result) { return { jsonrpc: '2.0', id, result }; }
export function jsonRpcErr(id, code, message) { return { jsonrpc: '2.0', id, error: { code, message } }; }

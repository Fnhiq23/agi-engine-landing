// 控制面服务 9/9 · gateway：服务注册表、构建签名清单与 SBOM。
import { buildAttestation, generateSbom, sbomDigest } from '../lib/build.mjs';

export const meta = { name: 'gateway', version: '1.0.0', description: '控制面网关：服务注册表/构建签名/SBOM' };
export const SERVICE_ROSTER = [
  { name: 'identity', role: '设备 DID 与 Ed25519 会话令牌' },
  { name: 'grant', role: '能力令牌签发/校验/吊销' },
  { name: 'sync', role: '密文块中继与 CRDT 合并' },
  { name: 'content', role: '内容管线：人格权/AI 标识/多模态/人工闸门' },
  { name: 'agent', role: 'WASM 零导入沙箱与 MCP 工具面' },
  { name: 'ledger', role: '演示型用量账本（非资金）' },
  { name: 'audit', role: '只追加审计链与 Merkle 根' },
  { name: 'observability', role: 'SLO/错误预算/Prometheus 指标' },
  { name: 'gateway', role: '注册表/构建签名/SBOM' },
];

export async function handle({ action, body = {}, dataPath: dp, rootDir }) {
  if (action === 'health') return { ok: true, service: 'gateway', services: SERVICE_ROSTER.length, buildSigning: true, sbom: true };
  if (action === 'services') {
    return { ok: true, services: SERVICE_ROSTER, count: SERVICE_ROSTER.length,
      architecture: '9 个独立 worker 线程服务（各自 V8 isolate 与独立状态文件），由网关按 /api/cp/<service>/<action> 路由；同一 Node 进程托管',
      note: '服务化拆分已落地为进程内 worker 隔离；未部署为 9 台独立主机/集群' };
  }
  if (action === 'attestation' || action === 'build-attestation') {
    return buildAttestation(rootDir, dp);
  }
  if (action === 'sbom') {
    const sbom = generateSbom(rootDir);
    return { ok: true, digest: sbomDigest(sbom), sbom,
      note: 'CycloneDX 1.5 组件清单；无漏洞扫描结论' };
  }
  return { ok: false, error: 'unknown_action', action };
}

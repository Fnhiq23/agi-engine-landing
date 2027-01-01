// 构建可验证性：签名构建清单（Ed25519）+ 最小 CycloneDX SBOM（从 Cargo.lock/运行时 lock 提取）。
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { loadOrCreateKey, signJws, exportPub } from './crypto.mjs';
import { SLO_DEFS } from '../services/observability.mjs';

function sha256File(f) {
  const h = crypto.createHash('sha256');
  const fd = fs.openSync(f, 'r');
  const buf = Buffer.alloc(65536);
  let n, total = 0;
  try {
    while ((n = fs.readSync(fd, buf, 0, buf.length, null)) > 0) { h.update(buf.subarray(0, n)); total += n; }
  } finally { fs.closeSync(fd); }
  return { sha256: h.digest('hex'), bytes: total };
}

function walk(dir, out, exts) {
  let names = [];
  try { names = fs.readdirSync(dir, { withFileTypes: true }); } catch (e) { return; }
  for (const d of names) {
    if (d.name === 'node_modules' || d.name.startsWith('.')) continue;
    const p = path.join(dir, d.name);
    if (d.isDirectory()) walk(p, out, exts);
    else if (!exts || exts.some((e) => d.name.endsWith(e))) out.push(p);
  }
}

export function buildAttestation(rootDir, dataPath) {
  const artifacts = [];
  const add = (rel) => {
    const abs = path.join(rootDir, rel);
    try {
      const st = fs.statSync(abs);
      if (!st.isFile()) return;
      const { sha256, bytes } = sha256File(abs);
      artifacts.push({ path: rel, bytes, sha256 });
    } catch (e) {}
  };
  add('app.html');
  const platFiles = [];
  walk(path.join(rootDir, 'platform'), platFiles, ['.mjs', '.js']);
  for (const f of platFiles) add(path.relative(rootDir, f));
  add('rust-core/Cargo.lock');
  add('rust-core/src/lib.rs');
  const bin = path.join(rootDir, 'rust-core', 'target', 'release', 'agi-core');
  if (fs.existsSync(bin)) add('rust-core/target/release/agi-core');
  artifacts.sort((a, b) => a.path.localeCompare(b.path));
  const root = crypto.createHash('sha256').update(artifacts.map((a) => a.path + ':' + a.sha256).join('\n')).digest('hex');
  let version = '';
  try {
    const txt = fs.readFileSync(path.join(rootDir, 'app.html'), 'utf8');
    const m = txt.match(/rust-core-v([0-9a-z.\-]+)/);
    if (m) version = m[1];
  } catch (e) {}
  const manifest = {
    schema: 'agi-build-manifest/1',
    version: version || 'unknown',
    generatedAt: new Date().toISOString(),
    artifactCount: artifacts.length,
    rootHash: root,
    artifacts,
    slo: SLO_DEFS,
  };
  const key = loadOrCreateKey(path.join(path.dirname(dataPath), 'build-key.pem'));
  const signature = signJws(key, manifest);
  return { ok: true, manifest, signature, publicKey: exportPub(key),
    verifyHint: '用 publicKey 对 signature 的 header.payload 做 Ed25519 验签，并比对 artifacts sha256',
    note: '签名覆盖当前公开源码与二进制哈希；构建密钥保存在服务端数据目录，未接入外部 KMS/透明日志' };
}

export function generateSbom(rootDir) {
  const components = [];
  const seen = new Set();
  const add = (c) => {
    const k = c.name + '@' + c.version;
    if (seen.has(k)) return;
    seen.add(k); components.push(c);
  };
  // 平台自身服务
  const svcDir = path.join(rootDir, 'platform', 'services');
  try {
    for (const f of fs.readdirSync(svcDir).filter((x) => x.endsWith('.mjs'))) {
      const name = f.replace(/\.mjs$/, '');
      add({ type: 'application', name: 'agi-platform-' + name, version: '1.0.0', purl: 'pkg:npm/agi-platform-' + name + '@1.0.0',
        properties: [{ name: 'agi:role', value: 'control-plane-service' }] });
    }
  } catch (e) {}
  // Rust 依赖（Cargo.lock）
  try {
    const lock = fs.readFileSync(path.join(rootDir, 'rust-core', 'Cargo.lock'), 'utf8');
    const re = /\[\[package\]\]\s*\nname = "([^"]+)"\s*\nversion = "([^"]+)"/g;
    let m;
    while ((m = re.exec(lock))) {
      add({ type: 'library', name: m[1], version: m[2], purl: 'pkg:cargo/' + m[1] + '@' + m[2],
        properties: [{ name: 'agi:ecosystem', value: 'cargo' }] });
    }
  } catch (e) {}
  // Node 运行时依赖（package-lock v3 packages）
  try {
    const pl = JSON.parse(fs.readFileSync(path.join(rootDir, '.publish-runtime', 'package-lock.json'), 'utf8'));
    for (const [p, meta] of Object.entries(pl.packages || {})) {
      if (!p.startsWith('node_modules/')) continue;
      const name = p.slice('node_modules/'.length);
      if (!meta || !meta.version) continue;
      add({ type: 'library', name, version: meta.version, purl: 'pkg:npm/' + name.replace(/\//g, '%2F') + '@' + meta.version,
        properties: [{ name: 'agi:ecosystem', value: 'npm' }] });
    }
  } catch (e) {}
  components.sort((a, b) => (a.name + a.version).localeCompare(b.name + b.version));
  // v5.25：版本号从 app.html 的版本标记动态读取，避免 SBOM 版本与发布物漂移（原硬编码 v5.18）
  let selfVersion = 'v0.0.0-unknown';
  try {
    const html = fs.readFileSync(path.join(rootDir, 'app.html'), 'utf8');
    const m = html.match(/rust-core-(v[0-9]+(?:\.[0-9]+)*)/);
    if (m) selfVersion = m[1];
  } catch (e) {}
  return {
    bomFormat: 'CycloneDX',
    specVersion: '1.5',
    version: 1,
    metadata: {
      timestamp: new Date().toISOString(),
      tools: [{ vendor: 'AGI Engine', name: 'platform/sbom', version: '1.0.0' }],
      component: { type: 'application', name: 'agi-engine', version: selfVersion, 'bom-ref': 'agi-engine' },
      properties: [{ name: 'agi:note', value: '从 Cargo.lock 与 package-lock 静态提取的组件清单；不含漏洞扫描结果' }],
    },
    components,
  };
}

export function sbomDigest(sbom) {
  return crypto.createHash('sha256').update(JSON.stringify(sbom)).digest('hex');
}

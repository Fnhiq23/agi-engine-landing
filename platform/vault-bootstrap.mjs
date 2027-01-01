#!/usr/bin/env node
// v5.22 Vault 引导脚本（幂等，纯 HTTP，不依赖 vault CLI）：
//   1) 等待本机 Vault 就绪
//   2) 首次运行：sys/init（1 份 unseal key + root token，写入 stateDir/init.json 0600）
//   3) 若已封存（重启后）：用 init.json 里的 unseal key 自动解封
//   4) 确保 transit 引擎挂载、密钥 `agi-admin-token` 存在
//   5) 确保最小权限策略 `agi-kms`（仅 transit encrypt/decrypt 该 key）与子令牌存在（stateDir/token 0600）
//   6) 输出 JSON 摘要（不含任何密钥/令牌明文）
//
// 诚实边界：init.json 里的 unseal key 与 token 都保存在本机 0600 文件里。
// 这消除的是「KEK 明文/密文同目录」的本地封装模型，把密钥保护交给 Vault 的加密屏障与审计；
// 但没有把 unseal key 托管到云端 HSM。要做到「持有磁盘也无法解封」，需要用云 KMS/HSM 自动解封（Auto-unseal），
// 本脚本预留 AGI_VAULT_AUTO_UNSEAL=cloud-kms 的接入点（见 README）。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

function parseArgs(argv) {
  const out = { addr: 'http://127.0.0.1:8200', stateDir: '', keyName: 'agi-admin-token', mount: 'transit', policy: 'agi-kms', waitMs: 25000, shard: '' };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--addr') out.addr = argv[++i];
    else if (a === '--state-dir') out.stateDir = argv[++i];
    else if (a === '--key-name') out.keyName = argv[++i];
    else if (a === '--mount') out.mount = argv[++i];
    else if (a === '--policy') out.policy = argv[++i];
    else if (a === '--wait-ms') out.waitMs = parseInt(argv[++i], 10);
    else if (a === '--shard') out.shard = argv[++i];
  }
  return out;
}

const args = parseArgs(process.argv);
if (!args.stateDir) {
  process.stderr.write('usage: node platform/vault-bootstrap.mjs --state-dir DIR [--addr URL] [--key-name NAME] [--shard X]\n');
  process.exit(2);
}
const STATE = path.resolve(args.stateDir);
const INIT_FILE = path.join(STATE, 'init.json');
const TOKEN_FILE = path.join(STATE, 'token');
const ADDR = args.addr.replace(/\/+$/, '');

function atomicWrite(file, data, mode = 0o600) {
  const tmp = file + '.tmp-' + crypto.randomBytes(4).toString('hex');
  fs.writeFileSync(tmp, data, { mode });
  try { fs.chmodSync(tmp, mode); } catch (e) {}
  fs.renameSync(tmp, file);
}

async function call(method, p, body, token) {
  const headers = {};
  if (body !== undefined) headers['content-type'] = 'application/json';
  if (token) headers['x-vault-token'] = token;
  let res;
  try {
    res = await fetch(ADDR + p, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(8000) });
  } catch (e) {
    return { ok: false, status: 0, data: { errors: ['unreachable'] } };
  }
  const txt = await res.text();
  let data = null;
  try { data = txt ? JSON.parse(txt) : null; } catch (e) { data = { raw: txt.slice(0, 200) }; }
  return { ok: res.ok, status: res.status, data };
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitUp() {
  const t0 = Date.now();
  while (Date.now() - t0 < args.waitMs) {
    const r = await call('GET', '/v1/sys/health');
    if (r.status !== 0) return r;
    await sleep(300);
  }
  throw new Error('vault_unreachable');
}

async function main() {
  fs.mkdirSync(STATE, { recursive: true, mode: 0o700 });
  let h = await waitUp();
  if (!h.data || h.data.initialized === false) {
    const r = await call('PUT', '/v1/sys/init', { secret_shares: 1, secret_threshold: 1 });
    if (!r.ok || !r.data || !r.data.keys || !r.data.root_token) throw new Error('vault_init_failed:' + r.status);
    atomicWrite(INIT_FILE, JSON.stringify({ version: 1, createdAt: new Date().toISOString(), keys: r.data.keys, keys_base64: r.data.keys_base64 || [], root_token: r.data.root_token }, null, 2) + '\n', 0o600);
    h = await call('GET', '/v1/sys/health');
  }
  if (!fs.existsSync(INIT_FILE)) throw new Error('vault_init_file_missing');
  const init = JSON.parse(fs.readFileSync(INIT_FILE, 'utf8'));
  if (!init.keys || !init.keys[0]) throw new Error('vault_init_file_invalid');

  // 自动解封（重启后 sealed=true）
  for (let i = 0; i < 10; i++) {
    const s = await call('GET', '/v1/sys/health');
    if (!s.data || s.data.sealed === false) break;
    await call('PUT', '/v1/sys/unseal', { key: init.keys[0] });
    await sleep(200);
  }
  let sealed = true;
  for (let i = 0; i < 20; i++) {
    const s = await call('GET', '/v1/sys/health');
    if (s.data && s.data.initialized === true && s.data.sealed === false) { sealed = false; break; }
    await call('PUT', '/v1/sys/unseal', { key: init.keys[0] });
    await sleep(250);
  }
  if (sealed) throw new Error('vault_unseal_failed');

  const root = init.root_token;
  // transit 挂载
  const mounts = await call('GET', '/v1/sys/mounts', undefined, root);
  const hasTransit = !!(mounts.ok && mounts.data && Object.keys(mounts.data).some((k) => k.replace(/\/+$/, '') === args.mount));
  if (!hasTransit) {
    const mk = await call('POST', '/v1/sys/mounts/' + encodeURIComponent(args.mount), { type: 'transit', description: 'AGI admin token KMS (v5.22)' }, root);
    if (!mk.ok && mk.status !== 400) throw new Error('vault_mount_failed:' + mk.status);
  }
  // transit key
  const k = await call('POST', '/v1/' + args.mount + '/keys/' + encodeURIComponent(args.keyName), {}, root);
  if (!k.ok && k.status !== 400 && k.status !== 409) throw new Error('vault_key_failed:' + k.status);
  const keyInfo = await call('GET', '/v1/' + args.mount + '/keys/' + encodeURIComponent(args.keyName), undefined, root);
  const latestVersion = keyInfo.ok && keyInfo.data && keyInfo.data.data ? (keyInfo.data.data.latest_version || null) : null;

  // 最小权限策略：只能对这一个 key 做 encrypt / decrypt
  const pol = [
    'path "' + args.mount + '/encrypt/' + args.keyName + '" { capabilities = ["update"] }',
    'path "' + args.mount + '/decrypt/' + args.keyName + '" { capabilities = ["update"] }',
    '',
  ].join('\n');
  const pr = await call('PUT', '/v1/sys/policies/acl/' + encodeURIComponent(args.policy), { policy: pol }, root);
  if (!pr.ok) throw new Error('vault_policy_failed:' + pr.status);

  // 子令牌：优先复用（lookup-self 通过则保留），否则用 root 签发
  let token = '';
  if (fs.existsSync(TOKEN_FILE)) {
    try { token = fs.readFileSync(TOKEN_FILE, 'utf8').trim(); } catch (e) {}
  }
  async function tokenAlive(t) {
    if (!t) return false;
    const r = await call('GET', '/v1/auth/token/lookup-self', undefined, t);
    if (!r.ok || !r.data || !r.data.data) return false;
    const pols = r.data.data.policies || [];
    return pols.includes(args.policy);
  }
  if (!(await tokenAlive(token))) {
    const tr = await call('POST', '/v1/auth/token/create', { policies: [args.policy], no_parent: true, ttl: '0', display_name: 'agi-controlplane' }, root);
    if (!tr.ok || !tr.data || !tr.data.auth || !tr.data.auth.client_token) throw new Error('vault_token_failed:' + tr.status);
    token = tr.data.auth.client_token;
    atomicWrite(TOKEN_FILE, token + '\n', 0o600);
  }

  // 冒烟：用子令牌做一次 encrypt/decrypt 往返，确认权限与 transit 正常
  const pt = Buffer.from('agi-vault-selftest', 'utf8').toString('base64');
  const enc = await call('POST', '/v1/' + args.mount + '/encrypt/' + encodeURIComponent(args.keyName), { plaintext: pt }, token);
  if (!enc.ok || !enc.data || !enc.data.data || !enc.data.data.ciphertext) throw new Error('vault_encrypt_failed:' + enc.status);
  const dec = await call('POST', '/v1/' + args.mount + '/decrypt/' + encodeURIComponent(args.keyName), { ciphertext: enc.data.data.ciphertext }, token);
  if (!dec.ok || !dec.data || !dec.data.data || dec.data.data.plaintext !== pt) throw new Error('vault_decrypt_failed:' + dec.status);

  const summary = {
    ok: true,
    addr: ADDR,
    sealed: false,
    mount: args.mount,
    key: args.keyName,
    keyId: args.mount + '/' + args.keyName,
    latestVersion,
    policy: args.policy,
    tokenFile: TOKEN_FILE,
    initFile: INIT_FILE,
    selftest: 'encrypt/decrypt ok',
  };
  process.stdout.write(JSON.stringify(summary) + '\n');
}

main().catch((e) => {
  process.stderr.write('[vault-bootstrap] error: ' + String((e && e.message) || e) + '\n');
  process.exit(1);
});

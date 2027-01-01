#!/usr/bin/env node
// v5.21 管理面 Ed25519 密钥 CLI：私钥只保存在调用方（0600），服务端只登记公钥。
// 用法：
//   node platform/admin-key.mjs generate [--out admin-ed25519.key] [--force]
//   node platform/admin-key.mjs pub --key admin-ed25519.key
//   node platform/admin-key.mjs register --key admin-ed25519.key --url BASE [--label L]   # 需 AGI_ADMIN_TOKEN 或 --token
//   node platform/admin-key.mjs login --key admin-ed25519.key --url BASE [--ttl 900]      # 输出 15 分钟会话码
//   node platform/admin-key.mjs call --key admin-ed25519.key --url BASE --method GET --path /api/cp/assets [--body JSON]
//   node platform/admin-key.mjs list --key admin-ed25519.key --url BASE
//   node platform/admin-key.mjs revoke --key admin-ed25519.key --url BASE [--id KEYID|self]
// BASE 可带 ?sharecode=...（会话校验由托管入口处理，签名只覆盖 pathname）。
import fs from 'node:fs';
import path from 'node:path';
import {
  generateAdminKeyPair, keyIdFromPem, normalizePublicKeyPem, signAdminRequest, randomNonce,
} from './lib/adminsign.mjs';

function parseArgs(argv) {
  const out = { cmd: argv[2] || '', flags: {} };
  for (let i = 3; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const k = a.slice(2);
      if (k === 'force') out.flags.force = true;
      else out.flags[k] = argv[++i];
    }
  }
  return out;
}
function joinUrl(base, p) {
  const u = new URL(base);
  return u.origin + p + (u.search || '');
}
function uniqId() { return randomNonce(16); }

async function http(method, url, headers, body) {
  const res = await fetch(url, { method, headers, body: body === undefined ? undefined : body, signal: AbortSignal.timeout(20000) });
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch (e) {}
  return { status: res.status, text, json };
}

async function signedCall(base, keyFile, method, p, body) {
  const pem = fs.readFileSync(keyFile, 'utf8');
  const pub = normalizePublicKeyPem(JSON.parse(fs.readFileSync(keyFile + '.pub.json', 'utf8')).publicKeyPem);
  const keyId = keyIdFromPem(pub);
  const bodyStr = body === undefined ? '' : String(body);
  const headers = Object.assign({ 'x-agi-admin-key': keyId }, signAdminRequest({
    method, pathname: p, body: bodyStr, privateKeyPem: pem, keyId, nonce: uniqId(),
  }));
  if (bodyStr) headers['content-type'] = 'application/json';
  return http(method, joinUrl(base, p), headers, bodyStr || undefined);
}

async function main() {
  const { cmd, flags } = parseArgs(process.argv);
  if (cmd === 'generate') {
    const out = path.resolve(flags.out || 'admin-ed25519.key');
    if (fs.existsSync(out) && !flags.force) throw new Error('output_exists_use_--force');
    const kp = generateAdminKeyPair();
    fs.writeFileSync(out, kp.privateKeyPem, { mode: 0o600 });
    try { fs.chmodSync(out, 0o600); } catch (e) {}
    fs.writeFileSync(out + '.pub.json', JSON.stringify({ keyId: kp.keyId, publicKeyPem: kp.publicKeyPem }, null, 2) + '\n', { mode: 0o644 });
    console.log(JSON.stringify({ ok: true, keyId: kp.keyId, privateKeyFile: out, publicKeyFile: out + '.pub.json', publicKeyPem: kp.publicKeyPem }, null, 2));
    return;
  }
  if (cmd === 'pub') {
    if (!flags.key) throw new Error('missing_--key');
    const pubFile = flags.key + '.pub.json';
    let pem;
    if (fs.existsSync(pubFile)) pem = JSON.parse(fs.readFileSync(pubFile, 'utf8')).publicKeyPem;
    else {
      const crypto = await import('node:crypto');
      const priv = crypto.createPrivateKey(fs.readFileSync(flags.key, 'utf8'));
      pem = crypto.createPublicKey(priv).export({ type: 'spki', format: 'pem' }).toString();
    }
    pem = normalizePublicKeyPem(pem);
    console.log(JSON.stringify({ ok: true, keyId: keyIdFromPem(pem), publicKeyPem: pem }, null, 2));
    return;
  }
  if (cmd === 'register') {
    if (!flags.key || !flags.url) throw new Error('missing_--key_or_--url');
    const pubFile = flags.key + '.pub.json';
    if (!fs.existsSync(pubFile)) throw new Error('missing_public_key_file_generate_first');
    const pub = JSON.parse(fs.readFileSync(pubFile, 'utf8'));
    const token = String(flags.token || process.env.AGI_ADMIN_TOKEN || '').trim();
    if (token.length < 8) throw new Error('missing_admin_token_set_AGI_ADMIN_TOKEN');
    const body = JSON.stringify({ label: flags.label || 'cli', publicKey: pub.publicKeyPem });
    const r = await http('POST', joinUrl(flags.url, '/api/cp/admin/keys/register'), { 'content-type': 'application/json', 'x-agi-admin-token': token }, body);
    console.log(r.text);
    if (r.status !== 200) process.exitCode = 1;
    return;
  }
  if (cmd === 'login') {
    if (!flags.key || !flags.url) throw new Error('missing_--key_or_--url');
    const body = JSON.stringify({ label: flags.label || 'cli-login', ttlSec: flags.ttl ? parseInt(flags.ttl, 10) : undefined });
    const r = await signedCall(flags.url, flags.key, 'POST', '/api/cp/admin/session', body);
    if (r.status !== 200 || !r.json || !r.json.session) { process.stderr.write('[admin-key] login failed: http ' + r.status + ' ' + r.text.slice(0, 200) + '\n'); process.exitCode = 1; return; }
    process.stderr.write('[admin-key] session issued expiresAt=' + r.json.expiresAt + ' ttl=' + r.json.ttlSec + 's (放入 x-agi-admin-session 头或前端输入框)\n');
    process.stdout.write(r.json.session + '\n');
    return;
  }
  if (cmd === 'call') {
    if (!flags.key || !flags.url || !flags.path) throw new Error('missing_--key/--url/--path');
    const method = String(flags.method || 'GET').toUpperCase();
    const r = await signedCall(flags.url, flags.key, method, flags.path, flags.body);
    if (typeof r.json !== 'undefined' && r.json !== null) console.log(JSON.stringify(r.json, null, 2));
    else console.log(r.text);
    if (r.status >= 400) process.exitCode = 1;
    return;
  }
  if (cmd === 'list') {
    if (!flags.key || !flags.url) throw new Error('missing_--key_or_--url');
    const r = await signedCall(flags.url, flags.key, 'GET', '/api/cp/admin/keys');
    console.log(r.text);
    if (r.status !== 200) process.exitCode = 1;
    return;
  }
  if (cmd === 'revoke') {
    if (!flags.key || !flags.url) throw new Error('missing_--key_or_--url');
    let target = flags.id || 'self';
    if (target === 'self') {
      const pub = JSON.parse(fs.readFileSync(flags.key + '.pub.json', 'utf8'));
      target = keyIdFromPem(pub.publicKeyPem);
    }
    const r = await signedCall(flags.url, flags.key, 'POST', '/api/cp/admin/keys/revoke', JSON.stringify({ id: target }));
    console.log(r.text);
    if (r.status !== 200) process.exitCode = 1;
    return;
  }
  process.stderr.write('usage: node platform/admin-key.mjs generate|pub|register|login|call|list|revoke [--key FILE] [--url BASE]\n');
  process.exitCode = 2;
}

main().catch((e) => {
  process.stderr.write('[admin-key] error: ' + String((e && e.message) || e) + '\n');
  process.exitCode = 1;
});

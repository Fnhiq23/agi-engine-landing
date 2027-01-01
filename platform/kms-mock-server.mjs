#!/usr/bin/env node
// v5.23 云 KMS 本地 mock 服务（仅用于测试 / 迁移演练 / 无云凭据时的联调，不是云服务本体）。
//
// 目的：在拿到真实云凭据之前，把 aws-kms（TrentService.Encrypt/Decrypt + SigV4）与
//   aliyun-kms（RPC Action=Encrypt/Decrypt + HMAC-SHA1）两条上云链路以「真实 HTTP + 真实签名校验」
//   的方式端到端跑通：适配器必须算出正确签名，mock 才返回密文；签名错误 / AK 不匹配一律拒绝。
//   密文用 AES-256-GCM（mock 主密钥由 --secret-key 派生），因此解密也必须回到本服务并通过签名校验。
//
// 诚实边界：mock 不是云 HSM。密钥与密文都由本进程内存态+本机派生密钥产生，
//   只证明「适配器协议实现正确 + 平台可在云 KMS provider 下完成封装/解封/迁移」，
//   不代表已接入真实 AWS KMS / 阿里云 KMS（需要真实账号凭据，见 README v5.23 验收/切换步骤）。
//
// 用法：
//   node platform/kms-mock-server.mjs --provider aws    --port 45871 --key-id alias/agi-admin-token \
//        --access-key AKIAMOCKTEST --secret-key mock-aws-secret [--region us-east-1] [--audit FILE]
//   node platform/kms-mock-server.mjs --provider aliyun --port 45872 --key-id key-agi-admin-token \
//        --access-key LTAIMOCKTEST --secret-key mock-ali-secret [--region cn-hangzhou] [--audit FILE]
// 输出一行 JSON（含实际监听端口与 audit 文件），收到 SIGTERM/SIGINT 退出。
import http from 'node:http';
import crypto from 'node:crypto';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const pe = (x) => encodeURIComponent(String(x)).replace(/[!'()*]/g, (c) => '%' + c.charCodeAt(0).toString(16).toUpperCase());
const sha256hex = (d) => crypto.createHash('sha256').update(d).digest('hex');
const b64 = (b) => Buffer.from(b).toString('base64');
const unb64 = (s) => Buffer.from(String(s || ''), 'base64');

function mockKeyOf(secret) {
  return crypto.createHash('sha256').update('agi-mock-kms-v1:' + String(secret)).digest();
}

function sealMock(prefix, key, plainBuf) {
  const iv = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm', key, iv);
  c.setAAD(Buffer.from(prefix, 'utf8'));
  const ct = Buffer.concat([c.update(plainBuf), c.final()]);
  const tag = c.getAuthTag();
  return Buffer.concat([Buffer.from(prefix, 'utf8'), iv, tag, ct]).toString('base64');
}

function openMock(prefix, key, blobB64) {
  const raw = unb64(blobB64);
  const p = Buffer.from(prefix, 'utf8');
  if (raw.length < p.length + 28 || !raw.subarray(0, p.length).equals(p)) throw new Error('invalid_ciphertext');
  const iv = raw.subarray(p.length, p.length + 12);
  const tag = raw.subarray(p.length + 12, p.length + 28);
  const ct = raw.subarray(p.length + 28);
  const d = crypto.createDecipheriv('aes-256-gcm', key, iv);
  d.setAAD(p);
  d.setAuthTag(tag);
  return Buffer.concat([d.update(ct), d.final()]);
}

function verifyAwsSigV4(req, body, cfg) {
  const auth = String(req.headers['authorization'] || '');
  const m = auth.match(/^AWS4-HMAC-SHA256 Credential=([^/]+)\/(\d{8})\/([^/]+)\/([^/]+)\/([^,]+), SignedHeaders=([^,]+), Signature=([0-9a-f]{64})$/);
  if (!m) return { ok: false, code: 'InvalidSignatureException', message: 'malformed_authorization' };
  const [, ak, date, region, service, term, signedHeaders, sig] = m;
  if (ak !== cfg.accessKey) return { ok: false, code: 'UnrecognizedClientException', message: 'unknown_access_key' };
  if (service !== 'kms' || term !== 'aws4_request') return { ok: false, code: 'InvalidSignatureException', message: 'bad_scope' };
  const amzDate = String(req.headers['x-amz-date'] || '');
  if (!/^\d{8}T\d{6}Z$/.test(amzDate) || amzDate.slice(0, 8) !== date) return { ok: false, code: 'InvalidSignatureException', message: 'bad_date' };
  const ts = Date.parse(amzDate.replace(/^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z$/, '$1-$2-$3T$4:$5:$6Z'));
  if (!isFinite(ts) || Math.abs(Date.now() - ts) > 900000) return { ok: false, code: 'RequestExpired', message: 'clock_skew' };
  const names = signedHeaders.split(';');
  const canonHeaders = names.map((n) => n + ':' + String(req.headers[n] || '').trim() + '\n').join('');
  const canonicalRequest = ['POST', '/', '', canonHeaders, signedHeaders, sha256hex(body)].join('\n');
  const scope = [date, region, service, term].join('/');
  const sts = ['AWS4-HMAC-SHA256', amzDate, scope, sha256hex(canonicalRequest)].join('\n');
  let k = crypto.createHmac('sha256', 'AWS4' + cfg.secretKey).update(date).digest();
  k = crypto.createHmac('sha256', k).update(region).digest();
  k = crypto.createHmac('sha256', k).update('kms').digest();
  k = crypto.createHmac('sha256', k).update('aws4_request').digest();
  const expect = crypto.createHmac('sha256', k).update(sts).digest('hex');
  if (expect !== sig) return { ok: false, code: 'InvalidSignatureException', message: 'signature_mismatch' };
  return { ok: true, region };
}

function verifyAliyunSig(req, form, cfg) {
  const sig = form.Signature;
  const ak = form.AccessKeyId;
  if (!sig || !ak) return { ok: false, code: 'MissingParameter', message: 'Signature/AccessKeyId required' };
  if (ak !== cfg.accessKey) return { ok: false, code: 'InvalidAccessKeyId.NotFound', message: 'unknown_access_key' };
  const sts = form.SignatureMethod || 'HMAC-SHA1';
  if (sts !== 'HMAC-SHA1') return { ok: false, code: 'InvalidParameter', message: 'SignatureMethod must be HMAC-SHA1' };
  const params = Object.keys(form).filter((k) => k !== 'Signature' && form[k] !== '');
  const canonical = params.sort().map((k) => pe(k) + '=' + pe(form[k])).join('&');
  const stringToSign = String(req.method || 'POST').toUpperCase() + '&' + pe('/') + '&' + pe(canonical);
  const expect = crypto.createHmac('sha1', cfg.secretKey + '&').update(stringToSign).digest('base64');
  if (expect !== sig) return { ok: false, code: 'SignatureDoesNotMatch', message: 'signature_mismatch' };
  const t = form.Timestamp || '';
  const ts = Date.parse(t);
  if (!isFinite(ts) || Math.abs(Date.now() - ts) > 900000) return { ok: false, code: 'InvalidTimeStamp.Expired', message: 'clock_skew' };
  return { ok: true };
}

export function startMockKms(opts = {}) {
  const provider = String(opts.provider || 'aws').toLowerCase() === 'aliyun' || String(opts.provider || '').toLowerCase() === 'aliyun-kms' ? 'aliyun' : 'aws';
  const cfg = {
    provider,
    keyId: String(opts.keyId || (provider === 'aws' ? 'alias/agi-admin-token' : 'key-agi-admin-token')),
    accessKey: String(opts.accessKey || (provider === 'aws' ? 'AKIAMOCKTEST0000000' : 'LTAIMOCKTEST000000')),
    secretKey: String(opts.secretKey || 'mock-secret-key'),
    region: String(opts.region || (provider === 'aws' ? 'us-east-1' : 'cn-hangzhou')),
    audit: String(opts.audit || ''),
    bind: String(opts.bind || '127.0.0.1'),
    port: Number.isFinite(Number(opts.port)) ? Number(opts.port) : (provider === 'aws' ? 45871 : 45872),
  };
  const key = mockKeyOf(cfg.secretKey);
  const prefix = provider === 'aws' ? 'MOCKAWS1' : 'MOCKALI1';
  const stats = { encrypt: 0, decrypt: 0, rejected: 0, tamper: 0, total: 0 };

  function audit(rec) {
    if (!cfg.audit) return;
    try { fs.appendFileSync(cfg.audit, JSON.stringify(Object.assign({ ts: new Date().toISOString(), provider, keyId: cfg.keyId }, rec)) + '\n', { mode: 0o600 }); } catch (e) {}
  }
  function sendJson(res, code, obj, ct) {
    const body = JSON.stringify(obj);
    res.writeHead(code, { 'content-type': ct || 'application/json; charset=utf-8', 'content-length': Buffer.byteLength(body), 'x-agi-mock-kms': provider });
    res.end(body);
  }
  function keyMatches(k) {
    return !k || k === cfg.keyId || String(k).endsWith('/' + cfg.keyId);
  }
  function handleAws(req, res, body) {
    const target = String(req.headers['x-amz-target'] || '');
    const v = verifyAwsSigV4(req, body, cfg);
    if (!v.ok) { stats.rejected++; stats.total++; audit({ action: target || 'unknown', ok: false, reason: v.code }); return sendJson(res, 403, { __type: v.code, message: v.message }, 'application/x-amz-json-1.1'); }
    let j;
    try { j = body ? JSON.parse(body) : {}; } catch (e) { stats.rejected++; return sendJson(res, 400, { __type: 'ValidationException', message: 'bad_json' }, 'application/x-amz-json-1.1'); }
    if (target === 'TrentService.Encrypt') {
      if (!j.Plaintext || !keyMatches(j.KeyId)) { stats.rejected++; audit({ action: 'Encrypt', ok: false, reason: 'bad_params' }); return sendJson(res, 400, { __type: 'ValidationException', message: 'Plaintext/KeyId invalid' }, 'application/x-amz-json-1.1'); }
      const pt = unb64(j.Plaintext);
      if (!pt.length || pt.length > 4096) { stats.rejected++; return sendJson(res, 400, { __type: 'ValidationException', message: 'plaintext size' }, 'application/x-amz-json-1.1'); }
      stats.encrypt++; stats.total++;
      audit({ action: 'Encrypt', ok: true, bytes: pt.length });
      return sendJson(res, 200, { KeyId: cfg.keyId, CiphertextBlob: sealMock(prefix, key, pt) }, 'application/x-amz-json-1.1');
    }
    if (target === 'TrentService.Decrypt') {
      if (!j.CiphertextBlob) { stats.rejected++; return sendJson(res, 400, { __type: 'ValidationException', message: 'CiphertextBlob required' }, 'application/x-amz-json-1.1'); }
      if (j.KeyId && !keyMatches(j.KeyId)) { stats.rejected++; audit({ action: 'Decrypt', ok: false, reason: 'key_mismatch' }); return sendJson(res, 400, { __type: 'NotFoundException', message: 'unknown KeyId' }, 'application/x-amz-json-1.1'); }
      let pt;
      try { pt = openMock(prefix, key, j.CiphertextBlob); } catch (e) { stats.tamper++; stats.rejected++; audit({ action: 'Decrypt', ok: false, reason: 'invalid_ciphertext' }); return sendJson(res, 400, { __type: 'InvalidCiphertextException', message: 'ciphertext integrity check failed' }, 'application/x-amz-json-1.1'); }
      stats.decrypt++; stats.total++;
      audit({ action: 'Decrypt', ok: true, bytes: pt.length });
      return sendJson(res, 200, { KeyId: cfg.keyId, Plaintext: b64(pt) }, 'application/x-amz-json-1.1');
    }
    stats.rejected++;
    audit({ action: target || 'unknown', ok: false, reason: 'unsupported_target' });
    return sendJson(res, 400, { __type: 'UnsupportedOperationException', message: 'target not supported by mock' }, 'application/x-amz-json-1.1');
  }
  function handleAliyun(req, res, body) {
    const form = {};
    try { for (const [k, v] of new URLSearchParams(body)) form[k] = v; } catch (e) {}
    const action = form.Action || '';
    const v = verifyAliyunSig(req, form, cfg);
    if (!v.ok) { stats.rejected++; stats.total++; audit({ action: action || 'unknown', ok: false, reason: v.code }); return sendJson(res, 403, { Code: v.code, Message: v.message, RequestId: crypto.randomUUID() }); }
    if (action === 'Encrypt') {
      if (!form.Plaintext || !keyMatches(form.KeyId)) { stats.rejected++; audit({ action: 'Encrypt', ok: false, reason: 'bad_params' }); return sendJson(res, 400, { Code: 'InvalidParameter', Message: 'Plaintext/KeyId invalid', RequestId: crypto.randomUUID() }); }
      const pt = unb64(form.Plaintext);
      if (!pt.length || pt.length > 4096) { stats.rejected++; return sendJson(res, 400, { Code: 'InvalidParameter', Message: 'plaintext size', RequestId: crypto.randomUUID() }); }
      stats.encrypt++; stats.total++;
      audit({ action: 'Encrypt', ok: true, bytes: pt.length });
      return sendJson(res, 200, { KeyId: cfg.keyId, CiphertextBlob: sealMock(prefix, key, pt), RequestId: crypto.randomUUID() });
    }
    if (action === 'Decrypt') {
      if (!form.CiphertextBlob) { stats.rejected++; return sendJson(res, 400, { Code: 'MissingParameter', Message: 'CiphertextBlob required', RequestId: crypto.randomUUID() }); }
      let pt;
      try { pt = openMock(prefix, key, form.CiphertextBlob); } catch (e) { stats.tamper++; stats.rejected++; audit({ action: 'Decrypt', ok: false, reason: 'invalid_ciphertext' }); return sendJson(res, 400, { Code: 'InvalidCiphertext', Message: 'ciphertext integrity check failed', RequestId: crypto.randomUUID() }); }
      stats.decrypt++; stats.total++;
      audit({ action: 'Decrypt', ok: true, bytes: pt.length });
      return sendJson(res, 200, { KeyId: cfg.keyId, Plaintext: b64(pt), RequestId: crypto.randomUUID() });
    }
    stats.rejected++;
    audit({ action: action || 'unknown', ok: false, reason: 'unsupported_action' });
    return sendJson(res, 400, { Code: 'UnsupportedOperation', Message: 'action not supported by mock', RequestId: crypto.randomUUID() });
  }

  const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (c) => { if (chunks.reduce((n, b) => n + b.length, 0) < 1024 * 1024) chunks.push(c); });
    req.on('end', () => {
      const body = Buffer.concat(chunks).toString('utf8');
      if (req.method === 'GET' && req.url === '/__mock/health') {
        return sendJson(res, 200, { ok: true, mock: true, provider, keyId: cfg.keyId, stats });
      }
      if (req.method !== 'POST') { res.writeHead(405); return res.end('method_not_allowed'); }
      if (provider === 'aws') return handleAws(req, res, body);
      return handleAliyun(req, res, body);
    });
  });

  return new Promise((resolve, reject) => {
    server.on('error', reject);
    server.listen(cfg.port, cfg.bind, () => {
      const addr = server.address();
      resolve({
        server, provider, keyId: cfg.keyId, accessKey: cfg.accessKey, region: cfg.region,
        port: addr.port, host: cfg.bind, stats,
        close: () => new Promise((r) => server.close(() => r())),
      });
    });
  });
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1];
if (isMain) {
  const a = { provider: 'aws' };
  for (let i = 2; i < process.argv.length; i++) {
    const k = process.argv[i], v = process.argv[i + 1];
    if (k === '--provider') a.provider = v, i++;
    else if (k === '--port') a.port = Number(v), i++;
    else if (k === '--key-id') a.keyId = v, i++;
    else if (k === '--access-key') a.accessKey = v, i++;
    else if (k === '--secret-key') a.secretKey = v, i++;
    else if (k === '--region') a.region = v, i++;
    else if (k === '--audit') a.audit = v, i++;
    else if (k === '--bind') a.bind = v, i++;
    else if (k === '--help') { console.log('usage: node platform/kms-mock-server.mjs --provider aws|aliyun --port N --key-id K --access-key AK --secret-key SK [--region R] [--audit FILE] [--bind 127.0.0.1]'); process.exit(0); }
  }
  startMockKms(a).then((m) => {
    console.log(JSON.stringify({ ok: true, mock: true, provider: m.provider, host: m.host, port: m.port, keyId: m.keyId, region: m.region }));
    const stop = async () => { await m.close(); process.exit(0); };
    process.on('SIGTERM', stop); process.on('SIGINT', stop);
  }).catch((e) => { console.error('[kms-mock] failed:', String(e && e.message || e)); process.exit(1); });
}

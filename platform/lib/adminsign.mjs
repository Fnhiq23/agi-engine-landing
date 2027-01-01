// v5.21 管理请求签名（Ed25519）与短时会话：服务端只保存公钥，私钥永不离开调用方。
// 规范串：AGI-ADMIN-V1\n<METHOD>\n<pathname>\n<timestamp>\n<nonce>\n<sha256hex(body)>
import crypto from 'node:crypto';

export const ADMIN_SIG_PREFIX = 'AGI-ADMIN-V1';
export const SIG_HEADERS = {
  key: 'x-agi-admin-key',
  ts: 'x-agi-admin-timestamp',
  nonce: 'x-agi-admin-nonce',
  sig: 'x-agi-admin-signature',
  session: 'x-agi-admin-session',
};

export function bodySha256Hex(body) {
  return crypto.createHash('sha256').update(body == null ? '' : body).digest('hex');
}

export function canonicalString({ method, pathname, timestamp, nonce, body }) {
  return [ADMIN_SIG_PREFIX, String(method || 'GET').toUpperCase(), pathname, String(timestamp), String(nonce), bodySha256Hex(body)].join('\n');
}

export function normalizePublicKeyPem(input) {
  const s = String(input || '').trim();
  if (!s) throw new Error('public_key_empty');
  if (s.includes('-----BEGIN')) {
    const k = crypto.createPublicKey(s);
    if (k.asymmetricKeyType !== 'ed25519') throw new Error('public_key_not_ed25519');
    return k.export({ type: 'spki', format: 'pem' }).toString().trim() + '\n';
  }
  // 原始 32 字节 Ed25519 公钥（base64 / base64url）→ 包装为 SPKI DER
  let raw = null;
  try { raw = Buffer.from(s.replace(/-/g, '+').replace(/_/g, '/'), 'base64'); } catch (e) {}
  if (!raw || raw.length !== 32) throw new Error('public_key_invalid');
  const der = Buffer.concat([Buffer.from('302a300506032b6570032100', 'hex'), raw]);
  const k = crypto.createPublicKey({ key: der, format: 'der', type: 'spki' });
  return k.export({ type: 'spki', format: 'pem' }).toString().trim() + '\n';
}

export function keyIdFromPem(pem) {
  const norm = normalizePublicKeyPem(pem);
  return crypto.createHash('sha256').update(norm).digest('hex').slice(0, 16);
}

export function generateAdminKeyPair() {
  const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519');
  const publicKeyPem = publicKey.export({ type: 'spki', format: 'pem' }).toString().trim() + '\n';
  const privateKeyPem = privateKey.export({ type: 'pkcs8', format: 'pem' }).toString();
  return { publicKeyPem, privateKeyPem, keyId: keyIdFromPem(publicKeyPem) };
}

export function publicKeyObjectFromPem(pem) {
  const norm = normalizePublicKeyPem(pem);
  return crypto.createPublicKey(norm);
}

export function randomNonce(bytes = 16) {
  return crypto.randomBytes(bytes).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

export function signAdminRequest({ method = 'GET', pathname, body = '', privateKeyPem, keyId, timestamp, nonce }) {
  const ts = String(timestamp || Math.floor(Date.now() / 1000));
  const nc = nonce || randomNonce();
  const message = canonicalString({ method, pathname, timestamp: ts, nonce: nc, body });
  const key = crypto.createPrivateKey(privateKeyPem);
  if (key.asymmetricKeyType !== 'ed25519') throw new Error('private_key_not_ed25519');
  const sig = crypto.sign(null, Buffer.from(message, 'utf8'), key).toString('base64');
  return {
    [SIG_HEADERS.key]: keyId,
    [SIG_HEADERS.ts]: ts,
    [SIG_HEADERS.nonce]: nc,
    [SIG_HEADERS.sig]: sig,
  };
}

function headerGet(headers, name) {
  if (!headers) return '';
  if (typeof headers.get === 'function') return headers.get(name) || '';
  const v = headers[name] != null ? headers[name] : headers[name.toLowerCase()];
  return typeof v === 'string' ? v : '';
}

// 校验签名（不含 nonce 重放缓存，由调用方处理）；返回 {ok, keyId, timestamp, nonce, code}
export function verifyAdminRequest({ method, pathname, body, headers, lookupPublicKey, nowSec, skewSec = 300 }) {
  const keyId = String(headerGet(headers, SIG_HEADERS.key) || '').trim();
  const ts = String(headerGet(headers, SIG_HEADERS.ts) || '').trim();
  const nonce = String(headerGet(headers, SIG_HEADERS.nonce) || '').trim();
  const sigB64 = String(headerGet(headers, SIG_HEADERS.sig) || '').trim();
  if (!keyId || !ts || !nonce || !sigB64) return { ok: false, code: 'admin_signature_required' };
  if (!/^\d{1,12}$/.test(ts)) return { ok: false, code: 'admin_signature_invalid' };
  const now = nowSec || Math.floor(Date.now() / 1000);
  if (Math.abs(now - Number(ts)) > skewSec) return { ok: false, code: 'admin_signature_expired' };
  if (!/^[A-Za-z0-9_-]{8,128}$/.test(nonce)) return { ok: false, code: 'admin_signature_invalid' };
  const pem = lookupPublicKey ? lookupPublicKey(keyId) : null;
  if (!pem) return { ok: false, code: 'admin_key_unknown' };
  let pk;
  try { pk = publicKeyObjectFromPem(pem); } catch (e) { return { ok: false, code: 'admin_key_invalid' }; }
  let sig;
  try { sig = Buffer.from(sigB64, 'base64'); } catch (e) { return { ok: false, code: 'admin_signature_invalid' }; }
  if (sig.length !== 64) return { ok: false, code: 'admin_signature_invalid' };
  const message = canonicalString({ method, pathname, timestamp: ts, nonce, body });
  let ok = false;
  try { ok = crypto.verify(null, Buffer.from(message, 'utf8'), pk, sig); } catch (e) { ok = false; }
  if (!ok) return { ok: false, code: 'admin_signature_invalid' };
  return { ok: true, keyId, timestamp: Number(ts), nonce, code: 'ok' };
}

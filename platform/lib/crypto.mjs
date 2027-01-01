// 平台服务公共密码学工具：Node 内置 crypto，零外部依赖。
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

export function sha256hex(data) {
  return crypto.createHash('sha256').update(data).digest('hex');
}
export function sha256b64u(data) {
  return crypto.createHash('sha256').update(data).digest('base64url');
}
export function b64u(buf) { return Buffer.from(buf).toString('base64url'); }
export function unb64u(s) { return Buffer.from(String(s || ''), 'base64url'); }

export function safeEqual(a, b) {
  const A = Buffer.from(String(a || '')), B = Buffer.from(String(b || ''));
  return A.length === B.length && crypto.timingSafeEqual(A, B);
}

// Ed25519 服务密钥：首次调用生成并 0600 落盘；同目录内不跨服务共享。
export function loadOrCreateKey(file, kind = 'ed25519') {
  let raw = null;
  try {
    raw = fs.readFileSync(file, 'utf8');
  } catch (e) {
    if (e && e.code !== 'ENOENT') throw e;
  }
  if (raw !== null) {
    try {
      return crypto.createPrivateKey(raw);
    } catch (e) {
      // v5.26：密钥文件存在但损坏时 fail-closed，绝不静默生成新密钥覆盖（否则旧令牌全失效且痕迹被抹）
      throw new Error('service_key_invalid:' + path.basename(file));
    }
  }
  fs.mkdirSync(path.dirname(file), { recursive: true });
  let priv;
  if (kind === 'ed25519') {
    const kp = crypto.generateKeyPairSync('ed25519');
    priv = kp.privateKey;
  } else {
    const kp = crypto.generateKeyPairSync('rsa', { modulusLength: 2048 });
    priv = kp.privateKey;
  }
  const pem = priv.export({ type: 'pkcs8', format: 'pem' });
  fs.writeFileSync(file, pem, { mode: 0o600 });
  try { fs.chmodSync(file, 0o600); } catch (e) {}
  return priv;
}

export function publicKeyOf(priv) {
  return crypto.createPublicKey(priv);
}
export function exportPub(priv) {
  return publicKeyOf(priv).export({ type: 'spki', format: 'pem' }).toString();
}

// 紧凑 JWS（alg=EdDSA）签名/验证：payload 为对象。
export function signJws(priv, payload) {
  const h = b64u(JSON.stringify({ alg: 'EdDSA', typ: 'JWT' }));
  const p = b64u(JSON.stringify(payload));
  const sig = crypto.sign(null, Buffer.from(h + '.' + p), priv);
  return h + '.' + p + '.' + b64u(sig);
}
export function verifyJws(pub, token) {
  const parts = String(token || '').split('.');
  if (parts.length !== 3) return { ok: false, error: 'bad_token' };
  try {
    let hdr = null;
    try { hdr = JSON.parse(unb64u(parts[0]).toString('utf8')); } catch (e) { return { ok: false, error: 'bad_token' }; }
    if (!hdr || hdr.alg !== 'EdDSA') return { ok: false, error: 'bad_token' };
    const ok = crypto.verify(null, Buffer.from(parts[0] + '.' + parts[1]), pub, unb64u(parts[2]));
    if (!ok) return { ok: false, error: 'bad_signature' };
    const payload = JSON.parse(unb64u(parts[1]).toString('utf8'));
    if (!payload || typeof payload !== 'object') return { ok: false, error: 'bad_token' };
    return { ok: true, payload };
  } catch (e) { return { ok: false, error: 'bad_token' }; }
}

export function hmacHex(key, data) {
  return crypto.createHmac('sha256', key).update(data).digest('hex');
}

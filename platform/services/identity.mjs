// 控制面服务 1/9 · identity：设备身份（DID）与可验证会话令牌（Ed25519 JWS）。
import crypto from 'node:crypto';
import path from 'node:path';
import { loadStateCached, saveStateGrouped } from '../lib/store.mjs';
import { loadOrCreateKey, exportPub, signJws, verifyJws, sha256hex } from '../lib/crypto.mjs';

export const meta = { name: 'identity', version: '1.0.0', description: '设备 DID、Ed25519 身份密钥与会话令牌' };

function stateFile(dataPath) { return path.join(path.dirname(dataPath), 'identity.json'); }
function load(dataPath) { return loadStateCached(stateFile(dataPath), { devices: {}, seq: 0 }); }
function priv(dataPath) { return loadOrCreateKey(path.join(path.dirname(dataPath), 'identity-key.pem')); }

export async function handle({ action, body = {}, dataPath: dp }) {
  const st = load(dp);
  const key = priv(dp);
  if (action === 'health') {
    return { ok: true, service: 'identity', devices: Object.keys(st.devices || {}).length,
      alg: 'EdDSA', publicKey: exportPub(key).split('\n')[1] || '' };
  }
  if (action === 'register') {
    let pub = String(body.publicKey || '').slice(0, 4096);
    if (!pub) {
      const kp = crypto.generateKeyPairSync('ed25519');
      pub = kp.publicKey.export({ type: 'spki', format: 'pem' }).toString();
    }
    const fp = sha256hex(pub).slice(0, 16);
    const did = 'did:agi:' + fp;
    const rec = { did, publicKey: pub, label: String(body.label || 'device').slice(0, 64), createdAt: new Date().toISOString(), revoked: false };
    st.devices[did] = rec;
    st.seq = (st.seq || 0) + 1;
    await saveStateGrouped(stateFile(dp), st);
    const now = Math.floor(Date.now() / 1000);
    const token = signJws(key, { sub: did, scope: ['identity', 'grant:request'], iat: now, exp: now + 3600, iss: 'agi:identity' });
    return { ok: true, did, publicKey: pub, label: rec.label, token, expiresIn: 3600,
      note: '会话令牌由控制面 identity 密钥签发；本演示不替代正式 OIDC 身份体系' };
  }
  if (action === 'verify') {
    const v = verifyJws(crypto.createPublicKey(key), body.token);
    if (!v.ok) return { ok: false, error: 'token_invalid', reason: v.error };
    if (v.payload.exp && v.payload.exp < Math.floor(Date.now() / 1000)) return { ok: false, error: 'token_expired' };
    const dev = st.devices[v.payload.sub];
    if (!dev || dev.revoked) return { ok: false, error: 'device_not_found_or_revoked' };
    return { ok: true, did: v.payload.sub, scope: v.payload.scope || [], exp: v.payload.exp };
  }
  if (action === 'revoke') {
    const did = String(body.did || '');
    if (!st.devices[did]) return { ok: false, error: 'not_found' };
    st.devices[did].revoked = true;
    await saveStateGrouped(stateFile(dp), st);
    return { ok: true, did, revoked: true };
  }
  if (action === 'list') {
    return { ok: true, devices: Object.values(st.devices || {}), count: Object.keys(st.devices || {}).length };
  }
  return { ok: false, error: 'unknown_action', action };
}

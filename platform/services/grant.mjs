// 控制面服务 2/9 · grant：能力令牌（scope + 过期 + 可吊销），默认最小权限。
import crypto from 'node:crypto';
import path from 'node:path';
import { loadStateCached, saveStateGrouped } from '../lib/store.mjs';
import { loadOrCreateKey, signJws, verifyJws } from '../lib/crypto.mjs';

export const meta = { name: 'grant', version: '1.0.0', description: '能力令牌签发/校验/吊销（默认拒绝）' };
const ALLOWED_SCOPES = ['memory.read', 'memory.write', 'content.submit', 'agent.run', 'sync.sync', 'ledger.read'];

function sf(dp) { return path.join(path.dirname(dp), 'grants.json'); }
function load(dp) { return loadStateCached(sf(dp), { grants: {}, seq: 0 }); }
function key(dp) { return loadOrCreateKey(path.join(path.dirname(dp), 'grant-key.pem')); }

export async function handle({ action, body = {}, query = {}, dataPath: dp }) {
  const st = load(dp);
  const k = key(dp);
  if (action === 'health') return { ok: true, service: 'grant', grants: Object.keys(st.grants || {}).length, alg: 'EdDSA' };
  if (action === 'issue') {
    const subject = String(body.subject || '').slice(0, 120);
    if (!subject) return { ok: false, error: 'subject_required' };
    const requested = Array.isArray(body.scope) ? body.scope : String(body.scope || '').split(',');
    const scope = requested.map((s) => String(s).trim()).filter((s) => ALLOWED_SCOPES.includes(s));
    if (!scope.length) return { ok: false, error: 'no_valid_scope', allowed: ALLOWED_SCOPES };
    if (scope.includes('*')) return { ok: false, error: 'wildcard_scope_denied' };
    const ttl = Math.max(30, Math.min(86400, Number(body.ttlSec) || 3600));
    const now = Math.floor(Date.now() / 1000);
    const id = crypto.randomUUID();
    const payload = { jti: id, sub: subject, scope, iat: now, exp: now + ttl, iss: 'agi:grant' };
    const token = signJws(k, payload);
    st.grants[id] = { id, subject, scope, iat: now, exp: now + ttl, revoked: false, createdAt: new Date().toISOString() };
    st.seq = (st.seq || 0) + 1;
    await saveStateGrouped(sf(dp), st);
    return { ok: true, id, token, scope, exp: now + ttl, note: '令牌仅代表显式 scope；撤销即时生效' };
  }
  if (action === 'list') return { ok: true, grants: Object.values(st.grants || {}), count: Object.keys(st.grants || {}).length };
  if (action === 'revoke') {
    const id = String(body.id || '');
    if (!st.grants[id]) return { ok: false, error: 'not_found' };
    st.grants[id].revoked = true;
    await saveStateGrouped(sf(dp), st);
    return { ok: true, id, revoked: true };
  }
  if (action === 'verify' || action === 'evaluate') {
    const v = verifyJws(crypto.createPublicKey(k), body.token);
    if (!v.ok) return { ok: false, error: 'token_invalid', reason: v.error };
    const p = v.payload;
    const g = st.grants[p.jti];
    if (!g || g.revoked) return { ok: false, error: 'grant_revoked_or_missing' };
    if (p.exp < Math.floor(Date.now() / 1000)) return { ok: false, error: 'token_expired' };
    const need = String(body.scope || '');
    if (need && !(p.scope || []).includes(need)) return { ok: false, error: 'scope_denied', need, have: p.scope };
    return { ok: true, id: p.jti, subject: p.sub, scope: p.scope, exp: p.exp };
  }
  return { ok: false, error: 'unknown_action', action };
}

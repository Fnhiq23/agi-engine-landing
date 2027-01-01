// 控制面服务 4/9 · content：内容管线（人格权/多模态/AI 标识）+ 人工审核闸门 + 签名发布清单。
import crypto from 'node:crypto';
import path from 'node:path';
import { loadStateCached, saveStateGrouped } from '../lib/store.mjs';
import { loadOrCreateKey, signJws } from '../lib/crypto.mjs';
import { analyzeContent } from '../lib/moderation.mjs';

export const meta = { name: 'content', version: '1.0.0', description: '人格权检测/AI 标识/多模态审核/人工闸门/签名清单' };
const MAX_DOCS = 300;

function sf(dp) { return path.join(path.dirname(dp), 'content.json'); }
function load(dp) { return loadStateCached(sf(dp), { docs: {}, seq: 0 }); }
function key(dp) { return loadOrCreateKey(path.join(path.dirname(dp), 'content-key.pem')); }

export async function handle({ action, body = {}, query = {}, dataPath: dp }) {
  const st = load(dp);
  if (action === 'health') return { ok: true, service: 'content', docs: Object.keys(st.docs || {}).length, pending: Object.values(st.docs || {}).filter((d) => d.status === 'pending_human').length };
  if (action === 'analyze') {
    return { ok: true, analysis: analyzeContent(body) };
  }
  if (action === 'submit') {
    const a = analyzeContent(body);
    const id = 'cnt_' + crypto.randomBytes(6).toString('hex');
    const doc = {
      id,
      title: String(body.title || '').slice(0, 120),
      textHash: a.contentHash,
      excerpt: String(body.text || '').slice(0, 160),
      status: a.decision === 'blocked' ? 'blocked' : 'pending_human',
      pipeline: a,
      review: null,
      manifest: null,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    st.docs[id] = doc;
    st.seq = (st.seq || 0) + 1;
    const ids = Object.keys(st.docs);
    if (ids.length > MAX_DOCS) delete st.docs[ids[0]];
    await saveStateGrouped(sf(dp), st);
    return { ok: true, id, status: doc.status, decision: a.decision, riskScore: a.riskScore,
      riskLevel: a.riskLevel, aiLabel: a.aiLabel, stages: a.stages,
      gate: { required: true, action: doc.status === 'blocked' ? 'rejected-by-policy' : 'awaiting-human-review' } };
  }
  if (action === 'get') {
    const d = st.docs[String(body.id || query.id || '')];
    return d ? { ok: true, doc: d } : { ok: false, error: 'not_found' };
  }
  if (action === 'list') {
    const list = Object.values(st.docs || {}).sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1)).slice(0, 50);
    return { ok: true, docs: list, count: Object.keys(st.docs || {}).length };
  }
  if (action === 'review') {
    const id = String(body.id || '');
    const d = st.docs[id];
    if (!d) return { ok: false, error: 'not_found' };
    if (d.status === 'blocked') return { ok: false, error: 'blocked_cannot_approve' };
    const decision = body.decision === 'approve' ? 'approved' : (body.decision === 'reject' ? 'rejected' : '');
    if (!decision) return { ok: false, error: 'decision_must_be_approve_or_reject' };
    const reviewer = String(body.reviewer || 'human-reviewer').slice(0, 64);
    const note = String(body.note || '').slice(0, 200);
    const now = new Date().toISOString();
    d.status = decision;
    d.review = { decision, reviewer, note, at: now };
    d.updatedAt = now;
    if (decision === 'approved') {
      const k = key(dp);
      d.approvalToken = signJws(k, { jti: id, sub: 'content:' + id, scope: ['content.publish'], contentHash: d.textHash,
        iat: Math.floor(Date.now() / 1000), exp: Math.floor(Date.now() / 1000) + 3600 });
    }
    await saveStateGrouped(sf(dp), st);
    return { ok: true, id, status: d.status, review: d.review, approvalToken: d.approvalToken || null };
  }
  if (action === 'publish') {
    const id = String(body.id || '');
    const d = st.docs[id];
    if (!d) return { ok: false, error: 'not_found' };
    if (d.status !== 'approved') {
      return { ok: false, error: d.status === 'blocked' ? 'blocked_by_policy' : 'human_gate_not_approved', status: d.status };
    }
    // v5.26：人工审核通过仅 1 小时内有效（与 approvalToken.exp 对齐），过期必须重新审核
    const approvedAt = d.review && d.review.at ? Date.parse(d.review.at) : NaN;
    if (!Number.isFinite(approvedAt) || Date.now() - approvedAt > 3600 * 1000) {
      return { ok: false, error: 'approval_expired', hint: '人工审核通过超过 1 小时，请重新审核后再发布' };
    }
    const k = key(dp);
    const manifest = {
      schema: 'agi-content-manifest/1',
      id: d.id,
      title: d.title,
      contentHash: d.textHash,
      aiGenerated: true,
      aiLabel: d.pipeline.aiLabel,
      humanGate: d.review,
      publishedAt: new Date().toISOString(),
      issuer: 'did:agi:content-service',
      honestNote: '签名清单用于本机/平台内来源追溯；不等同 C2PA 联盟认证或法律确权。',
    };
    const jws = signJws(k, manifest);
    d.manifest = manifest;
    d.publishSignature = jws;
    d.status = 'published';
    d.updatedAt = new Date().toISOString();
    await saveStateGrouped(sf(dp), st);
    return { ok: true, id, status: 'published', manifest, signature: jws };
  }
  if (action === 'verify-manifest') {
    const jws = String(body.signature || '');
    const parts = jws.split('.');
    if (parts.length !== 3) return { ok: false, error: 'bad_signature' };
    let ok = false, payload = null;
    try {
      const pub = crypto.createPublicKey(key(dp));
      ok = crypto.verify(null, Buffer.from(parts[0] + '.' + parts[1]), pub, Buffer.from(parts[2], 'base64url'));
      if (ok) {
        payload = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf8'));
        if (!payload || typeof payload !== 'object') ok = false;
      }
    } catch (e) { ok = false; }
    if (!ok) return { ok: false, error: 'bad_signature' };
    return { ok: true, payload };
  }
  return { ok: false, error: 'unknown_action', action };
}

// 平台控制面 HTTP 入口：/api/cp/*、/api/mcp、/metrics、/sbom.json、/build-attestation.json。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { ControlPlane, SERVICE_NAMES } from './service-host.mjs';
import { Metrics } from './metrics.mjs';

// v5.30：事件循环延迟手动采样（本 Node 版本 histogram 无 mean()；采样法与 prom-client eventLoopLag 同源）
//   每 5s 调度一次 1s 定时器，实际延迟-1000ms 即本样本 lag；保留最近 12 个样本求均值
const _LAG_SAMPLES = [];
function _sampleLoopLag() {
  const t0 = process.hrtime.bigint();
  setTimeout(() => {
    try {
      _LAG_SAMPLES.push(Math.max(0, Number(process.hrtime.bigint() - t0) / 1e6 - 1000));
      if (_LAG_SAMPLES.length > 12) _LAG_SAMPLES.shift();
    } catch (e) {}
  }, 1000).unref();
}
setInterval(_sampleLoopLag, 5000).unref();
_sampleLoopLag();
function loopLagMs() {
  return _LAG_SAMPLES.length ? Math.round(_LAG_SAMPLES.reduce((a, b) => a + b, 0) / _LAG_SAMPLES.length) : null;
}
import { MCP_TOOLS, callMcpTool, jsonRpcOk, jsonRpcErr } from './mcp-tools.mjs';
import {
  createKms, tokenFingerprint, sealedPath, legacyTokenPath, kekPrevPath,
  atomicWriteFile, shredFile, rotateLocalKekFiles,
} from './lib/kms.mjs';
import {
  SIG_HEADERS, normalizePublicKeyPem, keyIdFromPem, verifyAdminRequest,
} from './lib/adminsign.mjs';

function jr(obj, status = 200, extraHeaders) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: Object.assign({
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      'x-content-type-options': 'nosniff',
      'referrer-policy': 'no-referrer',
    }, extraHeaders || {}),
  });
}

function hget(h, name) {
  if (!h) return '';
  if (typeof h.get === 'function') return h.get(name) || '';
  const v = h[name] != null ? h[name] : h[name.toLowerCase()];
  return typeof v === 'string' ? v : '';
}
function clampInt(v, lo, hi, dflt) {
  const n = parseInt(v, 10);
  if (!Number.isFinite(n)) return dflt;
  return Math.max(lo, Math.min(hi, n));
}

export function createPlatform({ dataDir, rootDir }) {
  const metrics = new Metrics();
  const cp = new ControlPlane({ dataDir, rootDir });
  let healthCache = { at: 0, data: null };

  // ---- v5.19 管理令牌 / v5.20 KMS 封装 / v5.21 Ed25519 签名 + 短时会话 + 主密钥轮换 ----
  let adminToken = null;
  let adminTokenSource = 'none';
  let adminTokenOrigin = 'none';
  let adminTokenRotatedAt = null;
  let adminInitError = null;
  let kms = null;
  let kmsProvider = 'none';
  let kmsKeyId = null;
  let kmsKeySource = null;

  const SEALED_FILE = sealedPath(dataDir);
  const LEGACY_FILE = legacyTokenPath(dataDir);
  const KEYS_FILE = path.join(dataDir, 'admin-keys.json');
  const AUDIT_FILE = path.join(dataDir, 'admin-audit.jsonl');
  const SESSION_TTL_SEC = clampInt(process.env.AGI_ADMIN_SESSION_TTL_SEC, 30, 3600, 900);
  const LOCK_FAIL_MAX = 10;
  const LOCK_WINDOW_MS = 60 * 1000;
  const LOCK_MS = 120 * 1000;

  const adminKeys = new Map(); // keyId -> {id,label,publicKeyPem,createdAt,lastUsedAt}
  const sessions = new Map(); // sessionToken -> {createdAt,expiresAt,label}
  const nonceCache = new Map(); // keyId:nonce -> expiresAtMs
  const failBuckets = new Map(); // ip -> {count, firstAt, lockedUntil}

  function loadKeys() {
    try {
      const j = JSON.parse(fs.readFileSync(KEYS_FILE, 'utf8'));
      for (const k of (j.keys || [])) {
        if (k && k.id && k.publicKeyPem) {
          adminKeys.set(k.id, { id: k.id, label: k.label || 'key', publicKeyPem: k.publicKeyPem, createdAt: k.createdAt || null, lastUsedAt: k.lastUsedAt || null });
        }
      }
    } catch (e) {}
  }
  function persistKeys() {
    try {
      fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 });
      atomicWriteFile(KEYS_FILE, JSON.stringify({ v: 1, keys: Array.from(adminKeys.values()) }, null, 2) + '\n', 0o600);
    } catch (e) {}
  }
  function lookupPublicKey(id) {
    const k = adminKeys.get(id);
    return k ? k.publicKeyPem : null;
  }

  function clientIp(req) {
    const h = req.headers || {};
    const real = String(hget(h, 'x-real-ip') || '').trim();
    const xffParts = String(hget(h, 'x-forwarded-for') || '').split(',').map((x) => x.trim()).filter(Boolean);
    // v5.25：XFF 首项由客户端自填、可伪造；优先取网关覆盖写入的 x-real-ip，
    // 其次取 XFF 最右一跳（离本服务最近的代理追加项），最后回退 socket 地址。
    const xff = xffParts.length ? xffParts[xffParts.length - 1] : '';
    const sock = (req.socket && (req.socket.remoteAddress || '')) || '';
    return (real || xff || sock || 'unknown').slice(0, 64);
  }
  function auditAdmin(event, req, url, extra) {
    try {
      fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 });
      try {
        const st = fs.statSync(AUDIT_FILE);
        if (st.size > 2 * 1024 * 1024) fs.renameSync(AUDIT_FILE, AUDIT_FILE + '.1');
      } catch (e) {}
      const rec = Object.assign({ ts: new Date().toISOString(), event, ip: clientIp(req), method: req.method, path: url ? url.pathname : '' }, extra || {});
      fs.appendFileSync(AUDIT_FILE, JSON.stringify(rec) + '\n', { mode: 0o600 });
      try { fs.chmodSync(AUDIT_FILE, 0o600); } catch (e) {}
    } catch (e) {}
  }
  function getLock(ip) {
    const b = failBuckets.get(ip);
    if (!b) return null;
    const now = Date.now();
    if (b.lockedUntil && b.lockedUntil > now) return b;
    if (b.lockedUntil && b.lockedUntil <= now) { failBuckets.delete(ip); return null; }
    if (now - b.firstAt > LOCK_WINDOW_MS) { failBuckets.delete(ip); return null; }
    return null;
  }
  function recordFail(ip) {
    const now = Date.now();
    // v5.25：伪造大量不同 IP 会让 failBuckets 无界增长；超过上限先清理已过期/已解锁桶
    if (failBuckets.size > 4096) {
      for (const [k, v] of failBuckets) {
        if (failBuckets.size <= 2048) break;
        if (!v.lockedUntil || v.lockedUntil <= now) failBuckets.delete(k);
      }
    }
    let b = failBuckets.get(ip);
    if (!b || now - b.firstAt > LOCK_WINDOW_MS) b = { count: 0, firstAt: now, lockedUntil: 0 };
    b.count += 1;
    if (b.count >= LOCK_FAIL_MAX) b.lockedUntil = now + LOCK_MS;
    failBuckets.set(ip, b);
    return b;
  }
  function clearFails(ip) { failBuckets.delete(ip); }

  function pruneSessions() {
    const now = Date.now();
    for (const [k, v] of sessions) if (v.expiresAt <= now) sessions.delete(k);
  }
  function createSession(label, ttlSec) {
    pruneSessions();
    const ttl = clampInt(ttlSec, 5, 3600, SESSION_TTL_SEC);
    const token = 'ags_' + crypto.randomBytes(24).toString('hex');
    const now = Date.now();
    sessions.set(token, { createdAt: now, expiresAt: now + ttl * 1000, label: String(label || 'session').slice(0, 64) });
    if (sessions.size > 512) {
      for (const [k, v] of sessions) {
        if (sessions.size <= 512) break;
        if (v.expiresAt <= now) sessions.delete(k);
      }
    }
    return { session: token, ttlSec: ttl, expiresAt: new Date(now + ttl * 1000).toISOString() };
  }
  function verifySession(token) {
    const now = Date.now();
    const s = sessions.get(token);
    if (s && s.expiresAt <= now) { sessions.delete(token); pruneSessions(); return { ok: false, code: 'admin_session_expired' }; }
    pruneSessions();
    if (!sessions.has(token)) return { ok: false, code: 'admin_session_invalid' };
    return { ok: true, code: 'ok' };
  }

  function persistSealed(blob) {
    fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 });
    atomicWriteFile(SEALED_FILE, JSON.stringify(blob) + '\n', 0o600);
  }

  const readyPromise = (async () => {
    loadKeys();
    // v5.22：vault-transit 依赖本机 Vault 进程，可能比 Node 晚就绪；远程 KMS 初始化失败时在 30s 内重试，
    // 避免启动竞态把管理面永久打成 fail-closed。local-kek 仍是一次性判定（失败即 fail-closed）。
    const _provRaw = String(process.env.AGI_KMS_PROVIDER || '').toLowerCase();
    const _remoteKms = /vault|aws|aliyun|alicloud/.test(_provRaw) || !!process.env.AGI_KMS_URL
      || (() => { try { return fs.existsSync(path.join(dataDir, '..', 'vault', 'token')); } catch (e) { return false; } })();
    const _kmsDeadline = Date.now() + (_remoteKms ? 30000 : 0);
    for (;;) {
    try {
      kms = createKms({ dataDir, env: process.env });
      kmsProvider = kms.provider;
      kmsKeyId = kms.keyId || null;
      kmsKeySource = kms.keySource || null;
      if (kms.provider === 'env') {
        if (kms.available) {
          adminToken = kms.directToken;
          adminTokenSource = 'env';
          adminTokenOrigin = 'env';
        } else {
          adminInitError = kms.reason || 'env_token_missing';
        }
        return;
      }
      if (!kms.available) throw new Error(kms.reason || 'kms_unavailable');
      if (fs.existsSync(SEALED_FILE)) {
        const blob = JSON.parse(fs.readFileSync(SEALED_FILE, 'utf8'));
        const pt = await kms.unwrap(blob);
        const t = pt.toString('utf8').trim();
        if (t.length < 16) throw new Error('sealed_token_too_short');
        try { fs.chmodSync(SEALED_FILE, 0o600); } catch (e) {}
        adminToken = t;
        adminTokenSource = 'kms:' + kms.provider;
        adminTokenOrigin = 'sealed';
        adminTokenRotatedAt = blob.rotatedAt || null;
        // 若 sealed 已使用当前主密钥加密，说明上次主密钥轮换成功，清理回退密钥
        if (kms.provider === 'local-kek' && blob.keyId === kms.keyId) {
          try { const pf = kekPrevPath(dataDir); if (fs.existsSync(pf)) shredFile(pf); } catch (e) {}
        }
        return;
      }
      // 迁移：旧版明文 admin-token 文件 → KMS 封装 → 覆盖擦除明文
      let t = '';
      let origin = 'generated';
      if (fs.existsSync(LEGACY_FILE)) {
        try {
          const old = fs.readFileSync(LEGACY_FILE, 'utf8').trim();
          if (old.length >= 16) { t = old; origin = 'migrated'; }
        } catch (e) {}
      }
      if (!t) t = crypto.randomBytes(32).toString('hex');
      const blob = await kms.wrap(Buffer.from(t, 'utf8'));
      persistSealed(blob);
      if (fs.existsSync(LEGACY_FILE)) shredFile(LEGACY_FILE);
      adminToken = t;
      adminTokenSource = 'kms:' + kms.provider;
      adminTokenOrigin = origin;
      if (origin === 'generated') {
        console.log('[controlplane] admin token generated and sealed via ' + kms.provider + ' (plaintext never written to disk; retrieve via platform/admin-token.mjs export)');
      } else {
        console.log('[controlplane] legacy plaintext admin token sealed via ' + kms.provider + ' and removed');
      }
    } catch (e) {
      adminToken = null;
      adminTokenSource = 'none';
      adminInitError = String((e && e.message) || e).slice(0, 80);
      if (_remoteKms && Date.now() < _kmsDeadline) {
        await new Promise((r) => setTimeout(r, 400));
        adminInitError = null;
        continue;
      }
      console.error('[controlplane] admin token init failed (fail-closed): ' + adminInitError);
    }
    return;
    }
  })();

  function presentedToken(req) {
    const h = req.headers || {};
    let v = String(hget(h, 'x-agi-admin-token') || '').trim();
    if (!v) v = String(hget(h, 'authorization') || '').replace(/^Bearer\s+/i, '').trim();
    return v;
  }
  function tokenOk(v) {
    if (!adminToken || !v) return false;
    // 先做定长摘要再比较，避免长度侧信道
    const a = crypto.createHash('sha256').update(v).digest();
    const b = crypto.createHash('sha256').update(adminToken).digest();
    try { return crypto.timingSafeEqual(a, b); } catch (e) { return false; }
  }
  const PUBLIC_GET = new Set(['/api/cp/health', '/sbom.json', '/build-attestation.json']);
  function assetsManifest() {
    const dir = process.env.AGI_PRIVATE_ASSETS || path.join(process.cwd(), 'private-assets');
    try { return JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8')); } catch (e) { return null; }
  }

  // v5.25：按 spec/errors.json 登记的 http 状态映射，授权/权限类错误返回 403 而非一律 400
  const CP_403 = new Set(['forbidden', 'scope_denied', 'wildcard_scope_denied', 'grant_revoked_or_missing']);
  const CP_404 = new Set(['not_found', 'unknown_service', 'key_not_found', 'device_not_found_or_revoked']);
  const CP_401 = new Set(['token_invalid', 'token_expired', 'admin_token_required', 'admin_signature_required']);
  const CP_409 = new Set(['too_many_keys', 'rekey_provider_unsupported', 'rotation_managed_externally', 'kms_master_key_injected_immutable']);
  const CP_429 = new Set(['too_many_attempts']);
  const CP_503 = new Set(['service_unavailable', 'kms_unavailable', 'admin_token_unavailable']);
  const CP_507 = new Set(['quota_exceeded']);
  function cpStatusFor(r) {
    if (!r || r.ok !== false) return 200;
    const e = String(r.error || '');
    // v5.26：服务内部状态损坏/读取失败按 503 暴露（错误串含文件名与备份信息，不做精确集合匹配）
    if (e.startsWith('state_corrupt') || e.startsWith('state_read_failed') || e.startsWith('state_write_failed')) return 503;
    if (CP_404.has(e)) return 404;
    if (CP_403.has(e)) return 403;
    if (CP_401.has(e)) return 401;
    if (CP_409.has(e)) return 409;
    if (CP_429.has(e)) return 429;
    if (CP_503.has(e)) return 503;
    if (CP_507.has(e)) return 507;
    if (e === 'service_timeout') return 504;
    return 400;
  }

  async function callSvc(service, action, body = {}, query = {}, timeoutMs) {
    const b = Object.assign({}, body || {});
    if (service === 'observability' && action === 'slo') {
      b.samples = metrics.samples;
      b.metricsSummary = metrics.summary();
    }
    if (service === 'observability' && action === 'traces') b.samples = metrics.samples;
    const t = timeoutMs || (action === 'attestation' || action === 'sbom' ? 20000 : 9000);
    const r = await cp.call(service, action, b, query, t);
    metrics.inc('cp_' + service + '_' + action);
    return r;
  }

  function tokenMeta() {
    return {
      adminProtected: !!adminToken,
      adminTokenSource,
      adminTokenOrigin,
      adminTokenFingerprint: adminToken ? tokenFingerprint(adminToken) : null,
      adminTokenRotatedAt,
      kms: {
        provider: kmsProvider,
        keyId: kmsKeyId,
        keySource: kmsKeySource,
        sealedFile: 'admin-token.sealed',
        remote: !!(kms && kms.remote),
        error: adminInitError,
      },
      adminSigning: {
        enabled: true,
        schemes: ['bearer', 'ed25519', 'session'],
        keys: adminKeys.size,
        sessions: sessions.size,
        sessionTtlSec: SESSION_TTL_SEC,
        sigSkewSec: 300,
      },
    };
  }

  async function aggregateHealth(force) {
    await readyPromise;
    if (!force && healthCache.data && Date.now() - healthCache.at < 2000) return healthCache.data;
    // v5.25：并行健康探测（原先串行，最坏 9 x 4s 超时阻塞 health 接口）
    const services = await Promise.all(SERVICE_NAMES.map(async (n) => {
      const proc = cp.procs.get(n);
      let h;
      try { h = await cp.call(n, 'health', {}, {}, 4000); } catch (e) { h = { ok: false, error: 'health_probe_failed' }; }
      return { name: n, health: h, worker: proc ? proc.status() : null };
    }));
    const up = services.filter((s) => s.health && s.health.ok).length;
    // v5.24：公开健康面不回传完整路由表（探测路径可能暴露内部文件与攻击痕迹）；明细只在受保护的 /metrics
    const ms = metrics.summary();
    const data = Object.assign({
      ok: up === SERVICE_NAMES.length,
      architecture: 'in-process worker_threads control plane (9 isolated services)',
      serviceCount: SERVICE_NAMES.length,
      up,
      services,
      metrics: { samples: ms.samples, uptimeSec: ms.uptimeSec },
      generatedAt: new Date().toISOString(),
    }, tokenMeta());
    healthCache = { at: Date.now(), data };
    return data;
  }

  async function rotateAdminToken(req, url) {
    if (!adminToken) return jr({ ok: false, error: 'admin_token_unavailable' }, 503);
    if (kmsProvider === 'env') {
      return jr({ ok: false, error: 'rotation_managed_externally', hint: '令牌由外部密钥管理系统注入，请在 KMS/Secret Manager 侧轮换后重启服务' }, 409);
    }
    if (!kms || !kms.available) return jr({ ok: false, error: 'kms_unavailable' }, 503);
    const t = crypto.randomBytes(32).toString('hex');
    const now = new Date().toISOString();
    let blob;
    try {
      blob = await kms.wrap(Buffer.from(t, 'utf8'));
    } catch (e) {
      // v5.26 混沌加固：Vault/KMS 不可达时 wrap 抛错原先未捕获 → 500 internal_error 且无审计；
      // 现明确返回 503 kms_unavailable 并记审计，令牌保持不变（fail-closed）
      auditAdmin('token_rotate_fail', req, url, { detail: String((e && e.message) || e).slice(0, 60) });
      return jr({ ok: false, error: 'kms_unavailable', hint: 'KMS/Vault 不可用，管理令牌未变更；恢复后重试' }, 503);
    }
    try {
      blob.rotatedAt = now;
      persistSealed(blob);
    } catch (e) {
      auditAdmin('token_rotate_fail', req, url, { detail: 'persist_failed' });
      return jr({ ok: false, error: 'rotate_persist_failed' }, 500);
    }
    adminToken = t;
    adminTokenSource = 'kms:' + kms.provider;
    adminTokenOrigin = 'rotated';
    adminTokenRotatedAt = now;
    sessions.clear();
    healthCache = { at: 0, data: null };
    auditAdmin('token_rotate', req, url, { fingerprint: tokenFingerprint(t) });
    return jr({
      ok: true, token: t, fingerprint: tokenFingerprint(t), rotatedAt: now,
      note: '新令牌仅在本响应返回一次，请立即更新调用方；旧令牌与历史会话已失效',
    });
  }

  async function rekeyAdminKek(req, url) {
    if (kmsProvider !== 'local-kek') {
      return jr({ ok: false, error: 'rekey_provider_unsupported', hint: '仅 local-kek 支持服务内主密钥轮换；env / vault-transit 请在外部 KMS 侧轮换' }, 409);
    }
    if (String(process.env.AGI_KMS_MASTER_KEY || '').trim()) {
      return jr({ ok: false, error: 'kms_master_key_injected_immutable', hint: 'AGI_KMS_MASTER_KEY 由环境注入，请在外部更新后重启' }, 409);
    }
    if (!adminToken || !kms || !kms.available) return jr({ ok: false, error: 'kms_unavailable' }, 503);
    try {
      let prevRotatedAt = null;
      try { prevRotatedAt = JSON.parse(fs.readFileSync(SEALED_FILE, 'utf8')).rotatedAt || null; } catch (e) {}
      const ids = rotateLocalKekFiles(dataDir);
      const kmsNew = createKms({
        dataDir,
        env: Object.assign({}, process.env, { AGI_KMS_PROVIDER: 'local-kek', AGI_KMS_MASTER_KEY: '' }),
        allowGenerateKey: false,
      });
      if (!kmsNew.available || kmsNew.keyId !== ids.newKeyId) throw new Error('kms_rekey_init_failed');
      const blob = await kmsNew.wrap(Buffer.from(adminToken, 'utf8'));
      if (prevRotatedAt) blob.rotatedAt = prevRotatedAt;
      blob.rekeyedAt = new Date().toISOString();
      persistSealed(blob);
      kms = kmsNew;
      kmsKeyId = kmsNew.keyId;
      kmsKeySource = kmsNew.keySource;
      healthCache = { at: 0, data: null };
      auditAdmin('kms_rekey', req, url, { oldKeyId: ids.oldKeyId, newKeyId: ids.newKeyId });
      return jr({
        ok: true, oldKeyId: ids.oldKeyId, newKeyId: ids.newKeyId, rekeyedAt: blob.rekeyedAt,
        note: '主密钥已轮换并用新 KEK 重新封装密文；旧 KEK 仅作崩溃回退，下次启动确认后擦除；管理令牌本身不变',
      });
    } catch (e) {
      auditAdmin('kms_rekey_fail', req, url, { detail: String((e && e.message) || e).slice(0, 60) });
      return jr({ ok: false, error: 'rekey_failed' }, 500);
    }
  }

  async function handle(req, url) {
    await readyPromise;
    const p = url.pathname;
    // 拒绝 query 中的管理令牌（会落入访问日志/代理日志/Referer）
    if (url.searchParams.has('admin_token')) {
      return jr({ ok: false, error: 'token_in_query_rejected', hint: '管理令牌只能通过 x-agi-admin-token / Authorization Bearer / Ed25519 签名 / 会话头传递' }, 400);
    }
    const isPublic = req.method === 'GET' && PUBLIC_GET.has(p);
    let rawBody = null;
    let authVia = 'public';

    if (!isPublic) {
      const ip = clientIp(req);
      const lock = getLock(ip);
      if (lock) {
        const retry = Math.max(1, Math.ceil((lock.lockedUntil - Date.now()) / 1000));
        return jr({ ok: false, error: 'too_many_attempts', retryAfterSec: retry, hint: '认证失败次数过多，请稍后重试' }, 429, { 'retry-after': String(retry) });
      }
      const h = req.headers || {};
      const signedPresent = !!(hget(h, SIG_HEADERS.key) || hget(h, SIG_HEADERS.sig));
      const sessionTok = String(hget(h, SIG_HEADERS.session) || '').trim();
      let result = { ok: false, code: 'admin_token_required' };
      authVia = 'token';

      if (signedPresent) {
        authVia = 'signature';
        if (req.method !== 'GET' && req.method !== 'HEAD') {
          try { rawBody = await req.text(); } catch (e) { rawBody = ''; }
          if (rawBody && Buffer.byteLength(rawBody, 'utf8') > 4 * 1024 * 1024) return jr({ ok: false, error: 'payload_too_large' }, 413);
        }
        result = verifyAdminRequest({
          method: req.method, pathname: p, body: rawBody || '', headers: h,
          lookupPublicKey, nowSec: Math.floor(Date.now() / 1000),
        });
        if (result.ok) {
          const nkey = result.keyId + ':' + result.nonce;
          const nowMs = Date.now();
          // v5.26：每次成功验签都清理过期 nonce，并设 8192 硬上限（防高并发签名把内存打满）
          if (nonceCache.size > 1024) { for (const [k, v] of nonceCache) if (v <= nowMs) nonceCache.delete(k); }
          while (nonceCache.size >= 8192) { const k0 = nonceCache.keys().next().value; nonceCache.delete(k0); }
          if (nonceCache.has(nkey)) result = { ok: false, code: 'admin_signature_replayed' };
          else nonceCache.set(nkey, nowMs + 600000);
        }
      } else if (sessionTok) {
        authVia = 'session';
        const s = verifySession(sessionTok);
        result = s.ok ? { ok: true, code: 'ok' } : s;
      } else {
        authVia = 'token';
        result = tokenOk(presentedToken(req)) ? { ok: true, code: 'ok' } : { ok: false, code: 'admin_token_required' };
      }

      if (!result.ok) {
        recordFail(ip);
        auditAdmin('auth_fail', req, url, { code: result.code, via: authVia });
        const hints = {
          admin_token_required: 'send x-agi-admin-token header, Authorization: Bearer, Ed25519 signed headers, or x-agi-admin-session',
          admin_signature_required: 'need x-agi-admin-key/timestamp/nonce/signature headers',
          admin_signature_expired: 'timestamp skew exceeds 300s',
          admin_signature_replayed: 'nonce already used within 10 minutes',
          admin_signature_invalid: 'signature verification failed',
          admin_key_unknown: 'public key id not registered (register via /api/cp/admin/keys/register)',
          admin_session_invalid: 'session token invalid (mint via /api/cp/admin/session or admin-key login)',
          admin_session_expired: 'session expired, mint a new one',
        };
        return jr({ ok: false, error: result.code, hint: hints[result.code] || 'authentication failed' }, 401);
      }
      clearFails(ip);
    }

    async function parseBody() {
      if (rawBody !== null) {
        try { return { ok: true, body: rawBody ? JSON.parse(rawBody) : {} }; }
        catch (e) { return { ok: false, status: 400, error: 'bad_json' }; }
      }
      try {
        const t = await req.text();
        if (t && Buffer.byteLength(t, 'utf8') > 4 * 1024 * 1024) return { ok: false, status: 413, error: 'payload_too_large' };
        return { ok: true, body: t ? JSON.parse(t) : {} };
      } catch (e) { return { ok: false, status: 400, error: 'bad_json' }; }
    }

    if (p === '/api/cp/health' && req.method === 'GET') {
      return jr(await aggregateHealth(false));
    }
    if (p === '/api/cp/admin/rotate' && req.method === 'POST') {
      return rotateAdminToken(req, url);
    }
    if (p === '/api/cp/admin/rekey' && req.method === 'POST') {
      return rekeyAdminKek(req, url);
    }
    if (p === '/api/cp/admin/session' && req.method === 'POST') {
      const pb = await parseBody();
      if (!pb.ok) return jr({ ok: false, error: pb.error }, pb.status);
      const body = pb.body || {};
      const s = createSession(body.label || authVia, body.ttlSec);
      auditAdmin('session_issue', req, url, { via: authVia, label: String(body.label || authVia).slice(0, 32), ttlSec: s.ttlSec });
      return jr({ ok: true, session: s.session, ttlSec: s.ttlSec, expiresAt: s.expiresAt, note: '短时会话仅保存在服务端内存，重启/轮换令牌即失效；请放入 x-agi-admin-session 头' });
    }
    if (p === '/api/cp/admin/keys' && req.method === 'GET') {
      const keys = Array.from(adminKeys.values()).map((k) => ({ id: k.id, label: k.label, createdAt: k.createdAt, lastUsedAt: k.lastUsedAt }));
      return jr({ ok: true, count: keys.length, keys, note: '服务端只保存公钥' });
    }
    if (p === '/api/cp/admin/keys/register' && req.method === 'POST') {
      const pb = await parseBody();
      if (!pb.ok) return jr({ ok: false, error: pb.error }, pb.status);
      const body = pb.body || {};
      let pem = '';
      try { pem = normalizePublicKeyPem(body.publicKey); } catch (e) { return jr({ ok: false, error: 'invalid_public_key', detail: String((e && e.message) || e).slice(0, 60) }, 400); }
      const id = keyIdFromPem(pem);
      if (!adminKeys.has(id) && adminKeys.size >= 32) return jr({ ok: false, error: 'too_many_keys' }, 409);
      const rec = { id, label: String(body.label || 'key').slice(0, 64), publicKeyPem: pem, createdAt: new Date().toISOString(), lastUsedAt: null };
      adminKeys.set(id, rec);
      persistKeys();
      healthCache = { at: 0, data: null };
      auditAdmin('key_register', req, url, { keyId: id, label: rec.label });
      return jr({ ok: true, key: { id: rec.id, label: rec.label, createdAt: rec.createdAt }, note: '服务端只保存公钥；私钥请留在调用方' });
    }
    if (p === '/api/cp/admin/keys/revoke' && req.method === 'POST') {
      const pb = await parseBody();
      if (!pb.ok) return jr({ ok: false, error: pb.error }, pb.status);
      const id = String((pb.body || {}).id || '');
      if (!adminKeys.has(id)) return jr({ ok: false, error: 'key_not_found' }, 404);
      adminKeys.delete(id);
      persistKeys();
      for (const k of Array.from(nonceCache.keys())) if (k.startsWith(id + ':')) nonceCache.delete(k);
      healthCache = { at: 0, data: null };
      auditAdmin('key_revoke', req, url, { keyId: id });
      return jr({ ok: true, revoked: id });
    }
    if (p === '/api/cp/assets' && req.method === 'GET') {
      const man = assetsManifest();
      return jr({ ok: true, note: '核心资产由服务端私有卷持有，不随公开仓库分发', manifest: man });
    }
    if (p === '/metrics' && req.method === 'GET') {
      // v5.30：进程级指标——uptime/RSS/heap/事件循环延迟（大厂 SLO 排障基线）
      const mu = process.memoryUsage();
      const lag = loopLagMs();
      const procBlock = [
        '# HELP process_uptime_seconds Process uptime in seconds',
        '# TYPE process_uptime_seconds gauge',
        'process_uptime_seconds ' + Math.round(process.uptime()),
        '# HELP process_resident_memory_bytes Resident memory size in bytes',
        '# TYPE process_resident_memory_bytes gauge',
        'process_resident_memory_bytes ' + mu.rss,
        '# HELP nodejs_heap_used_bytes V8 heap used bytes',
        '# TYPE nodejs_heap_used_bytes gauge',
        'nodejs_heap_used_bytes ' + mu.heapUsed,
        '# HELP nodejs_eventloop_lag_milliseconds Mean event loop lag in ms (minute window)',
        '# TYPE nodejs_eventloop_lag_milliseconds gauge',
        'nodejs_eventloop_lag_milliseconds ' + (lag == null ? 'NaN' : lag),
        '',
      ].join('\n');
      return new Response(metrics.prometheus() + procBlock, { status: 200, headers: {
        'content-type': 'text/plain; version=0.0.4; charset=utf-8', 'cache-control': 'no-store' } });
    }
    if (p === '/sbom.json' && req.method === 'GET') {
      const r = await callSvc('gateway', 'sbom', {});
      return jr(r, r && r.ok ? 200 : 500);
    }
    if (p === '/build-attestation.json' && req.method === 'GET') {
      const r = await callSvc('gateway', 'attestation', {});
      return jr(r, r && r.ok ? 200 : 500);
    }
    if (p === '/api/mcp') {
      if (req.method !== 'POST') return jr({ ok: false, error: 'method_not_allowed' }, 405);
      let msg;
      if (rawBody !== null) {
        try { msg = rawBody ? JSON.parse(rawBody) : {}; } catch (e) { return jr(jsonRpcErr(null, -32700, 'parse_error')); }
      } else {
        try { msg = await req.json(); } catch (e) { return jr(jsonRpcErr(null, -32700, 'parse_error')); }
      }
      if (Array.isArray(msg)) {
        const out = [];
        for (const m of msg) { const r = await handleMcp(m); if (r) out.push(r); }
        return jr(out);
      }
      const r = await handleMcp(msg);
      return jr(r || { jsonrpc: '2.0', id: null, result: {} });
    }
    if (p.startsWith('/api/cp/')) {
      const rest = p.slice('/api/cp/'.length).split('/').filter(Boolean);
      const svc = rest[0], action = rest.slice(1).join('/') || (req.method === 'GET' ? 'health' : '');
      if (!svc || !SERVICE_NAMES.includes(svc)) return jr({ ok: false, error: 'unknown_service', service: svc }, 404);
      let body = {};
      if (req.method === 'POST' || req.method === 'PUT') {
        const pb = await parseBody();
        if (!pb.ok) return jr({ ok: false, error: pb.error }, pb.status);
        body = pb.body;
      }
      const query = {};
      for (const [k, v] of url.searchParams.entries()) query[k] = v;
      const r = await callSvc(svc, action || 'health', body, query);
      return jr(r, cpStatusFor(r));
    }
    return null;
  }

  async function handleMcp(msg) {
    if (!msg || typeof msg !== 'object') return jsonRpcErr(null, -32600, 'invalid_request');
    const id = msg.id;
    const m = msg.method;
    if (m === 'initialize') return jsonRpcOk(id, { protocolVersion: '2024-11-05',
      capabilities: { tools: { listChanged: false } }, serverInfo: { name: 'agi-engine-platform', version: '1.0.0' } });
    if (m === 'notifications/initialized' || m === 'notifications/cancelled') return null;
    if (m === 'ping') return jsonRpcOk(id, {});
    if (m === 'tools/list') return jsonRpcOk(id, { tools: MCP_TOOLS });
    if (m === 'tools/call') {
      const name = msg.params && msg.params.name;
      const args = (msg.params && msg.params.arguments) || {};
      try {
        const out = await callMcpTool(name, args, (svc, action, body) => callSvc(svc, action, body));
        return jsonRpcOk(id, { content: [{ type: 'text', text: JSON.stringify(out) }], isError: !!(out && out.ok === false) });
      } catch (e) {
        return jsonRpcOk(id, { content: [{ type: 'text', text: JSON.stringify({ ok: false, error: String(e && e.message || e) }) }], isError: true });
      }
    }
    return jsonRpcErr(id, -32601, 'method_not_found');
  }

  return {
    handle, metrics, cp, callSvc, aggregateHealth, ready: readyPromise,
    tokenMeta,
    shutdown() { cp.stop(); },
  };
}

// v5.20 管理令牌的密钥管理（KMS）抽象层。
// 目标：admin token 明文不落盘、不进日志、不进公开仓；静态只保存由 KMS 封装的密文。
//
// provider:
//   - env          : 由外部密钥管理系统（KMS / Secret Manager / Vault 注入环境变量）直接提供 AGI_ADMIN_TOKEN
//   - local-kek    : 本地 KEK（AES-256-GCM）+ 信封加密，KEK 来自 AGI_KMS_MASTER_KEY 或 0600 文件 kms-master.key
//   - vault-transit: HashiCorp Vault Transit 兼容 HTTP KMS（AGI_KMS_URL / AGI_KMS_TOKEN / AGI_KMS_KEY）
//
// 诚实边界：local-kek 是单机文件级 KEK（0600），不是云 HSM；vault-transit 仅为协议适配器，
// 需运维者提供真实的 Vault/KMS 服务；均不改变"持有服务端文件系统即可解封"的本地信任模型。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const SEAL_VERSION = 1;
const AAD = Buffer.from('agi-admin-token:v1', 'utf8');
const SEALED_NAME = 'admin-token.sealed';
const LEGACY_NAME = 'admin-token';
const KEK_NAME = 'kms-master.key';

function b64(buf) { return Buffer.from(buf).toString('base64'); }
function unb64(s) { return Buffer.from(String(s), 'base64'); }

export function tokenFingerprint(token) {
  return crypto.createHash('sha256').update(String(token)).digest('hex').slice(0, 8);
}

export function sealedPath(dataDir) { return path.join(dataDir, SEALED_NAME); }
export function legacyTokenPath(dataDir) { return path.join(dataDir, LEGACY_NAME); }
export function kekPath(dataDir) { return path.join(dataDir, KEK_NAME); }
export function kekPrevPath(dataDir) { return path.join(dataDir, KEK_NAME + '.prev'); }

export function atomicWriteFile(file, data, mode = 0o600) {
  const tmp = file + '.tmp-' + crypto.randomBytes(4).toString('hex');
  fs.writeFileSync(tmp, data, { mode });
  try { fs.chmodSync(tmp, mode); } catch (e) {}
  fs.renameSync(tmp, file);
}

// 覆盖写随机字节后再删除，避免明文文件残留在磁盘块中（尽力而为，不保证闪存/COW 文件系统物理擦除）
export function shredFile(file) {
  try {
    const st = fs.statSync(file);
    fs.writeFileSync(file, crypto.randomBytes(Math.max(64, st.size)));
  } catch (e) {}
  try { fs.unlinkSync(file); } catch (e) {}
  try { fsyncDir(path.dirname(file)); } catch (e) {}
}
function fsyncDir(dir) {
  let fd;
  try { fd = fs.openSync(dir, 'r'); fs.fsyncSync(fd); } catch (e) {} finally { if (fd !== undefined) try { fs.closeSync(fd); } catch (e) {} }
}

function parseMasterKey(raw) {
  const s = String(raw || '').trim();
  if (!s) return null;
  let buf;
  if (/^[0-9a-fA-F]{64}$/.test(s)) buf = Buffer.from(s, 'hex');
  else if (/^[A-Za-z0-9+/=]{43,44}$/.test(s)) buf = Buffer.from(s, 'base64');
  else if (/^[0-9a-fA-F]{32}$/.test(s)) buf = Buffer.from(s, 'hex'); // 兼容 128-bit 十六进制主密钥
  else return null;
  if (buf.length !== 32 && buf.length !== 16) return null;
  return buf;
}

function keyIdOf(keyBuf) {
  return crypto.createHash('sha256').update(keyBuf).digest('hex').slice(0, 12);
}

function selectProvider(env, dataDir) {
  const explicit = String(env.AGI_KMS_PROVIDER || '').trim().toLowerCase();
  const direct = String(env.AGI_ADMIN_TOKEN || '').trim();
  if (direct.length >= 8) return 'env';
  if (explicit === 'env') return 'env';
  if (explicit === 'vault-transit' || explicit === 'vault' || explicit === 'hashicorp-vault') return 'vault-transit';
  if (explicit === 'local-kek' || explicit === 'local' || explicit === '') {
    if (!explicit && String(env.AGI_KMS_URL || '').trim()) return 'vault-transit';
    return 'local-kek';
  }
  return 'unsupported';
}

export function createKms({ dataDir, env = process.env, allowGenerateKey = true } = {}) {
  const provider = selectProvider(env, dataDir);
  const info = {
    provider,
    available: false,
    reason: null,
    keyId: null,
    keySource: null,
    remote: false,
    directToken: null,
  };

  if (provider === 'unsupported') {
    info.reason = 'unsupported_provider';
    return Object.assign(info, {
      async wrap() { throw new Error('kms_unsupported_provider'); },
      async unwrap() { throw new Error('kms_unsupported_provider'); },
    });
  }

  if (provider === 'env') {
    const t = String(env.AGI_ADMIN_TOKEN || '').trim();
    if (t.length >= 8) { info.available = true; info.directToken = t; info.keySource = 'env'; }
    else info.reason = 'admin_token_env_missing';
    return Object.assign(info, {
      async wrap() { throw new Error('kms_env_provider_read_only'); },
      async unwrap() { throw new Error('kms_env_provider_read_only'); },
    });
  }

  if (provider === 'vault-transit') {
    const base = String(env.AGI_KMS_URL || '').trim().replace(/\/+$/, '');
    const token = String(env.AGI_KMS_TOKEN || '').trim();
    const mount = String(env.AGI_KMS_MOUNT || 'transit').trim().replace(/^\/+|\/+$/g, '');
    const keyName = String(env.AGI_KMS_KEY || 'agi-admin-token').trim();
    const timeoutMs = Math.max(500, parseInt(env.AGI_KMS_TIMEOUT_MS || '8000', 10) || 8000);
    info.remote = true;
    info.keyId = mount + '/' + keyName;
    info.keySource = 'vault-transit';
    if (!/^https?:\/\//i.test(base) || !token || !keyName) {
      info.reason = 'vault_config_incomplete';
      return Object.assign(info, {
        async wrap() { throw new Error('kms_vault_config_incomplete'); },
        async unwrap() { throw new Error('kms_vault_config_incomplete'); },
      });
    }
    async function vcall(op, payload) {
      const url = base + '/v1/' + encodeURIComponent(mount) + '/' + op + '/' + encodeURIComponent(keyName);
      let res;
      try {
        res = await fetch(url, {
          method: 'POST',
          headers: { 'content-type': 'application/json', 'x-vault-token': token },
          body: JSON.stringify(payload),
          signal: AbortSignal.timeout(timeoutMs),
        });
      } catch (e) {
        throw new Error('kms_vault_unreachable');
      }
      if (!res.ok) throw new Error('kms_vault_http_' + res.status);
      const j = await res.json().catch(() => null);
      if (!j || !j.data) throw new Error('kms_vault_bad_response');
      return j.data;
    }
    info.available = true;
    return Object.assign(info, {
      async wrap(plainBuf) {
        const d = await vcall('encrypt', { plaintext: b64(plainBuf) });
        if (!d.ciphertext) throw new Error('kms_vault_empty_ciphertext');
        return {
          v: SEAL_VERSION, provider: 'vault-transit', key: info.keyId,
          ciphertext: d.ciphertext, createdAt: new Date().toISOString(),
        };
      },
      async unwrap(blob) {
        if (!blob || blob.provider !== 'vault-transit' || !blob.ciphertext) throw new Error('kms_blob_invalid');
        if (blob.key && blob.key !== info.keyId) throw new Error('kms_key_mismatch');
        const d = await vcall('decrypt', { ciphertext: String(blob.ciphertext) });
        if (!d.plaintext) throw new Error('kms_vault_empty_plaintext');
        return unb64(d.plaintext);
      },
    });
  }

  // local-kek：AES-256-GCM 信封加密。KEK 优先环境变量 AGI_KMS_MASTER_KEY（支持热注入），
  // 否则 0600 文件 kms-master.key（主）+ kms-master.key.prev（轮换期间的回退密钥，下次启动确认后擦除）。
  let entries = [];
  const envKey = parseMasterKey(env.AGI_KMS_MASTER_KEY);
  if (envKey) {
    entries = [{ key: envKey, id: keyIdOf(envKey), source: 'env' }];
    info.keySource = 'env';
  } else {
    const kf = kekPath(dataDir);
    const pf = kekPrevPath(dataDir);
    let raw = '';
    try { raw = fs.readFileSync(kf, 'utf8'); } catch (e) {}
    if (raw) {
      const k = parseMasterKey(raw);
      if (!k) { info.reason = 'kms_master_key_invalid'; }
      else {
        entries.push({ key: k, id: keyIdOf(k), source: 'file' });
        info.keySource = 'file';
        try { fs.chmodSync(kf, 0o600); } catch (e) {}
      }
    }
    if (!info.reason) {
      let rawPrev = '';
      try { rawPrev = fs.readFileSync(pf, 'utf8'); } catch (e) {}
      if (rawPrev) {
        const pk = parseMasterKey(rawPrev);
        if (pk && !entries.some((e) => e.id === keyIdOf(pk))) entries.push({ key: pk, id: keyIdOf(pk), source: 'file-prev' });
        try { fs.chmodSync(pf, 0o600); } catch (e) {}
      }
    }
    if (!info.reason && entries.length === 0) {
      if (allowGenerateKey) {
        try {
          fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 });
          const k = crypto.randomBytes(32);
          atomicWriteFile(kf, k.toString('hex') + '\n', 0o600);
          entries.push({ key: k, id: keyIdOf(k), source: 'generated' });
          info.keySource = 'generated';
        } catch (e) { info.reason = 'kms_master_key_write_failed'; }
      } else {
        info.reason = 'kms_master_key_missing';
      }
    }
  }
  const primary = entries[0] || null;
  if (!info.reason && primary) {
    info.available = true;
    info.keyId = primary.id;
    info.candidateKeyIds = entries.map((e) => e.id);
  } else if (!info.reason) {
    info.reason = 'kms_master_key_missing';
  }
  return Object.assign(info, {
    async wrap(plainBuf) {
      if (!primary) throw new Error(info.reason || 'kms_unavailable');
      const iv = crypto.randomBytes(12);
      const c = crypto.createCipheriv('aes-256-gcm', primary.key, iv);
      c.setAAD(AAD);
      const ct = Buffer.concat([c.update(plainBuf), c.final()]);
      const tag = c.getAuthTag();
      return {
        v: SEAL_VERSION, provider: 'local-kek', alg: 'AES-256-GCM', keyId: info.keyId,
        iv: b64(iv), ct: b64(ct), tag: b64(tag), createdAt: new Date().toISOString(),
      };
    },
    async unwrap(blob) {
      if (!entries.length) throw new Error(info.reason || 'kms_unavailable');
      if (!blob || blob.provider !== 'local-kek' || blob.alg !== 'AES-256-GCM') throw new Error('kms_blob_invalid');
      const ent = entries.find((e) => e.id === blob.keyId);
      if (!ent) throw new Error('kms_key_mismatch');
      const d = crypto.createDecipheriv('aes-256-gcm', ent.key, unb64(blob.iv));
      d.setAAD(AAD);
      d.setAuthTag(unb64(blob.tag));
      return Buffer.concat([d.update(unb64(blob.ct)), d.final()]);
    },
  });
}

// local-kek 主密钥轮换：保留旧密钥为 .prev 作为崩溃回退，安装新密钥。
// 调用方随后必须用新 KMS 实例重新封装 sealed 并替换内存中的 KMS 实例。
export function rotateLocalKekFiles(dataDir) {
  const kf = kekPath(dataDir);
  const pf = kekPrevPath(dataDir);
  let raw = '';
  try { raw = fs.readFileSync(kf, 'utf8'); } catch (e) {}
  const oldKey = parseMasterKey(raw);
  if (!oldKey) throw new Error('kms_master_key_missing');
  const newKey = crypto.randomBytes(32);
  atomicWriteFile(pf, oldKey.toString('hex') + '\n', 0o600);
  atomicWriteFile(kf, newKey.toString('hex') + '\n', 0o600);
  return { oldKeyId: keyIdOf(oldKey), newKeyId: keyIdOf(newKey) };
}

export const KMS_CONSTANTS = { SEAL_VERSION, SEALED_NAME, LEGACY_NAME, KEK_NAME };

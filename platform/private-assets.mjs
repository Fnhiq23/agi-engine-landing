#!/usr/bin/env node
// v5.21 私有资产归档静态加密（AES-256-GCM 流式）+ 完整性校验。
// 资产主密钥独立于 admin KMS KEK（assets-master.key，0600，或 AGI_ASSETS_KEY 注入），
// 再经 HKDF-SHA256 派生归档密钥；因此 admin 主密钥轮换不会影响归档解密。
// 文件格式：MAGIC(8)="AGIARCH1" | ver(4)=1 | alg(4)=1(AES-256-GCM) | iv(12) | tag(16) | ciphertext...
// AAD = 前 28 字节（magic+ver+alg+iv）。
// 用法：
//   node platform/private-assets.mjs seal   --dir private-assets [--key-file assets-master.key] [--shred]
//   node platform/private-assets.mjs verify --dir private-assets [--key-file assets-master.key]
//   node platform/private-assets.mjs unseal --dir private-assets --out /tmp/core-assets-v1.tar.gz [--key-file assets-master.key]
//   node platform/private-assets.mjs status --dir private-assets
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { pipeline } from 'node:stream/promises';
import { Readable, Writable } from 'node:stream';

const MAGIC = Buffer.from('AGIARCH1', 'ascii');
const HEADER_LEN = 44;
const AAD_LEN = 28;
const ALG_GCM = 1;

function parseArgs(argv) {
  const out = { cmd: argv[2] || '', flags: {} };
  for (let i = 3; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const k = a.slice(2);
      if (k === 'shred') out.flags.shred = true;
      else out.flags[k] = argv[++i];
    }
  }
  return out;
}
function parseKey(raw) {
  const s = String(raw || '').trim();
  if (/^[0-9a-fA-F]{64}$/.test(s)) return Buffer.from(s, 'hex');
  if (/^[A-Za-z0-9+/=]{43,44}$/.test(s)) { const b = Buffer.from(s, 'base64'); if (b.length === 32) return b; }
  return null;
}
function resolveMaster(flags, env = process.env, allowGenerate = false) {
  const direct = parseKey(env.AGI_ASSETS_KEY);
  if (direct) return { key: direct, source: 'AGI_ASSETS_KEY', generated: false };
  const explicit = flags['key-file'] || flags['kek-file'];
  const candidates = [];
  if (explicit) candidates.push(explicit);
  else {
    if (env.AGI_ASSETS_KEY_FILE) candidates.push(env.AGI_ASSETS_KEY_FILE);
    candidates.push(path.join(process.cwd(), '.publish-runtime/.zk-selfhost-data/controlplane/assets-master.key'));
    candidates.push(path.join(process.cwd(), '.zk-selfhost-data/controlplane/assets-master.key'));
  }
  for (const f of candidates) {
    try {
      const k = parseKey(fs.readFileSync(f, 'utf8'));
      if (k) return { key: k, source: f, generated: false };
    } catch (e) {}
  }
  if (allowGenerate) {
    const target = explicit || candidates[0];
    fs.mkdirSync(path.dirname(target), { recursive: true, mode: 0o700 });
    const k = crypto.randomBytes(32);
    fs.writeFileSync(target, k.toString('hex') + '\n', { mode: 0o600 });
    try { fs.chmodSync(target, 0o600); } catch (e) {}
    return { key: k, source: target, generated: true };
  }
  throw new Error('assets_key_not_found');
}
function deriveAssetsKey(kek) {
  const out = crypto.hkdfSync('sha256', kek, Buffer.from('agi-private-assets-v1', 'utf8'), Buffer.from('archive-aes256gcm', 'utf8'), 32);
  return Buffer.from(out);
}
function keyIdOf(k) { return crypto.createHash('sha256').update(k).digest('hex').slice(0, 12); }
function sha256File(file) {
  return new Promise((resolve, reject) => {
    const h = crypto.createHash('sha256');
    let bytes = 0;
    const ws = new Writable({ write(chunk, enc, cb) { h.update(chunk); bytes += chunk.length; cb(); } });
    pipeline(fs.createReadStream(file), ws).then(() => resolve({ sha256: h.digest('hex'), bytes })).catch(reject);
  });
}
async function sealFile(inFile, outFile, key) {
  const iv = crypto.randomBytes(12);
  const header = Buffer.alloc(HEADER_LEN);
  MAGIC.copy(header, 0);
  header.writeUInt32BE(1, 8);
  header.writeUInt32BE(ALG_GCM, 12);
  iv.copy(header, 16);
  const fd = fs.openSync(outFile, 'w', 0o600);
  let tag = null;
  try {
    fs.writeSync(fd, header, 0, HEADER_LEN, 0);
    const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
    cipher.setAAD(header.subarray(0, AAD_LEN));
    const ws = fs.createWriteStream(null, { fd, start: HEADER_LEN, autoClose: false });
    await pipeline(fs.createReadStream(inFile), cipher, ws);
    tag = cipher.getAuthTag();
    fs.writeSync(fd, tag, 0, 16, 28);
    fs.fsyncSync(fd);
  } finally { fs.closeSync(fd); }
  try { fs.chmodSync(outFile, 0o600); } catch (e) {}
  return { iv: iv.toString('base64'), tag: tag.toString('base64') };
}
function openHeader(file) {
  const fd = fs.openSync(file, 'r');
  const header = Buffer.alloc(HEADER_LEN);
  const n = fs.readSync(fd, header, 0, HEADER_LEN, 0);
  if (n !== HEADER_LEN) { fs.closeSync(fd); throw new Error('enc_file_too_short'); }
  if (!header.subarray(0, 8).equals(MAGIC)) { fs.closeSync(fd); throw new Error('enc_bad_magic'); }
  if (header.readUInt32BE(8) !== 1) { fs.closeSync(fd); throw new Error('enc_unsupported_version'); }
  if (header.readUInt32BE(12) !== ALG_GCM) { fs.closeSync(fd); throw new Error('enc_unsupported_alg'); }
  return { fd, header, iv: header.subarray(16, 28), tag: Buffer.from(header.subarray(28, 44)) };
}
async function decryptTo(inFile, key, sink) {
  const { fd, header, iv, tag } = openHeader(inFile);
  try {
    const d = crypto.createDecipheriv('aes-256-gcm', key, iv);
    d.setAAD(header.subarray(0, AAD_LEN));
    d.setAuthTag(tag);
    const rs = fs.createReadStream(null, { fd, start: HEADER_LEN, autoClose: false });
    await pipeline(rs, d, sink);
  } finally { try { fs.closeSync(fd); } catch (e) {} }
}
async function verifyEnc(file, key) {
  const h = crypto.createHash('sha256');
  let bytes = 0;
  const ws = new Writable({ write(c, e, cb) { h.update(c); bytes += c.length; cb(); } });
  await decryptTo(file, key, ws);
  return { sha256: h.digest('hex'), bytes };
}
async function unsealTo(inFile, outFile, key) {
  const fd = fs.openSync(outFile, 'w', 0o600);
  const ws = fs.createWriteStream(null, { fd, autoClose: false });
  try { await decryptTo(inFile, key, ws); fs.fsyncSync(fd); } finally { try { fs.closeSync(fd); } catch (e) {} }
  try { fs.chmodSync(outFile, 0o600); } catch (e) {}
}
function shredFileBig(file) {
  try {
    const st = fs.statSync(file);
    const fd = fs.openSync(file, 'r+');
    const zeros = Buffer.alloc(1024 * 1024);
    let off = 0;
    while (off < st.size) {
      const n = Math.min(zeros.length, st.size - off);
      fs.writeSync(fd, zeros, 0, n, off);
      off += n;
    }
    fs.fsyncSync(fd);
    fs.closeSync(fd);
  } catch (e) {}
  try { fs.unlinkSync(file); } catch (e) {}
}
function atomicWriteJson(file, obj) {
  const tmp = file + '.tmp-' + crypto.randomBytes(4).toString('hex');
  fs.writeFileSync(tmp, JSON.stringify(obj, null, 2) + '\n', { mode: 0o600 });
  try { fs.chmodSync(tmp, 0o600); } catch (e) {}
  fs.renameSync(tmp, file);
}
function readManifest(dir) { return JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8')); }

async function main() {
  const { cmd, flags } = parseArgs(process.argv);
  const dir = path.resolve(flags.dir || 'private-assets');
  const manFile = path.join(dir, 'manifest.json');
  if (cmd === 'status') {
    const man = readManifest(dir);
    const a = man.archive || {};
    const encName = (a.encrypted && a.encrypted.file) || (a.file ? a.file + '.enc' : null);
    const encFile = encName ? path.join(dir, encName) : null;
    const out = {
      dir, archive: { file: a.file, bytes: a.bytes, sha256: a.sha256 },
      encrypted: a.encrypted || null,
      files: fs.readdirSync(dir).map((f) => { const p = path.join(dir, f); const st = fs.statSync(p); return { name: f, bytes: st.size, mode: '0' + (st.mode & 0o777).toString(8) }; }),
      encryptedExists: !!(encFile && fs.existsSync(encFile)),
      plaintextExists: !!(a.file && fs.existsSync(path.join(dir, a.file))),
    };
    console.log(JSON.stringify(out, null, 2));
    return;
  }
  const master = resolveMaster(flags, process.env, cmd === 'seal');
  const key = deriveAssetsKey(master.key);
  const keyId = keyIdOf(key);

  if (cmd === 'seal') {
    const man = readManifest(dir);
    const a = man.archive || {};
    const inName = flags.in || a.file;
    if (!inName) throw new Error('manifest_missing_archive_file');
    const inFile = path.join(dir, inName);
    if (!fs.existsSync(inFile)) {
      if (man.archive && man.archive.encrypted && fs.existsSync(path.join(dir, man.archive.encrypted.file))) {
        console.log(JSON.stringify({ ok: true, alreadyEncrypted: true, encrypted: man.archive.encrypted }, null, 2));
        return;
      }
      throw new Error('plaintext_archive_missing');
    }
    const outName = inName + '.enc';
    const outFile = path.join(dir, outName);
    const tmpFile = outFile + '.tmp';
    const plain = await sha256File(inFile);
    if (a.sha256 && plain.sha256 !== a.sha256) throw new Error('plaintext_sha256_mismatch');
    const meta = await sealFile(inFile, tmpFile, key);
    const back = await verifyEnc(tmpFile, key);
    if (back.sha256 !== plain.sha256 || back.bytes !== plain.bytes) {
      try { fs.unlinkSync(tmpFile); } catch (e) {}
      throw new Error('verify_after_seal_failed');
    }
    try { fs.chmodSync(tmpFile, 0o600); } catch (e) {}
    fs.renameSync(tmpFile, outFile);
    const encDigest = await sha256File(outFile);
    man.archive = Object.assign({}, a, {
      encrypted: {
        file: outName, alg: 'AES-256-GCM', kdf: 'HKDF-SHA256(assets-master.key, salt=agi-private-assets-v1)',
        keyId, iv: meta.iv, bytes: encDigest.bytes, sha256: encDigest.sha256,
        plainBytes: plain.bytes, plainSha256: plain.sha256,
        sealedAt: new Date().toISOString(),
      },
    });
    atomicWriteJson(manFile, man);
    let shredded = false;
    if (flags.shred) { shredFileBig(inFile); shredded = true; }
    console.log(JSON.stringify({ ok: true, encrypted: man.archive.encrypted, shredded }, null, 2));
    return;
  }
  if (cmd === 'verify') {
    const man = readManifest(dir);
    const e = man.archive && man.archive.encrypted;
    if (!e) throw new Error('manifest_no_encrypted_archive');
    const file = path.join(dir, e.file);
    const got = await verifyEnc(file, key);
    const ok = got.sha256 === man.archive.sha256 && got.bytes === man.archive.bytes;
    console.log(JSON.stringify({ ok, expectedSha256: man.archive.sha256, gotSha256: got.sha256, bytes: got.bytes, keyId }, null, 2));
    if (!ok) process.exitCode = 1;
    return;
  }
  if (cmd === 'unseal') {
    if (!flags.out) throw new Error('missing_--out');
    const man = readManifest(dir);
    const e = man.archive && man.archive.encrypted;
    if (!e) throw new Error('manifest_no_encrypted_archive');
    const out = path.resolve(flags.out);
    await unsealTo(path.join(dir, e.file), out, key);
    const got = await sha256File(out);
    const ok = got.sha256 === man.archive.sha256 && got.bytes === man.archive.bytes;
    console.log(JSON.stringify({ ok, out, sha256: got.sha256, bytes: got.bytes }, null, 2));
    if (!ok) process.exitCode = 1;
    return;
  }
  process.stderr.write('usage: node platform/private-assets.mjs seal|verify|unseal|status --dir DIR [--kek-file FILE] [--shred] [--out FILE]\n');
  process.exitCode = 2;
}

main().catch((e) => {
  process.stderr.write('[private-assets] error: ' + String((e && e.message) || e) + '\n');
  process.exitCode = 1;
});

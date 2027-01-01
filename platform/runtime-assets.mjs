#!/usr/bin/env node
// v5.22 运行时资产（模型/权重/向量/映射表）静态加密 + 启动时解密到 tmpfs。
// 背景：runtime 目录下的 llm gguf / plm safetensors+权重 / bridge output / bge onnx 此前明文落盘，
// 任何拿到磁盘的人都能直接拷走。现在磁盘上只保留 `runtime-assets.pack`（AES-256-GCM 流式密文），
// 服务启动时把密文解密到 tmpfs（/dev/shm），进程退出/重启即消失，磁盘不再有明文副本。
//
// 密钥：独立于 admin KMS KEK（assets-master.key，0600，或 AGI_ASSETS_KEY 注入），
// 经 HKDF-SHA256(salt=agi-runtime-v1, info=runtime-assets-aes256gcm) 派生；与 core-assets 归档密钥
// 使用不同 salt，互不通用（一个密钥泄露不会同时解开两者）。
//
// 容器格式：
//   0..7    MAGIC "AGIRTPK1"
//   8..11   uint32BE headerLen
//   12..15  uint32BE reserved (= 1048576)
//   16..    header JSON（UTF-8，headerLen 字节，其余补 0）
//   DATA_OFF = 16 + reserved；每个条目密文依次存放，偏移记录在 header.entries[].offset
//   header = { v:1, alg:"AES-256-GCM", kdf, keyId, createdAt, plainBytes, entries:[{path,size,offset,iv,tag,sha256}] }
//   每个条目：独立 12 字节 IV；AAD = "agi-runtime-v1:<relative path>"；
//   sha256 为明文摘要（校验完整性 / 防止密文被替换）。
//
// 用法：
//   node platform/runtime-assets.mjs pack   --root . --out runtime-assets.pack [--key-file assets-master.key] [--shred]
//   node platform/runtime-assets.mjs verify --pack runtime-assets.pack [--key-file assets-master.key]
//   node platform/runtime-assets.mjs unpack --pack runtime-assets.pack --out /dev/shm/agi-rt [--key-file assets-master.key]
//   node platform/runtime-assets.mjs status --pack runtime-assets.pack
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { pipeline } from 'node:stream/promises';
import { Transform, Writable, Readable } from 'node:stream';

const MAGIC = Buffer.from('AGIRTPK1', 'ascii');
const RESERVED = 1024 * 1024;
const DATA_OFF = 16 + RESERVED;
const AAD_PREFIX = 'agi-runtime-v1:';
const KDF_SALT = 'agi-runtime-v1';
const KDF_INFO = 'runtime-assets-aes256gcm';

// 运行时资产清单（相对 runtime 根目录）；目录递归，'*' 为单层通配
const DEFAULT_INCLUDES = [
  'models',
  'plm/model',
  'plm/brain_deep_v5_weights.json',
  'plm/brain_plm_v1_weights.json',
  'plm/open_semantic_index.json',
  'llm/*.gguf',
  'bridge/output',
  'bridge/*.json',
];

function parseArgs(argv) {
  const out = { cmd: argv[2] || '', flags: {} };
  for (let i = 3; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) continue;
    const k = a.slice(2);
    if (k === 'shred') out.flags.shred = true;
    else out.flags[k] = argv[++i];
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
    candidates.push(path.join(process.cwd(), '..', '.zk-selfhost-data/controlplane/assets-master.key'));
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

function deriveRuntimeKey(master) {
  return Buffer.from(crypto.hkdfSync('sha256', master, Buffer.from(KDF_SALT, 'utf8'), Buffer.from(KDF_INFO, 'utf8'), 32));
}
function keyIdOf(k) { return crypto.createHash('sha256').update(k).digest('hex').slice(0, 12); }

// 定位写入：显式 pwrite 到指定偏移（createWriteStream 的 fd+start 组合不可靠）
function positionedSink(fd, startPos) {
  let pos = startPos;
  return new Writable({
    highWaterMark: 4 * 1024 * 1024,
    write(chunk, enc, cb) {
      fs.write(fd, chunk, 0, chunk.length, pos, (err, n) => {
        if (err) return cb(err);
        pos += n;
        cb();
      });
    },
  });
}

function walk(root, rel, out) {
  const abs = path.resolve(root, rel);
  let st;
  try { st = fs.statSync(abs); } catch (e) { return; }
  if (st.isDirectory()) {
    for (const name of fs.readdirSync(abs).sort()) {
      if (name === '__pycache__' || name.startsWith('.')) continue;
      walk(root, path.join(rel, name), out);
    }
  } else if (st.isFile()) {
    out.push(rel);
  }
}

function collectEntries(root, includes) {
  const rels = [];
  for (const inc of includes) {
    if (inc.includes('*')) {
      const dir = path.dirname(inc);
      const pat = new RegExp('^' + path.basename(inc).replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*') + '$');
      let names = [];
      try { names = fs.readdirSync(path.resolve(root, dir)); } catch (e) {}
      for (const n of names.sort()) if (pat.test(n)) walk(root, path.join(dir, n), rels);
    } else walk(root, inc, rels);
  }
  const uniq = Array.from(new Set(rels)).sort();
  return uniq.map((rel) => {
    const st = fs.statSync(path.resolve(root, rel));
    return { path: rel.split(path.sep).join('/'), size: st.size };
  });
}

function shredFile(file) {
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

function readHeader(packFile) {
  const fd = fs.openSync(packFile, 'r');
  try {
    const head = Buffer.alloc(16);
    const n = fs.readSync(fd, head, 0, 16, 0);
    if (n !== 16 || !head.subarray(0, 8).equals(MAGIC)) throw new Error('pack_bad_magic');
    const headerLen = head.readUInt32BE(8);
    const reserved = head.readUInt32BE(12);
    if (headerLen <= 0 || headerLen > reserved) throw new Error('pack_bad_header_len');
    const hb = Buffer.alloc(headerLen);
    fs.readSync(fd, hb, 0, headerLen, 16);
    const header = JSON.parse(hb.toString('utf8'));
    if (!header || header.v !== 1 || header.alg !== 'AES-256-GCM' || !Array.isArray(header.entries)) throw new Error('pack_bad_header');
    return { header, dataOff: 16 + reserved };
  } finally { fs.closeSync(fd); }
}

async function pack(flags) {
  const root = path.resolve(flags.root || '.');
  const outFile = path.resolve(flags.out || path.join(root, 'runtime-assets.pack'));
  if (!fs.existsSync(path.join(root, 'runtime-assets.pack')) && /runtime-assets\.pack$/.test(outFile) && outFile.startsWith(root + path.sep)) {
    // 输出在根目录内：不动已有 pack，先写临时文件
  }
  const master = resolveMaster(flags, process.env, true);
  const key = deriveRuntimeKey(master.key);
  const keyId = keyIdOf(key);
  const includeArg = flags.include ? String(flags.include).split(',') : DEFAULT_INCLUDES;
  const entries = collectEntries(root, includeArg);
  if (!entries.length) throw new Error('pack_no_entries');

  const tmp = outFile + '.tmp-' + crypto.randomBytes(4).toString('hex');
  const fd = fs.openSync(tmp, 'w', 0o600);
  let plainBytes = 0;
  const meta = [];
  try {
    fs.writeSync(fd, Buffer.alloc(DATA_OFF), 0, DATA_OFF, 0);
    let off = DATA_OFF;
    for (const e of entries) {
      const abs = path.resolve(root, e.path);
      const iv = crypto.randomBytes(12);
      const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
      cipher.setAAD(Buffer.from(AAD_PREFIX + e.path, 'utf8'));
      const hash = crypto.createHash('sha256');
      let size = 0;
      const tap = new Transform({
        transform(chunk, enc, cb) { hash.update(chunk); size += chunk.length; cb(null, chunk); },
      });
      const ws = positionedSink(fd, off);
      await pipeline(fs.createReadStream(abs, { highWaterMark: 4 * 1024 * 1024 }), tap, cipher, ws);
      if (size !== e.size) throw new Error('pack_size_changed:' + e.path);
      const tag = cipher.getAuthTag();
      // GCM 认证标签随密文一起落盘（条目末尾 16 字节），同时写入 header 便于校验
      fs.writeSync(fd, tag, 0, 16, off + size);
      meta.push({ path: e.path, size, offset: off - DATA_OFF, iv: iv.toString('base64'), tag: tag.toString('base64'), sha256: hash.digest('hex') });
      off += size + 16;
      plainBytes += size;
    }
    const header = {
      v: 1, alg: 'AES-256-GCM',
      kdf: 'HKDF-SHA256(assets-master.key, salt=' + KDF_SALT + ', info=' + KDF_INFO + ')',
      keyId, createdAt: new Date().toISOString(), plainBytes, entryCount: meta.length, entries: meta,
    };
    const hb = Buffer.from(JSON.stringify(header), 'utf8');
    if (hb.length > RESERVED) throw new Error('pack_header_too_large');
    const head = Buffer.alloc(16);
    MAGIC.copy(head, 0);
    head.writeUInt32BE(hb.length, 8);
    head.writeUInt32BE(RESERVED, 12);
    fs.writeSync(fd, head, 0, 16, 0);
    fs.writeSync(fd, hb, 0, hb.length, 16);
    fs.fsyncSync(fd);
  } finally { fs.closeSync(fd); }
  fs.renameSync(tmp, outFile);
  try { fs.chmodSync(outFile, 0o600); } catch (e) {}
  const st = fs.statSync(outFile);
  let shredded = 0;
  if (flags.shred) {
    for (const e of meta) { shredFile(path.resolve(root, e.path)); shredded++; }
  }
  console.log(JSON.stringify({
    ok: true, pack: outFile, bytes: st.size, plainBytes, entries: meta.length,
    keyId, kdf: 'HKDF-SHA256(salt=' + KDF_SALT + ')', shredded,
  }, null, 2));
}

function decryptEntryToBufferOrFile(packFile, dataOff, entry, key, outFile, hashOnly) {
  return new Promise((resolve, reject) => {
    const iv = Buffer.from(entry.iv, 'base64');
    const tag = Buffer.from(entry.tag, 'base64');
    const d = crypto.createDecipheriv('aes-256-gcm', key, iv);
    d.setAAD(Buffer.from(AAD_PREFIX + entry.path, 'utf8'));
    d.setAuthTag(tag);
    const hash = crypto.createHash('sha256');
    let size = 0;
    const tap = new Transform({ transform(chunk, enc, cb) { hash.update(chunk); size += chunk.length; cb(null, chunk); } });
    // 只读 size 字节密文；条目末尾 16 字节 tag 不参与流解密（tag 已在 header 中，setAuthTag 使用）
    const absStart = dataOff + entry.offset;
    const src = entry.size > 0
      ? fs.createReadStream(packFile, { start: absStart, end: absStart + entry.size - 1, highWaterMark: 4 * 1024 * 1024 })
      : Readable.from([]);
    let sink;
    let fd = null;
    if (hashOnly) sink = new Transform({ transform(c, e, cb) { cb(); } });
    else {
      fs.mkdirSync(path.dirname(outFile), { recursive: true, mode: 0o700 });
      fd = fs.openSync(outFile, 'w', 0o600);
      sink = fs.createWriteStream(null, { fd, autoClose: false, highWaterMark: 4 * 1024 * 1024 });
    }
    pipeline(src, d, tap, sink).then(() => {
      if (fd !== null) { try { fs.fsyncSync(fd); } catch (e) {} try { fs.closeSync(fd); } catch (e) {} }
      const ok = size === entry.size && hash.digest('hex') === entry.sha256;
      if (!ok) reject(new Error('entry_verify_failed:' + entry.path));
      else resolve({ size });
    }).catch((e) => {
      if (fd !== null) { try { fs.closeSync(fd); } catch (x) {} }
      reject(new Error('entry_decrypt_failed:' + entry.path + ':' + String((e && e.message) || e)));
    });
  });
}

async function verify(flags) {
  const packFile = path.resolve(flags.pack || path.join(flags.root || '.', 'runtime-assets.pack'));
  const { header, dataOff } = readHeader(packFile);
  const master = resolveMaster(flags, process.env, false);
  const key = deriveRuntimeKey(master.key);
  if (keyIdOf(key) !== header.keyId) throw new Error('pack_key_mismatch');
  let bytes = 0;
  for (const e of header.entries) {
    const r = await decryptEntryToBufferOrFile(packFile, dataOff, e, key, null, true);
    bytes += r.size;
  }
  const ok = bytes === header.plainBytes;
  console.log(JSON.stringify({ ok, entries: header.entries.length, plainBytes: bytes, keyId: header.keyId, createdAt: header.createdAt }, null, 2));
  if (!ok) process.exitCode = 1;
}

async function unpack(flags) {
  const packFile = path.resolve(flags.pack || path.join(flags.root || '.', 'runtime-assets.pack'));
  const outDir = path.resolve(flags.out || '');
  if (!flags.out) throw new Error('missing_--out');
  const { header, dataOff } = readHeader(packFile);
  const master = resolveMaster(flags, process.env, false);
  const key = deriveRuntimeKey(master.key);
  if (keyIdOf(key) !== header.keyId) throw new Error('pack_key_mismatch');
  fs.mkdirSync(outDir, { recursive: true, mode: 0o700 });
  let bytes = 0;
  for (const e of header.entries) {
    if (e.path.includes('..') || path.isAbsolute(e.path)) throw new Error('pack_bad_path:' + e.path);
    const outFile = path.join(outDir, e.path);
    const r = await decryptEntryToBufferOrFile(packFile, dataOff, e, key, outFile, false);
    bytes += r.size;
  }
  const ok = bytes === header.plainBytes;
  if (!ok) throw new Error('unpack_size_mismatch');
  console.log(JSON.stringify({ ok, out: outDir, entries: header.entries.length, plainBytes: bytes, keyId: header.keyId }, null, 2));
}

function status(flags) {
  const packFile = path.resolve(flags.pack || path.join(flags.root || '.', 'runtime-assets.pack'));
  const st = fs.statSync(packFile);
  const { header } = readHeader(packFile);
  const dirs = {};
  for (const e of header.entries) {
    const top = e.path.split('/').slice(0, 2).join('/');
    dirs[top] = dirs[top] || { files: 0, bytes: 0 };
    dirs[top].files++; dirs[top].bytes += e.size;
  }
  console.log(JSON.stringify({
    pack: packFile, bytes: st.size, plainBytes: header.plainBytes, entryCount: header.entries.length,
    keyId: header.keyId, kdf: header.kdf, createdAt: header.createdAt, groups: dirs,
  }, null, 2));
}

async function main() {
  const { cmd, flags } = parseArgs(process.argv);
  if (cmd === 'pack') return pack(flags);
  if (cmd === 'verify') return verify(flags);
  if (cmd === 'unpack') return unpack(flags);
  if (cmd === 'status') return status(flags);
  process.stderr.write('usage: node platform/runtime-assets.mjs pack|verify|unpack|status --[root|pack] ... [--key-file FILE]\n');
  process.exitCode = 2;
}

main().catch((e) => {
  process.stderr.write('[runtime-assets] error: ' + String((e && e.message) || e) + '\n');
  process.exitCode = 1;
});

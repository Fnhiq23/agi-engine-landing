#!/usr/bin/env node
// v5.20 管理令牌运维 CLI：查看封装状态 / 在服务端本机导出令牌（用于配置调用方或排障）。
// 用法：
//   node platform/admin-token.mjs status [--data-dir DIR]
//   node platform/admin-token.mjs export [--data-dir DIR]
//   node platform/admin-token.mjs reseal [--data-dir DIR] [--from PROVIDER] [--to PROVIDER]
//     （v5.22 迁移：用已封存 blob 所属 provider 解封，再用当前环境变量指向的 provider 重封；用于 local-kek → vault-transit）
// 说明：令牌明文只存在于 KMS 封装后的 admin-token.sealed（0600）；本 CLI 需要服务端本机文件权限，
// 不通过网络暴露令牌；导出时请勿重定向到仓库/日志/聊天记录。
import fs from 'node:fs';
import path from 'node:path';
import { createKms, tokenFingerprint, sealedPath, kekPath, atomicWriteFile } from './lib/kms.mjs';

function parseArgs(argv) {
  const out = { cmd: argv[2] || 'status', dataDir: '', from: '', to: '' };
  for (let i = 3; i < argv.length; i++) {
    if (argv[i] === '--data-dir' && argv[i + 1]) out.dataDir = argv[++i];
    else if (argv[i] === '--from' && argv[i + 1]) out.from = argv[++i];
    else if (argv[i] === '--to' && argv[i + 1]) out.to = argv[++i];
  }
  return out;
}
const args = parseArgs(process.argv);
const dataDir = args.dataDir || process.env.AGI_CONTROLPLANE_DATA_DIR || path.join(process.cwd(), '.zk-selfhost-data', 'controlplane');

async function main() {
  const kms = createKms({ dataDir, env: process.env, allowGenerateKey: false });
  const info = { dataDir, kmsProvider: kms.provider, kmsAvailable: kms.available, keySource: kms.keySource || null, keyId: kms.keyId || null, reason: kms.reason || null };

  if (args.cmd === 'status') {
    const sf = sealedPath(dataDir);
    info.sealedFile = sf;
    info.sealedExists = fs.existsSync(sf);
    info.legacyPlaintextExists = fs.existsSync(path.join(dataDir, 'admin-token'));
    info.kekFileExists = fs.existsSync(kekPath(dataDir));
    if (info.sealedExists) {
      try {
        const st = fs.statSync(sf);
        info.sealedMode = '0' + (st.mode & 0o777).toString(8);
        const blob = JSON.parse(fs.readFileSync(sf, 'utf8'));
        info.sealedProvider = blob.provider || null;
        info.sealedKeyId = blob.keyId || blob.key || null;
        info.sealedCreatedAt = blob.createdAt || null;
        info.rotatedAt = blob.rotatedAt || null;
        if (kms.provider === 'env') {
          info.tokenFingerprint = kms.available ? tokenFingerprint(kms.directToken) : null;
        } else if (kms.available) {
          const pt = await kms.unwrap(blob);
          info.tokenFingerprint = tokenFingerprint(pt.toString('utf8').trim());
        }
      } catch (e) {
        info.error = String((e && e.message) || e).slice(0, 80);
      }
    }
    console.log(JSON.stringify(info, null, 2));
    return;
  }

  if (args.cmd === 'export') {
    let token = '';
    if (kms.provider === 'env' && kms.available) token = kms.directToken;
    else {
      if (!kms.available) throw new Error(kms.reason || 'kms_unavailable');
      const sf = sealedPath(dataDir);
      if (!fs.existsSync(sf)) throw new Error('sealed_file_missing');
      const blob = JSON.parse(fs.readFileSync(sf, 'utf8'));
      token = (await kms.unwrap(blob)).toString('utf8').trim();
    }
    if (!token) throw new Error('token_empty');
    process.stderr.write('[admin-token] 明文输出仅用于本机配置调用方；请勿写入仓库、日志或聊天记录。fingerprint=' + tokenFingerprint(token) + '\n');
    process.stdout.write(token + '\n');
    return;
  }

  if (args.cmd === 'reseal') {
    const sf = sealedPath(dataDir);
    if (!fs.existsSync(sf)) throw new Error('sealed_file_missing');
    const blob = JSON.parse(fs.readFileSync(sf, 'utf8'));
    const srcProvider = args.from || blob.provider || 'unknown';
    // 源 provider：强制指定，避免被外部 AGI_ADMIN_TOKEN / AGI_KMS_PROVIDER 干扰
    const srcEnv = Object.assign({}, process.env);
    delete srcEnv.AGI_ADMIN_TOKEN;
    srcEnv.AGI_KMS_PROVIDER = srcProvider;
    if (srcProvider === 'local-kek') delete srcEnv.AGI_KMS_URL;
    const srcKms = createKms({ dataDir, env: srcEnv, allowGenerateKey: false });
    if (!srcKms.available) throw new Error('reseal_source_unavailable:' + (srcKms.reason || srcProvider));
    const plain = await srcKms.unwrap(blob);
    const token = plain.toString('utf8').trim();
    if (token.length < 16) throw new Error('reseal_token_too_short');
    // 目标 provider：由当前进程环境变量决定
    const dstKms = createKms({ dataDir, env: process.env, allowGenerateKey: false });
    if (args.to && dstKms.provider !== args.to) throw new Error('reseal_target_mismatch:' + dstKms.provider + '!=' + args.to);
    if (dstKms.provider === 'env') throw new Error('reseal_target_is_env_readonly');
    if (!dstKms.available) throw new Error('reseal_target_unavailable:' + (dstKms.reason || dstKms.provider));
    if (dstKms.provider === srcProvider && dstKms.keyId === (blob.keyId || blob.key)) throw new Error('reseal_same_provider');
    const nb = await dstKms.wrap(Buffer.from(token, 'utf8'));
    // 回读校验：确保新密文可被目标 provider 解封
    const rt = (await dstKms.unwrap(nb)).toString('utf8').trim();
    if (rt !== token) throw new Error('reseal_roundtrip_mismatch');
    nb.migratedFrom = srcProvider;
    nb.migratedAt = new Date().toISOString();
    if (blob.rotatedAt) nb.rotatedAt = blob.rotatedAt;
    atomicWriteFile(sf, JSON.stringify(nb) + '\n', 0o600);
    process.stderr.write('[admin-token] resealed via ' + srcProvider + ' -> ' + dstKms.provider + ' (fingerprint=' + tokenFingerprint(token) + ')\n');
    process.stdout.write(JSON.stringify({
      ok: true, from: srcProvider, to: dstKms.provider, keyId: dstKms.keyId,
      fingerprint: tokenFingerprint(token), migratedFrom: srcProvider, migratedAt: nb.migratedAt,
    }) + '\n');
    return;
  }

  process.stderr.write('usage: node platform/admin-token.mjs status|export|reseal [--data-dir DIR]\n');
  process.exitCode = 2;
}

main().catch((e) => {
  process.stderr.write('[admin-token] error: ' + String((e && e.message) || e) + '\n');
  process.exitCode = 1;
});

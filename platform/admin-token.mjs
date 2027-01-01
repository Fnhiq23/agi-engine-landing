#!/usr/bin/env node
// v5.20 管理令牌运维 CLI：查看封装状态 / 在服务端本机导出令牌（用于配置调用方或排障）。
// 用法：
//   node platform/admin-token.mjs status [--data-dir DIR]
//   node platform/admin-token.mjs export [--data-dir DIR]
// 说明：令牌明文只存在于 KMS 封装后的 admin-token.sealed（0600）；本 CLI 需要服务端本机文件权限，
// 不通过网络暴露令牌；导出时请勿重定向到仓库/日志/聊天记录。
import fs from 'node:fs';
import path from 'node:path';
import { createKms, tokenFingerprint, sealedPath, kekPath } from './lib/kms.mjs';

function parseArgs(argv) {
  const out = { cmd: argv[2] || 'status', dataDir: '' };
  for (let i = 3; i < argv.length; i++) {
    if (argv[i] === '--data-dir' && argv[i + 1]) out.dataDir = argv[++i];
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

  process.stderr.write('usage: node platform/admin-token.mjs status|export [--data-dir DIR]\n');
  process.exitCode = 2;
}

main().catch((e) => {
  process.stderr.write('[admin-token] error: ' + String((e && e.message) || e) + '\n');
  process.exitCode = 1;
});

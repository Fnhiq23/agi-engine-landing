#!/usr/bin/env node
// v5.23 云 KMS 验收 CLI：在拿到真实云凭据（或启动本地 mock）后，一条命令验证
// 「适配器配置可用 + 封装/解封往返一致 + 密文不可直读 + 篡改被拒 + 密钥标识正确」。
//
// 用法：
//   AGI_KMS_PROVIDER=aws-kms AGI_AWS_REGION=... AGI_AWS_KMS_KEY_ID=... \
//   AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... \
//     node platform/kms-cloud-acceptance.mjs [--json]
//   （可选 AGI_AWS_KMS_ENDPOINT 指向 mock 或兼容端点；aliyun-kms 同理）
//
// 只做内存内的加密/解密往返，不读写 admin-token.sealed、不输出任何密钥/明文。
// 退出码 0=通过，1=未通过。云凭据缺失时 fail-closed 并给出明确 reason（不发起任何网络请求）。
import { createKms } from './lib/kms.mjs';

function parseArgs(argv) {
  const out = { json: false, allowAny: false, provider: '', timeoutMs: 12000 };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === '--json') out.json = true;
    else if (argv[i] === '--allow-any') out.allowAny = true;
    else if (argv[i] === '--provider' && argv[i + 1]) out.provider = argv[++i];
    else if (argv[i] === '--timeout-ms' && argv[i + 1]) out.timeoutMs = Number(argv[++i]) || 12000;
    else if (argv[i] === '--help') { console.log('usage: node platform/kms-cloud-acceptance.mjs [--json] [--provider aws-kms|aliyun-kms|vault-transit] [--allow-any]'); process.exit(0); }
  }
  return out;
}

const args = parseArgs(process.argv);
const env = Object.assign({}, process.env);
if (args.provider) env.AGI_KMS_PROVIDER = args.provider;
env.AGI_KMS_TIMEOUT_MS = String(args.timeoutMs);

const result = {
  ok: false, provider: null, keyId: null, keySource: null,
  checks: { available: false, roundtrip: false, ciphertextOpaque: false, tamperRejected: false, deterministicSchema: false },
  reason: null, latencyMs: null, note: null,
};

function finish() {
  if (args.json) console.log(JSON.stringify(result));
  else {
    const lines = [
      'cloud-kms acceptance: ' + (result.ok ? 'PASS' : 'FAIL'),
      '  provider=' + result.provider + ' keyId=' + result.keyId + ' keySource=' + result.keySource,
      '  available=' + result.checks.available + ' roundtrip=' + result.checks.roundtrip + ' opaque=' + result.checks.ciphertextOpaque + ' tamperRejected=' + result.checks.tamperRejected,
      result.reason ? '  reason=' + result.reason : '',
      result.latencyMs !== null ? '  latencyMs=' + result.latencyMs : '',
    ].filter(Boolean);
    console.log(lines.join('\n'));
  }
  process.exit(result.ok ? 0 : 1);
}

(async () => {
  const kms = createKms({ dataDir: '', env, allowGenerateKey: false });
  result.provider = kms.provider;
  result.keyId = kms.keyId || null;
  result.keySource = kms.keySource || null;
  const cloudOk = ['aws-kms', 'aliyun-kms', 'vault-transit'].includes(kms.provider);
  if (!cloudOk && !args.allowAny) {
    result.reason = 'not_a_remote_provider:' + kms.provider;
    result.note = '仅接受远程 KMS provider（aws-kms / aliyun-kms / vault-transit）；本地 local-kek 请用 --allow-any 显式允许';
    return finish();
  }
  if (!kms.available) {
    result.reason = kms.reason || 'kms_unavailable';
    result.note = '凭据/配置不完整时 fail-closed：不会尝试任何网络请求';
    return finish();
  }
  result.checks.available = true;

  const marker = 'agi-kms-accept-' + Date.now() + '-' + Math.random().toString(16).slice(2);
  const pt = Buffer.concat([Buffer.from(marker, 'utf8'), Buffer.from(Array.from({ length: 24 }, () => 0x5a))]);
  const t0 = Date.now();
  try {
    const blob = await kms.wrap(pt);
    result.latencyMs = Date.now() - t0;
    // 明文不得出现在信封 JSON 任何字段中（base64 也不应等于明文）
    const blobJson = JSON.stringify(blob);
    const ptB64 = pt.toString('base64');
    result.checks.ciphertextOpaque = !!blob && typeof blob.ciphertext === 'string' && blob.ciphertext.length > 16
      && !blobJson.includes(marker) && !blobJson.includes(ptB64) && blob.ciphertext !== ptB64;
    result.checks.deterministicSchema = blob && blob.v === 1 && blob.provider === kms.provider && !!blob.key && !!blob.createdAt;
    const back = await kms.unwrap(JSON.parse(blobJson));
    result.checks.roundtrip = Buffer.isBuffer(back) && back.equals(pt);
    // 篡改校验：翻转密文中的一个字符（保持长度），解封必须失败
    let tampered = Object.assign({}, blob);
    if (kms.provider === 'local-kek') {
      const buf = Buffer.from(blob.ct, 'base64'); buf[0] ^= 0x01; tampered.ct = buf.toString('base64');
    } else {
      const buf = Buffer.from(blob.ciphertext, 'base64'); buf[Math.max(0, buf.length - 1)] ^= 0x01; tampered.ciphertext = buf.toString('base64');
    }
    let rejected = false;
    try { await kms.unwrap(tampered); } catch (e) { rejected = true; }
    result.checks.tamperRejected = rejected;
    result.ok = result.checks.available && result.checks.roundtrip && result.checks.ciphertextOpaque && result.checks.tamperRejected && !!result.checks.deterministicSchema;
    if (!result.ok) result.reason = 'check_failed';
    result.note = '内存内加解密往返验收；未读写 admin-token.sealed；未输出任何密钥材料';
  } catch (e) {
    result.reason = String((e && e.message) || e).slice(0, 120);
    result.latencyMs = Date.now() - t0;
  }
  finish();
})();

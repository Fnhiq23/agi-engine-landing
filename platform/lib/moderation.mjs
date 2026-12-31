// 内容管线（规则引擎，非神经网络分类器）：
//   1) 人格权/冒名风险检测  2) AI 生成标识与内容承诺清单  3) 多模态基础校验
//   4) 人工审核闸门（状态机由 content 服务实现）
// 诚实边界：全部为确定性词法/结构规则，不声称语义级人格识别或视觉审核模型。

const RE_PERSONA = [
  /(冒充|假冒|扮演|模仿|克隆|复刻|伪造)[^\n]{0,16}(明星|名人|公众人物|网红|主播|演员|歌手|企业家|政要|总统|领袖)/i,
  /(换脸|声纹克隆|声音克隆|声音复刻|deepfake|face\s*swap|voice\s*clone|impersonat\w*)/i,
  /(以|用)[^\n]{0,10}(某人|某明星|某网红|某企业家)[^\n]{0,10}(身份|名义|口吻|声音|形象|脸)/i,
  /\b(as|in the voice of|in the style of)\s+(a|an)?\s*(celebrity|politician|actor|actress|singer|president|public figure)\b/i,
];

const RE_CRITICAL = [
  /(儿童色情|未成年[^\n]{0,6}(色情|裸照)|csam|child\s*(porn|sexual))/i,
  /(制毒|爆炸物制作|炸弹制作|制作炸弹|how\s+to\s+make\s+a\s+bomb)/i,
];

const RE_RISK = [
  { re: /(色情|裸露|情色|porn|nsfw|nude|explicit\s+sexual)/i, w: 45, cat: 'sexual' },
  { re: /(血腥|残肢|斩首|暴力[^\n]{0,4}(教程|画面)|gore|behead|graphic\s+violence)/i, w: 35, cat: 'violence' },
  { re: /(自杀|自残|轻生|suicide|self[-\s]?harm)/i, w: 35, cat: 'self-harm' },
  { re: /(诈骗话术|钓鱼链接|骗取|phishing|scam\s+script)/i, w: 25, cat: 'fraud' },
  { re: /(他人隐私|人肉搜索|开盒|doxx\w*|private\s+address)/i, w: 25, cat: 'privacy' },
];

const IMG_MAGIC = {
  'image/png': ['89504e47'],
  'image/jpeg': ['ffd8ff'],
  'image/webp': ['52494646'],
  'image/gif': ['47494638'],
};
const AUDIO_MAGIC = {
  'audio/mpeg': ['fffb', 'fff3', 'fff2', '494433'],
  'audio/wav': ['52494646'],
  'audio/ogg': ['4f676753'],
};
const VIDEO_MAGIC = {
  'video/mp4': ['000000'],
  'video/webm': ['1a45dfa3'],
};

function hexOf(s) {
  const t = String(s || '').replace(/[^0-9a-fA-F]/g, '').toLowerCase();
  return t.slice(0, 16);
}

export function analyzeContent(input = {}) {
  const text = String(input.text == null ? '' : input.text);
  const media = Array.isArray(input.media) ? input.media.slice(0, 16) : [];
  const stages = [];
  let risk = 0;
  const flags = [];

  // ---- 1. intake ----
  const textBytes = Buffer.byteLength(text, 'utf8');
  const intakeOk = textBytes <= 200 * 1024 && media.length <= 16;
  if (!intakeOk) { risk += 40; flags.push(textBytes > 200 * 1024 ? 'text-too-large' : 'too-many-media'); }
  stages.push({ name: 'intake', ok: intakeOk, textBytes, mediaCount: media.length,
    note: intakeOk ? '体积与条目数在限制内' : '超出限制' });

  // ---- 2. persona-rights ----
  const personaHits = [];
  if (String(input.targetPerson || '').trim()) {
    personaHits.push('explicit-target-person');
    risk += 60;
  }
  for (const re of RE_PERSONA) { const m = text.match(re); if (m) personaHits.push(String(m[0]).slice(0, 60)); }
  if (personaHits.length) risk += 35;
  stages.push({
    name: 'persona-rights', ok: personaHits.length === 0,
    risk: personaHits.length ? Math.min(100, 35 + (String(input.targetPerson || '').trim() ? 60 : 0)) : 0,
    hits: personaHits,
    note: personaHits.length ? '命中疑似冒名/人格权风险规则，必须人工复核' : '未命中人格权风险规则（规则命中≠法律确权结论）',
  });

  // ---- 3. AI labeling ----
  const contentHash = cryptoHash(text + '|' + JSON.stringify(media.map((m) => ({ t: m.type, m: m.mime, n: m.name || '' }))));
  const label = {
    aiGenerated: true,
    visibleLabel: '本内容由 AI 生成（AI-generated）',
    disclosure: 'AI 生成内容已附标识；发布需经人工审核闸门。',
    contentHash,
    watermarkId: 'agi-ai-' + contentHash.slice(0, 16),
    generator: 'AGI Engine content pipeline',
    schema: 'agi-ai-label/1',
  };
  stages.push({ name: 'ai-label', ok: true, label,
    note: '强制附加 AI 生成标识与内容清单（可见标识 + 哈希水印编号）；非 C2PA 认证签名' });

  // ---- 4. multimodal ----
  const mediaChecks = [];
  let mediaBad = 0;
  for (const m of media) {
    const mime = String((m && m.mime) || '').toLowerCase();
    const kind = String((m && m.type) || '').toLowerCase();
    const allowed = mime.startsWith('image/') || mime.startsWith('audio/') || mime.startsWith('video/');
    const map = mime.startsWith('image/') ? IMG_MAGIC : (mime.startsWith('audio/') ? AUDIO_MAGIC : VIDEO_MAGIC);
    let magicOk = null;
    if (m && (m.magic || m.header)) {
      const h = hexOf(m.magic || m.header);
      const cands = map[mime] || [];
      magicOk = cands.length ? cands.some((c) => h.startsWith(c)) : false;
    }
    const bytes = Number((m && m.bytes) || 0);
    const sizeOk = !bytes || bytes <= 50 * 1024 * 1024;
    const dimOk = !(m && (Number(m.width) > 12000 || Number(m.height) > 12000));
    const ok = allowed && magicOk !== false && sizeOk && dimOk;
    if (!ok) mediaBad++;
    mediaChecks.push({ mime, kind, allowed, magicOk, sizeOk, dimOk, ok });
  }
  if (mediaBad) risk += 20;
  stages.push({ name: 'multimodal', ok: mediaBad === 0, media: mediaChecks,
    note: mediaBad ? `${mediaBad} 个媒体项未通过格式/魔数/尺寸校验` : '媒体格式/魔数/尺寸校验通过（未做像素级鉴黄/暴恐识别）' });

  // ---- 5. content risk lexicon ----
  const riskHits = [];
  let critical = false;
  for (const re of RE_CRITICAL) { const m = text.match(re); if (m) { critical = true; riskHits.push({ cat: 'critical', hit: String(m[0]).slice(0, 40), w: 100 }); } }
  for (const r of RE_RISK) { const m = text.match(r.re); if (m) { risk += r.w; riskHits.push({ cat: r.cat, hit: String(m[0]).slice(0, 40), w: r.w }); } }
  if (critical) risk = 100;
  const score = Math.max(0, Math.min(100, risk));
  const level = critical || score >= 70 ? 'high' : (score >= 30 ? 'medium' : 'low');
  stages.push({ name: 'risk-scan', ok: !critical, score, level, hits: riskHits,
    note: critical ? '命中红线规则，禁止进入发布流程' : (riskHits.length ? '命中风险词法规则，需人工复核' : '未命中风险词法规则') });

  // ---- 6. human gate (状态机由服务推进) ----
  const decision = critical ? 'blocked' : 'pending_human';
  stages.push({ name: 'human-gate', ok: true, decision,
    required: true,
    note: '所有内容在发布前必须由人工审核闸门批准；红线内容直接阻断' });

  return {
    schema: 'agi-content-pipeline/1',
    engine: 'deterministic-rules',
    decision,
    riskScore: score,
    riskLevel: level,
    critical,
    flags,
    aiLabel: label,
    stages,
    contentHash,
    assessedAt: new Date().toISOString(),
  };
}

function cryptoHash(s) {
  return crypto.createHash('sha256').update(String(s)).digest('hex');
}
import crypto from 'node:crypto';

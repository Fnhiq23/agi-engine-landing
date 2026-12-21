#!/usr/bin/env node
/**
 * neuro_router_v2_verify.js —— 本体大脑神经路由 v2 纯JS前向 + 与torch parity 验证
 * 逐层 Linear+ReLU 映射到纯JS，加载导出权重，对 parity 样本比对 argmax。
 */
const fs = require('fs');
const path = require('path');
const HERE = __dirname;

const W = JSON.parse(fs.readFileSync(path.join(HERE, 'neuro_router_v2_weights.json'), 'utf8'));
const PARITY = JSON.parse(fs.readFileSync(path.join(HERE, 'output', 'eval', 'neuro_router_v2_parity.json'), 'utf8'));

// 与 Python tokens() 严格等价
const STOP = new Set((W.stop_chars || '').split(''));
function tokens(text) {
  const s = String(text || '').toLowerCase();
  const toks = [];
  // 英文/数字词 [a-z]{2,}|\d+
  const re = /[a-z]{2,}|\d+/g;
  let m;
  while ((m = re.exec(s)) !== null) toks.push('w:' + m[0]);
  // 中文单字
  const zh = Array.from(s).filter(c => c >= '\u4e00' && c <= '\u9fff');
  for (const c of zh) if (!STOP.has(c)) toks.push('c:' + c);
  for (let i = 0; i < zh.length - 1; i++) {
    if (!STOP.has(zh[i]) || !STOP.has(zh[i+1])) toks.push('b:' + zh[i] + zh[i+1]);
  }
  return toks;
}
function oovHash(x, mod) {
  // 与 Python 一致：逐 codePoint，h=(h*131+cp)%1e9+7，再%mod
  let h = 0;
  for (const c of Array.from(x)) h = (h * 131 + c.codePointAt(0)) % 1000000007;
  return h % mod;
}
function featWord(text) {
  const d = Object.keys(W.vocab).length;
  const v = new Array(W.n_in).fill(0);
  for (const x of tokens(text)) {
    if (Object.prototype.hasOwnProperty.call(W.vocab, x)) v[W.vocab[x]] += 1.0;
    else v[d + oovHash(x, W.n_oov_hash)] += 0.5;
  }
  let n = 0; for (const x of v) n += x * x; n = Math.sqrt(n);
  return n > 0 ? v.map(x => x / n) : v;
}
function linear(x, layer) {
  const Wr = layer.W, b = layer.b, o = new Array(b.length);
  for (let r = 0; r < b.length; r++) {
    let s = b[r], w = Wr[r];
    for (let c = 0; c < w.length; c++) s += x[c] * w[c];
    o[r] = s;
  }
  return o;
}
function relu(x) { return x.map(v => v > 0 ? v : 0); }
function route(text) {
  let z = featWord(text);
  const layers = W.layers;
  for (let i = 0; i < layers.length - 1; i++) z = relu(linear(z, layers[i]));
  const logits = linear(z, layers[layers.length - 1]);
  let best = 0;
  for (let q = 1; q < logits.length; q++) if (logits[q] > logits[best]) best = q;
  const mx = Math.max.apply(null, logits);
  const ex = logits.map(v => Math.exp(v - mx));
  const sm = ex.reduce((a,b) => a+b, 0);
  return { action: W.actions[best], index: best, conf: ex[best]/sm,
           probs: ex.map(v => v/sm), logits, engine: 'neural-router-v2' };
}

// ── parity 验证 ───────────────────────────────────────────────────
let hit = 0, total = 0;
const misses = [];
for (const row of PARITY.rows) {
  const r = route(row.id);
  total++;
  if (r.index === row.argmax) hit++;
  else misses.push({ id: row.id, want: row.action, got: r.action,
                     wantIdx: row.argmax, gotIdx: r.index });
}
const result = {
  module: 'neuro_router_v2_verify',
  parity: `${hit}/${total}`,
  allMatch: hit === total,
  misses,
  sample: route(PARITY.rows[0] ? PARITY.rows[0].id : '拟合公式'),
};
console.log(JSON.stringify(result, null, 2));
if (typeof window !== 'undefined') window.NeuroRouterV2Verify = result;
process.exitCode = hit === total ? 0 : 1;

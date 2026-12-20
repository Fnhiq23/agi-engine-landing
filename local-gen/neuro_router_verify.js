/**
 * 验证本体大脑神经路由的 JS↔torch 数学等价 + 特征抽取一致。
 * 用法：node neuro_router_verify.js
 * 输出写入 output/eval/neuro_brain_router_parity_verify.json
 */
const fs = require('fs');
const path = require('path');
const E = require('./neuro_router_engine.js');

const HERE = __dirname;
const W = JSON.parse(fs.readFileSync(path.join(HERE, 'neuro_brain_router_weights.json'), 'utf8'));
const P = JSON.parse(fs.readFileSync(path.join(HERE, 'output/eval/neuro_brain_router_parity.json'), 'utf8'));

let ok = 0, total = 0, maxAbsDiff = 0;
const rows = [];
for (const r of P.rows) {
  const logits = E.forwardFeats(r.feats, W);
  const jsArg = logits.indexOf(Math.max(...logits));
  const pyArg = P.actions.indexOf(r.action); // parity 里 argmax 直接用
  const pyArgActual = r.argmax;
  const d = Math.max(...logits.map((v, i) => Math.abs(v - r.logits[i])));
  maxAbsDiff = Math.max(maxAbsDiff, d);
  const match = jsArg === pyArgActual;
  rows.push({ action: r.action, pyArg: pyArgActual, jsArg, match, maxAbsDiff: +d.toFixed(4) });
  total++; if (match) ok++;
}

// 顺带验证特征抽取一致：文本哈希桶数、形状维度
const featCheck = {
  textHashDim: E.textHashFeats('拟合曲线').length,
  shapeDim: E.shapeFeats([[0, 0], [0.5, 0.5], [1, 1]]).length,
  expected: [E.N_HASH, E.N_SHAPE],
};

const result = {
  module: 'neuro_brain_router',
  rate: +(ok / total).toFixed(4),
  ok, total,
  maxAbsDiff: +maxAbsDiff.toFixed(4),
  featCheck,
  rows,
};
fs.writeFileSync(path.join(HERE, 'output/eval/neuro_brain_router_parity_verify.json'),
  JSON.stringify(result, null, 2));
console.log(JSON.stringify(result, null, 2));

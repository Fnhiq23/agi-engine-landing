/* JS↔torch 权重数学等价验证（Node）：用导出的 NEURO_BRAIN_W 跑纯 JS 前向，
 * 逐个 parity 样本比对 argmax 与 Python 是否一致。可复现，零外部依赖。
 * 用法: node neuro_brain_verify.js
 */
const fs = require('fs');
const path = require('path');
const E = require('./neuro_brain_engine.js');
const DIR = __dirname;
const W = JSON.parse(fs.readFileSync(path.join(DIR, 'neuro_brain_weights.json'), 'utf8'));
const P = JSON.parse(fs.readFileSync(path.join(DIR, 'output/eval/neuro_brain_parity.json'), 'utf8'));

function forwardFromNormalized(pts, W) {
  let pooled = null;
  for (const p of pts) {
    let h = E.relu(E.linear(p, W.point_mlp[0]));
    h = E.relu(E.linear(h, W.point_mlp[1]));
    if (pooled === null) pooled = h.slice();
    else for (let d = 0; d < h.length; d++) pooled[d] += h[d];
  }
  for (let d = 0; d < pooled.length; d++) pooled[d] /= pts.length;
  let z = E.relu(E.linear(pooled, W.head[0]));
  z = E.relu(E.linear(z, W.head[1]));
  return E.linear(z, W.out);
}

let ok = 0, total = 0, maxDiff = 0;
const rows = [];
for (const r of P.rows) {
  const logits = forwardFromNormalized(r.points, W);
  const jsArg = logits.indexOf(Math.max(...logits));
  const pyArg = r.logits.indexOf(Math.max(...r.logits));
  const diff = Math.max(...logits.map((v, i) => Math.abs(v - r.logits[i])));
  maxDiff = Math.max(maxDiff, diff);
  const match = jsArg === pyArg;
  rows.push({ id: r.id, label: r.label, pyArg, jsArg, match, maxAbsDiff: +diff.toFixed(4) });
  total++;
  if (match) ok++;
}
const summary = { ok, total, rate: +(ok / total).toFixed(4), maxAbsDiff: +maxDiff.toFixed(4), rows };
console.log(JSON.stringify(summary, null, 2));
fs.writeFileSync(path.join(DIR, 'output/eval/neuro_brain_parity_verify.json'), JSON.stringify(summary, null, 2));
if (ok !== total) process.exit(1);

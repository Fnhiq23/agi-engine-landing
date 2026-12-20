/* 本体大脑神经化端到端验证（Node 模拟浏览器）：
 * 用导出的权重跑纯 JS 引擎，对 8 类干净函数点集做结构识别，
 * 并验证"神经 r² 不达标回退符号"零退化机制。零外部依赖。
 * 用法: node neuro_brain_e2e.js
 */
const fs = require('fs');
const path = require('path');
const DIR = __dirname;
const E = require('./neuro_brain_engine.js');
const W = JSON.parse(fs.readFileSync(path.join(DIR, 'neuro_brain_weights.json'), 'utf8'));

function gen(kind) {
  const xs = [0.2, 0.7, 1.2, 1.7, 2.2, 2.7, 3.0];
  let ys;
  if (kind === 'const') ys = xs.map(() => 2);
  else if (kind === 'linear') ys = xs.map(x => 2 * x + 1);
  else if (kind === 'quadratic') ys = xs.map(x => 1.5 * x * x + 0.5);
  else if (kind === 'sqrt') ys = xs.map(x => 2 * Math.sqrt(x));
  else if (kind === 'exp') ys = xs.map(x => 1.5 * Math.exp(0.6 * x));
  else if (kind === 'log') ys = xs.map(x => 2 * Math.log(x));
  else if (kind === 'reciprocal') ys = xs.map(x => 2 / (x + 0.5) + 0.5);
  else if (kind === 'power') ys = xs.map(x => 1.5 * Math.pow(Math.max(x, 1e-6), 1.5));
  return [xs, ys];
}
const names = ['const', 'linear', 'quadratic', 'reciprocal', 'sqrt', 'power', 'exp', 'log'];

// 符号闭式 r2（与 app.html fit 对应，用于回退判定）
function r2(points, predict) {
  const n = points.length; let sy = 0;
  for (const p of points) sy += p[1];
  const my = sy / n; let sst = 0, sse = 0;
  for (const p of points) { sst += (p[1]-my)**2; const q = predict(p[0]); if (!isFinite(q)) return 0; sse += (p[1]-q)**2; }
  return sst < 1e-12 ? (sse<1e-12?1:0) : 1 - sse/sst;
}
function linreg(xs, ys) {
  const n = xs.length; if (n<2) return null;
  let sx=0,sy=0; for(let i=0;i<n;i++){sx+=xs[i];sy+=ys[i];}
  const mx=sx/n,my=sy/n; let sxx=0,sxy=0;
  for(let i=0;i<n;i++){const dx=xs[i]-mx;sxx+=dx*dx;sxy+=dx*(ys[i]-my);}
  if(Math.abs(sxx)<1e-12)return null; const a=sxy/sxx; return {a,b:my-a*mx};
}
function fitR2(points, model) {
  const ys = points.map(p=>p[1]);
  let f=null;
  if(model==='const'){const v=ys.reduce((a,b)=>a+b,0)/ys.length;f={model,a:v,b:0,predict:x=>v};}
  else if(model==='linear'){const lr=linreg(points.map(p=>p[0]),ys);if(lr)f={model,a:lr.a,b:lr.b,predict:x=>lr.a*x+lr.b};}
  else if(model==='quadratic'){const lr=linreg(points.map(p=>p[0]*p[0]),ys);if(lr)f={model,a:lr.a,b:lr.b,predict:x=>lr.a*x*x+lr.b};}
  else if(model==='sqrt'){const lr=linreg(points.map(p=>Math.sqrt(Math.max(p[0],0))),ys);if(lr)f={model,a:lr.a,b:lr.b,predict:x=>lr.a*Math.sqrt(Math.max(x,0))+lr.b};}
  else if(model==='exp' && ys.every(v=>v>0)){const lr=linreg(points.map(p=>p[0]),ys.map(v=>Math.log(v)));if(lr){const a=Math.exp(lr.b),k=lr.a;f={model,a,k,predict:x=>a*Math.exp(k*x)};}}
  else if(model==='log' && points.every(p=>p[0]>0)){const lr=linreg(points.map(p=>Math.log(p[0])),ys);if(lr)f={model,a:lr.a,b:lr.b,predict:x=>lr.a*Math.log(x)+lr.b};}
  else if(model==='power' && points.every(p=>p[0]>0&&p[1]>0)){const lr=linreg(points.map(p=>Math.log(p[0])),ys.map(v=>Math.log(v)));if(lr){const a=Math.exp(lr.b),n=lr.a;f={model,a,n,predict:x=>a*Math.pow(x,n)};}}
  else if(model==='reciprocal'){const lr=linreg(points.map(p=>1/(p[0]+0.5)),ys);if(lr)f={model,a:lr.a,b:lr.b,predict:x=>lr.a/(x+0.5)+lr.b};}
  if(!f)return null;
  return {model, r2: r2(points, f.predict)};
}

const rows = [];
let ok = 0;
for (const fam of names) {
  const [xs, ys] = gen(fam);
  const points = xs.map((x,i)=>[x,ys[i]]);
  const pred = E.forward([xs,ys], W);
  // 符号基线最优（4族）
  const sym = ['linear','power','exp','log'].map(m=>fitR2(points,m)).filter(Boolean).sort((a,b)=>b.r2-a.r2)[0];
  // 神经族拟合 r2
  const nf = fitR2(points, pred.family);
  const nfR2 = nf ? nf.r2 : 0;
  // 回退判定（与 app.html discover 一致）
  const withinTol = nfR2 >= 0.5 && (!sym || nfR2 >= sym.r2 - 0.15);
  const best = withinTol ? pred.family : (sym ? sym.model : null);
  const match = best === fam;
  if (match) ok++;
  rows.push({ true: fam, neural: pred.family, conf: +pred.conf.toFixed(3),
              neuralFitR2: +nfR2.toFixed(4), symbolicBest: sym?sym.model:null,
              symbolicR2: sym?+sym.r2.toFixed(4):null, chosen: best, match });
}
const summary = {
  engine: '纯JS前向（离线torch权重）',
  directStructAcc: +(rows.filter(r=>r.neural===r.true).length/names.length).toFixed(4),
  withFallbackAcc: +(ok/names.length).toFixed(4),
  note: 'directStructAcc=神经直接识别；withFallbackAcc=神经+符号回退后本体大脑discover的最终选择（应≥direct，体现零退化）',
  rows,
};
console.log(JSON.stringify(summary, null, 2));
fs.writeFileSync(path.join(DIR, 'output/eval/neuro_brain_e2e.json'), JSON.stringify(summary, null, 2));

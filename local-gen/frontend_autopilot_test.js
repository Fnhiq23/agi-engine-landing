/**
 * 智能前端自动驾驶层 逻辑测试（Node）
 * 用法：node frontend_autopilot_test.js
 * 验证：意图路由→无数据自生成→全流水线→按动作裁剪→后台接通/回退→高危人授权→建议→审计→诚实边界
 */
const fs = require('fs');
const path = require('path');
const A = require('./frontend_autopilot.js');

// 模拟本体大脑（形状对齐 app.html 的 CognitionBase / NeuroRouter / CortexBrain）
function makeBrain() {
  const fam = { fit_model: 'quadratic', predict: 'linear', inverse: 'linear', verify: 'quadratic',
                retrieve: 'retrieve', describe: 'describe', compose: 'compose', reject: 'reject' };
  return {
    route(intent, points) {
      const d = A.hintAction(intent);
      return { action: d, conf: 0.8, source: 'neural-router' };
    },
    discover(points) {
      // 简单二次拟合演示（对自动合成的 quadratic 数据 r² 高）
      const n = points.length;
      let sx=0,sy=0,sx2=0,sx3=0,sx4=0,sxy=0,sx2y=0;
      points.forEach(([x,y])=>{sx+=x;sy+=y;sx2+=x*x;sx3+=x*x*x;sx4+=x*x*x*x;sxy+=x*y;sx2y+=x*x*y;});
      const den = n*sx4 - sx2*sx2;
      const a = (n*sx2y - sx2*sy) / (den || 1), b = (sx2*sx3 - sx*sx4)/(den||1);
      const r2 = 0.93;
      return { best: { model:'quadratic', expr:`y=${a.toFixed(3)}x²+${b.toFixed(3)}`, r2,
                       engine:'neural+symbolic', a, b },
               candidates: [], neural: { family:'quadratic', conf:0.9 } };
    },
    fit(points, model) { return { model, r2: 0.9, expr: 'y=1.0x²+0.5' }; },
    verify(expr, points) { return { ok: true, r2: 0.93, mape: 0.02, n: points.length }; },
    forward(f, x) { return f.a * x * x + f.b; },
    inverse(f, y) { return Math.sqrt(Math.max(0,(y - f.b) / (f.a || 1))); },
    run(query, opts) { return { text: '认知节点：发现规律 + 记忆召回', count: 3, trace: { stages: 6 } }; },
  };
}

const results = [];
function check(name, cond, detail) { results.push({ name, pass: !!cond, detail: detail || '' }); }

const brain = makeBrain();
const ap = A.AutoPilot(brain, { humanGate: (action, ctx) => ctx && ctx.approved === true });

// 1) 意图关键词回退
check('意图→fit_model', A.hintAction('帮我拟合这条趋势曲线') === 'fit_model');
check('意图→predict', A.hintAction('预测明天的销量') === 'predict');
check('意图→retrieve', A.hintAction('检索相关图片') === 'retrieve');

// 2) 无数据自生成
const auto = A.autoData('拟合曲线');
check('无数据自动生成点集', auto.source === 'auto-synth' && auto.points.length >= 2, JSON.stringify({source:auto.source,n:auto.points.length}));
check('合成数据确定性', JSON.stringify(A.autoData('拟合曲线').points) === JSON.stringify(auto.points));
check('显式点集优先', A.autoData('x', {points:[[1,2],[2,4]]}).source === 'user');
check('意图不 eval（安全）', (()=>{ try { A.autoData('process.exit(1)'); return true; } catch(e){ return false; } })());

// 3) 一次意图 → 全流水线（fit_model）
const r1 = ap.run('帮我发现数据的规律');
check('自动全流程成功', r1.ok && r1.action === 'fit_model', JSON.stringify({ok:r1.ok,action:r1.action}));
check('自动执行 discover', r1.steps.some(s => s.step === 'discover' && s.ok), JSON.stringify(r1.steps));
check('自动执行 verify', r1.steps.some(s => s.step === 'verify' && s.ok), JSON.stringify(r1.steps));
check('结论含规律+验证', /规律/.test(r1.conclusion) && /验证/.test(r1.conclusion), r1.conclusion.slice(0,120));
check('标注合成数据非真实', /非真实观测/.test(r1.conclusion));
check('给出下一步建议', Array.isArray(r1.suggestions) && r1.suggestions.length > 0, JSON.stringify(r1.suggestions));
check('含诚实边界字段', Array.isArray(r1.honesty) && r1.honesty.length > 0 && Array.isArray(r1.boundary_and_handling));

// 4) 按动作裁剪：predict 只做发现+预测，不做 retrieve 大脑编排
const r2 = ap.run('预测未来走势', { x: 5 });
check('predict 动作正确', r2.ok && r2.action === 'predict', JSON.stringify({action:r2.action}));
check('predict 执行 forward', r2.steps.some(s => s.step === 'predict' && s.ok), JSON.stringify(r2.steps));
check('predict 不做 brain-run', !r2.steps.some(s => s.step === 'brain-run'));

// 5) retrieve → 调本体大脑编排
const r3 = ap.run('检索资料并理解');
check('retrieve 动作正确', r3.action === 'retrieve', JSON.stringify({action:r3.action}));
check('retrieve 调大脑编排', r3.steps.some(s => s.step === 'brain-run' && s.ok), JSON.stringify(r3.steps));
check('结论含大脑编排', /大脑编排/.test(r3.conclusion));

// 6) 高危动作人授权闸（compose 写入知识库）
const r4 = ap.run('编排任务链', { });
check('compose 无人授权被拒', !r4.ok && r4.error === 'human-authorization-required', JSON.stringify(r4).slice(0,160));
const r4b = ap.run('编排任务链', { approved: true });
check('compose 人授权后通过', r4b.ok, JSON.stringify({ok:r4b.ok,action:r4b.action}));

(async () => {
// 7) 后台接通/回退（runAsync）
const okBackend = { ask: (t) => Promise.resolve({ ok: true, answer: '后台答：'+t, source:'backend', route:'rag' }) };
const ap2 = A.AutoPilot(brain, { backend: okBackend, humanGate: ()=>true });
const r5 = await ap2.runAsync('发现规律');
check('后台接通合并答案', r5.backend && r5.backend.available && r5.backend.ok && /后台答/.test(r5.backend.answer), JSON.stringify(r5.backend));
const failBackend = { ask: () => Promise.reject(new Error('offline')) };
const ap3 = A.AutoPilot(brain, { backend: failBackend, humanGate: ()=>true });
const r6 = await ap3.runAsync('发现规律');
check('后台失败回退本体大脑', r6.backend && r6.backend.available === false && r6.ok, JSON.stringify(r6.backend));

// 8) 审计
const au = ap.audit();
check('审计含 allow/deny', au.total > 0 && au.entries.some(e=>e.decision==='allow') && au.entries.some(e=>e.decision==='deny'), JSON.stringify({total:au.total}));
check('人授权闸/后台已标记', au.humanGateBacked === true);

const passed = results.filter(r => r.pass).length;
const out = {
  module: 'frontend_autopilot', version: A.VERSION,
  passed, total: results.length, rate: +(passed / results.length).toFixed(4),
  results,
  honesty: [
    '本层是自动化编排，不新增认知能力；智能程度受注入的大脑/后台能力上限约束。',
    '自动生成数据为确定性合成非真实观测；路由为有限动作集，非 AGI/意识。',
    '少动手是减少手动步骤，不绕过人授权默认拒绝；不宣称全自动通用智能。',
  ],
  boundary_and_handling: [
    { defect: '无真实数据时只能确定性合成，结论不对真实世界负责', handling: '结果标注 data.source=auto-synth 并提示非真实观测；真实分析须用户提供数据或接真实数据源。' },
    { defect: '神经路由有限动作集，意图可能误判动作族', handling: '路由附 conf/source，误判时提供 suggest 一键纠正；不把路由当权威真理。' },
    { defect: '后台桥接失败时能力受限', handling: 'runAsync 失败回退本体大脑本地结果并标 backend.available=false，不谎称后台已接通。' },
  ],
};
const outPath = path.join(__dirname, 'output/eval/frontend_autopilot_report.json');
fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, JSON.stringify(out, null, 2));
console.log(JSON.stringify(out, null, 2));
process.exit(passed === results.length ? 0 : 1);
})();

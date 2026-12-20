/**
 * 类互联网根 / Agent 底座 逻辑测试（Node）
 * 用法：node agent_root_test.js
 * 验证：注册→default-deny→授权→四类任务路由→神经桥接→撤销→沙箱白名单→审计
 */
const fs = require('fs');
const path = require('path');
const A = require('./agent_root.js');

// 内存存储
function memStore() {
  const m = {};
  return { getItem: k => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = v; } };
}

// 模拟神经路由（真机接入 window.NeuroRouter.route；这里用一个确定性映射验证桥接逻辑）
function fakeRouter(intent) {
  const map = {
    '验证': 'verify', '检索': 'retrieve', '组合': 'compose', '描述': 'describe',
    '拒绝': 'reject', '预测': 'predict', '拟合': 'fit_model'
  };
  let action = null;
  for (const k of Object.keys(map)) if (String(intent).indexOf(k) >= 0) { action = map[k]; break; }
  return { action: action, conf: action ? 0.8 : 0.0 };
}

const results = [];
function check(name, cond, detail) {
  results.push({ name, pass: !!cond, detail: detail || '' });
}

// 1) 注册中心
const reg = A.RootRegistry(memStore());
const r1 = reg.register({ id: 'agent-work-1', name: '工作代理A', tasks: ['work', 'learn'], tier: 'interactive', description: '测试' });
check('注册成功', r1.ok && r1.state === 'declared', JSON.stringify(r1));
check('default-deny 未授权', reg.audit().allDefaultDeny === true, JSON.stringify(reg.audit()));
check('无端点字段', reg.audit().noEndpoints === true, '');

// 2) 未授权时禁止建沙箱、禁止派任务
check('未授权无沙箱', reg.sandboxFor('agent-work-1') === null, '');
const bus = A.AgentBus(reg, fakeRouter);
const d0 = bus.dispatch('agent-work-1', 'work', '组合任务');
check('未授权派任务被拒', !d0.ok && d0.error === 'not-authorized', JSON.stringify(d0));

// 3) 授权
reg.authorize('agent-work-1');
check('授权后沙箱最小权限(interactive)', reg.sandboxFor('agent-work-1') === 'allow-scripts allow-forms', reg.sandboxFor('agent-work-1'));

// 4) 四类任务通道 + 神经路由桥接
const d1 = bus.dispatch('agent-work-1', 'work', '组合任务');
check('work 通道神经路由→compose', d1.ok && d1.envelope.decision.action === 'compose', JSON.stringify(d1.envelope && d1.envelope.decision));
const d2 = bus.dispatch('agent-work-1', 'learn', '描述函数');
check('learn 通道神经路由→describe', d2.ok && d2.envelope.decision.action === 'describe', JSON.stringify(d2.envelope && d2.envelope.decision));

// 注册一个四类全开的代理验证 chat/trade
reg.register({ id: 'agent-all', name: '全通道代理', tasks: ['work', 'chat', 'learn', 'trade'], tier: 'readonly' });
reg.authorize('agent-all');
const d3 = bus.dispatch('agent-all', 'chat', '检索资料');
check('chat 通道神经路由→retrieve', d3.ok && d3.envelope.decision.action === 'retrieve', JSON.stringify(d3.envelope && d3.envelope.decision));
const d4 = bus.dispatch('agent-all', 'trade', '验证账本');
check('trade 通道神经路由→verify', d4.ok && d4.envelope.decision.action === 'verify', JSON.stringify(d4.envelope && d4.envelope.decision));

// 5) 任务白名单回退：trade 通道不含 describe，若神经给 describe 应回退
const d5 = bus.dispatch('agent-all', 'trade', '描述一下');
check('trade 通道白名单回退', d5.ok && A.TASK_ACTIONS.trade.indexOf(d5.envelope.decision.action) >= 0 && d5.envelope.decision.source === 'task-fallback', JSON.stringify(d5.envelope && d5.envelope.decision));

// 6) 越权任务被拒（agent-work-1 未注册 chat）
const d6 = bus.dispatch('agent-work-1', 'chat', '检索');
check('越权任务被拒', !d6.ok && d6.error === 'task-not-in-scope', JSON.stringify(d6));

// 7) 撤销后前向失效
reg.revoke('agent-all');
check('撤销后无沙箱', reg.sandboxFor('agent-all') === null, '');
const d7 = bus.dispatch('agent-all', 'trade', '验证');
check('撤销后派任务被拒', !d7.ok && d7.error === 'not-authorized', JSON.stringify(d7));

// 8) 审计
const ba = bus.audit();
check('四类通道日志齐全', ['work','chat','learn','trade'].every(t => ba.byTask[t] > 0), JSON.stringify(ba.byTask));
check('路由已桥接', ba.routerBacked === true, '');

const passed = results.filter(r => r.pass).length;
const out = {
  module: 'agent_root',
  version: A.VERSION,
  passed, total: results.length,
  rate: +(passed / results.length).toFixed(4),
  results,
  honesty: [
    '本机、同源、沙箱内的阶段性底座验证，不是公网互联网根服务器。',
    '第三方进驻须经能力卡校验 + 人授权，非自动信任；default-deny。',
    '四类是消息路由通道，不是已服务全球用户的生产交易系统。',
    '神经路由为有限动作集意图分发，非 AGI/意识；"无限逼近 AGI"是宪法愿景锚点。',
  ],
};
const outPath = path.join(__dirname, 'output/eval/agent_root_report.json');
fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, JSON.stringify(out, null, 2));
console.log(JSON.stringify(out, null, 2));
process.exit(passed === results.length ? 0 : 1);

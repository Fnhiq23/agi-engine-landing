// 桥接验证：AgentBus 注入真实 CognitionBase.math.route 风格的 router，四类任务全通
const A = require('/workspace/agi-engine-landing/local-gen/agent_root.js');
// 用 neuro_router_app_test 已验证的真实引擎权重做真实路由
const fs = require('fs');
const E = require('/workspace/agi-engine-landing/local-gen/neuro_router_engine.js');
const W = JSON.parse(fs.readFileSync('/workspace/agi-engine-landing/local-gen/neuro_brain_router_weights.json','utf8'));
const realRouter = function(intent, points){
  const r = E.route(intent, points, W);
  return { action: r.action, conf: r.conf };
};
const m = {}; const store = { getItem:k=>k in m?m[k]:null, setItem:(k,v)=>{m[k]=v;} };
const reg = A.RootRegistry(store);
const bus = A.AgentBus(reg, realRouter);
// 注册四类全开代理并授权
reg.register({id:'real-agent', name:'真实神经路由代理', tasks:['work','chat','learn','trade'], tier:'interactive'});
reg.authorize('real-agent');
const cases = [
  ['work','组合任务'], ['chat','检索资料'], ['learn','描述函数'], ['trade','验证账本']
];
let ok=0;
for (const [task,intent] of cases){
  const r = bus.dispatch('real-agent', task, intent, null);
  console.log(task, intent, '->', r.ok ? r.envelope.decision.action+'/'+r.envelope.decision.source+'/'+r.envelope.decision.conf.toFixed(2) : r.error);
  if (r.ok && r.envelope.decision.source==='neural-router') ok++;
}
console.log('真实神经路由桥接', ok+'/'+cases.length);
// 确认 bridge 用的是真实权重（非 fake）
console.log('权重层数', W.layers.length, '动作数', W.actions.length);

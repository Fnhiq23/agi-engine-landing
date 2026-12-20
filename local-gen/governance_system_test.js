/**
 * 用户与 Agent 治理体系 逻辑测试（Node）
 * 用法：node governance_system_test.js
 * 验证：用户分权→RBAC→配额→高危人授权→Agent生命周期→策略覆盖→审计→撤销终态→诚实边界
 */
const fs = require('fs');
const path = require('path');
const G = require('./governance_system.js');
const A = require('./agent_root.js');

function memStore() {
  const m = {};
  return { getItem: k => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = v; } };
}
// 人授权闸：仅当 ctx.approved === true 时通过
const humanGate = (action, ctx) => !!(ctx && ctx.approved);
const AP = { approved: true };

const results = [];
function check(name, cond, detail) { results.push({ name, pass: !!cond, detail: detail || '' }); }

// 复用 AgentRoot 注册中心作为权威源
const reg = A.RootRegistry(memStore());
reg.register({ id: 'agent-a', name: 'AgentA', tasks: ['work'] });
const gov = G.Governance(memStore(), { humanGate, registry: reg });

// 1) 用户分权注册（owner 加人，须人授权）
const u1 = gov.addUser('system', 'owner-1', 'owner', AP);
check('注册 owner 成功', u1.ok && u1.role === 'owner', JSON.stringify(u1));
const u2 = gov.addUser('owner-1', 'admin-1', 'admin', AP);
check('owner 注册 admin 成功', u2.ok);
const u3 = gov.addUser('owner-1', 'member-1', 'member', AP);
check('owner 注册 member 成功', u3.ok);
const u4 = gov.addUser('owner-1', 'guest-1', 'guest', AP);
check('owner 注册 guest 成功', u4.ok);

// 2) RBAC：member 可发信，不可改策略
check('member 可发信', gov.check('member-1', 'mail.send', null, 'inbox').allow === true);
const chg = gov.check('member-1', 'policy.change', AP, 'x');
check('member 不可改策略', !chg.allow && chg.reason === 'capability-denied', JSON.stringify(chg));
check('guest 无权发信', gov.check('guest-1', 'mail.send', null, 'x').reason === 'capability-denied');
check('未注册用户 default-deny', gov.check('stranger', 'mail.send', null, 'x').reason === 'unknown-user');

// 3) 高危动作须人授权（即便 owner 有 RBAC 权能）
const noHuman = gov.check('owner-1', 'quota.set', null, 'member-1');
check('高危无人授权被拒', !noHuman.allow && noHuman.reason === 'human-authorization-required', JSON.stringify(noHuman));
const withHuman = gov.check('owner-1', 'quota.set', AP, 'member-1');
check('高危人授权后通过', withHuman.allow === true, JSON.stringify(withHuman));

// 4) Agent 生命周期
check('初始态 declared', gov.agentState('agent-a') === 'declared');
const t1 = gov.transitionAgent('owner-1', 'agent-a', 'granted', AP);
check('declared→granted', t1.ok && t1.to === 'granted', JSON.stringify(t1));
check('授权态同步注册中心', reg.get('agent-a').state === 'granted');
const t2 = gov.transitionAgent('owner-1', 'agent-a', 'suspended', AP);
check('granted→suspended', t2.ok && t2.to === 'suspended');
const t3 = gov.transitionAgent('owner-1', 'agent-a', 'revoked', AP);
check('suspended→revoked 终态', t3.ok && t3.forwardOnly === true, JSON.stringify(t3));
const t4 = gov.transitionAgent('owner-1', 'agent-a', 'granted', AP);
check('revoked 不可复活(终态)', !t4.ok && t4.error === 'illegal-transition', JSON.stringify(t4));
check('吊销同步注册中心', reg.get('agent-a').state === 'revoked');
// 非法迁移 declared→suspended（新 agent）
reg.register({ id: 'agent-b', name: 'AgentB', tasks: ['chat'] });
check('declared 不可直接 suspended', gov.transitionAgent('owner-1', 'agent-b', 'suspended', AP).error === 'illegal-transition');

// 5) 高危生命周期无人授权被拒
reg.register({ id: 'agent-c', name: 'AgentC', tasks: ['work'] });
check('授权Agent无人授权被拒', gov.transitionAgent('owner-1', 'agent-c', 'granted', null).error === 'human-authorization-required');

// 6) 策略覆盖：owner 显式授予 guest 发信权
const p1 = gov.setPolicy('owner-1', 'guest-1', 'mail.send', true, AP);
check('策略覆盖成功', p1.ok);
check('guest 经策略获权可发信', gov.check('guest-1', 'mail.send', null, 'x').allow === true);
const p2 = gov.setPolicy('owner-1', 'guest-1', 'mail.send', false, AP);
check('策略显式拒绝覆盖', p2.ok && !gov.check('guest-1', 'mail.send', null, 'x').allow);
// member 不可设策略
check('member 不可设策略', gov.setPolicy('member-1', 'guest-1', 'mail.send', true, AP).error === 'no-capability');

// 7) 审计：须 audit.read 权能；记录决策
const log = gov.auditLog('owner-1');
check('owner 可读审计', log.ok && log.entries.length > 0, 'entries=' + log.entries.length);
check('guest 不可读审计', !gov.auditLog('guest-1').ok);
check('审计含 deny 决策', log.entries.some(e => e.decision === 'deny'));

// 8) 治理自审
const au = gov.audit();
check('default-deny 声明', au.defaultDenyUnknownUser === true);
check('高危动作列入人授权', au.highRiskRequiresHuman.indexOf('policy.change') >= 0);
check('吊销终态', au.revokedIsTerminal === true);
check('无公网端点', au.noEndpoints === true);
check('角色计数非空', Object.values(au.users).reduce((a, b) => a + b, 0) >= 4, JSON.stringify(au.users));

const passed = results.filter(r => r.pass).length;
const out = {
  module: 'governance_system', version: G.VERSION,
  passed, total: results.length, rate: +(passed / results.length).toFixed(4),
  results,
  honesty: [
    '本机、同源、localStorage/内存内的治理逻辑，不是公网身份认证/IAM 服务。',
    '用户是逻辑 ID 非真实身份，无密码学身份核验；人授权是逻辑 API 须人显式确认。',
    '审计是本地自签日志，不是具备法律效力的合规审计。',
    '治理是有限规则集执行，非 AGI/意识；不宣称零滥用或绝对安全。',
  ],
  boundary_and_handling: [
    { defect: '未注册用户与未授权 Agent 一律 default-deny，机机通信默认不可用', handling: '须经 owner/admin 授权 + 人授权闸双层放行；为 A3 主体性优先，非缺陷隐藏。' },
    { defect: '配额为简单计数、无分布式一致性与真正速率限制', handling: '标注为阶段性边界，仅抑制单机规模化滥用；真实公网须接分布式限流，本层不冒充已具备。' },
    { defect: '用户身份为逻辑自签、无密码学核验', handling: '如实标注非真实身份认证；审计本地自签非合规审计，真实部署须接身份目录与签名审计。' },
  ],
};
const outPath = path.join(__dirname, 'output/eval/governance_system_report.json');
fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, JSON.stringify(out, null, 2));
console.log(JSON.stringify(out, null, 2));
process.exit(passed === results.length ? 0 : 1);

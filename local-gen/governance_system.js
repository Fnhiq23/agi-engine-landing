/**
 * 用户与 Agent 治理体系（v234 / 宪法 v4.9 第十一部分 GOV1-GOV3）
 * ---------------------------------------------------------------------------
 * 在邮箱通信与类互联网根底座之上叠加"用户 + Agent"统一治理层：
 *   1) 用户分权：owner / admin / member / guest 四级角色 + RBAC 权限点
 *   2) Agent 生命周期：declared → granted → suspended → revoked，default-deny
 *   3) 策略引擎：动作白名单 + 角色能力矩阵，高危动作（授权/撤销/外发/改策略）须人授权
 *   4) 审计日志：谁在何时对谁做了什么决策（可追溯，承 I7）
 *   5) 配额约束：单位窗口内动作数以额度上限抑制规模化滥用（AS5）
 *
 * 复用 AgentRoot 的注册中心语义（能力卡/default-deny/吊销），不另造权威源。
 * 纯逻辑、可在 Node 下测试（无 DOM 依赖），也可内联进 app.html。
 * 诚实边界（宪法 7.4 / v4.9 GOV1-GOV3 / A3 人始终是授权主体 / A6）：
 *   - 本机、同源、localStorage/内存内的治理逻辑，不是公网身份认证/IAM 服务；
 *   - 用户是逻辑 ID 非真实身份，无密码学身份核验；人授权是逻辑 API 须人显式确认；
 *   - 审计是本地自签日志，不是具备法律效力的合规审计；
 *   - 治理是有限规则集执行，非 AGI/意识；安全宣称须有可复核证据，不夸大能力。
 */
(function (root) {
  "use strict";

  var STORE_KEY = "agi_governance_v234";
  // 用户角色（权限由高到低）
  var ROLES = ["owner", "admin", "member", "guest"];
  var ROLE_ZH = { owner: "所有者", admin: "管理员", member: "成员", guest: "访客" };
  // 权限点（治理动作）
  var PERMS = {
    "agent.register": "注册 Agent",
    "agent.authorize": "授权 Agent",
    "agent.suspend": "暂停 Agent",
    "agent.revoke": "吊销 Agent",
    "mail.send": "发信",
    "mail.read": "读信",
    "policy.change": "修改策略",
    "quota.set": "设置配额",
    "audit.read": "读审计"
  };
  // 角色能力矩阵：默认拒绝，仅显式列出允许
  var ROLE_CAPS = {
    owner: ["agent.register", "agent.authorize", "agent.suspend", "agent.revoke",
            "mail.send", "mail.read", "policy.change", "quota.set", "audit.read"],
    admin: ["agent.register", "agent.authorize", "agent.suspend",
            "mail.send", "mail.read", "audit.read"],
    member: ["mail.send", "mail.read"],
    guest: []
  };
  // 高危动作：须人授权闸（AS5 分层授权 / A3 主体性）
  var HIGH_RISK = ["agent.authorize", "agent.suspend", "agent.revoke", "policy.change", "quota.set"];
  // Agent 生命周期状态机
  var AGENT_STATES = ["declared", "granted", "suspended", "revoked"];
  var TRANSITIONS = {
    declared: ["granted", "revoked"],
    granted: ["suspended", "revoked"],
    suspended: ["granted", "revoked"],
    revoked: []
  };
  // 默认配额（每角色每窗口动作上限）
  var DEFAULT_QUOTA = { owner: 1000, admin: 300, member: 100, guest: 10 };
  // 生命周期目标态 → 治理动作权限点（suspended/revoked 的态名与权限点名不同）
  var STATE_PERM = { granted: "agent.authorize", suspended: "agent.suspend", revoked: "agent.revoke" };

  function nowIso() { try { return new Date().toISOString(); } catch (e) { return ""; } }
  function str(v, n) { return String(v == null ? "" : v).slice(0, n || 160); }

  /**
   * 治理引擎。
   * storage：可注入 KV（Node 内存 / 浏览器 localStorage 适配器）。
   * opts.humanGate：fn(action,ctx)->bool 人授权闸；高危动作调用，缺省视为拒绝（default-deny）。
   * opts.registry：可选 AgentRoot.RootRegistry，用于同步 Agent 授权态（复用权威源）。
   */
  function Governance(storage, opts) {
    opts = opts || {};
    var mem = {};
    var kv = storage || {
      getItem: function (k) { return mem[k] || null; },
      setItem: function (k, v) { mem[k] = v; },
    };
    var humanGate = typeof opts.humanGate === "function" ? opts.humanGate : null;
    var registry = opts.registry || null;
    var bootstrapActor = opts.bootstrapActor || "system"; // 冷启动：首个用户由引导主体创建

    function load() {
      try {
        var d = JSON.parse(kv.getItem(STORE_KEY) || "null");
        if (d && typeof d === "object") return d;
      } catch (e) {}
      return { users: {}, agents: {}, policies: {}, audit: [], quotaUsed: {} };
    }
    function save(d) {
      try {
        kv.setItem(STORE_KEY, JSON.stringify({
          users: d.users, agents: d.agents, policies: d.policies,
          audit: d.audit.slice(-500), quotaUsed: d.quotaUsed
        }));
        return true;
      } catch (e) { return false; }
    }
    function log(d, actor, action, target, decision, reason) {
      d.audit.push({ actor: actor, action: action, target: target || "",
                     decision: decision, reason: reason || "", ts: nowIso() });
      if (d.audit.length > 500) d.audit = d.audit.slice(-500);
    }
    function roleOf(d, userId) {
      var u = d.users[userId];
      return u ? u.role : null;
    }
    function capAllows(d, userId, action) {
      var role = roleOf(d, userId);
      if (!role) return false; // 未注册用户 default-deny
      // 策略覆盖：policies[userId][action] === true 显式授予，=== false 显式拒绝
      var p = d.policies[userId];
      if (p && Object.prototype.hasOwnProperty.call(p, action)) return p[action] === true;
      var caps = ROLE_CAPS[role] || [];
      return caps.indexOf(action) >= 0;
    }
    function quotaOK(d, userId) {
      var role = roleOf(d, userId) || "guest";
      var limit = DEFAULT_QUOTA[role];
      var used = d.quotaUsed[userId] || 0;
      return used < limit;
    }
    function humanOK(action, ctx) {
      if (HIGH_RISK.indexOf(action) < 0) return true; // 非高危：已过 RBAC 即可
      if (!humanGate) return false; // 高危无闸 → default-deny
      try { return !!humanGate(action, ctx || {}); } catch (e) { return false; }
    }

    return {
      ROLES: ROLES, ROLE_ZH: ROLE_ZH, PERMS: PERMS, ROLE_CAPS: ROLE_CAPS,
      HIGH_RISK: HIGH_RISK, AGENT_STATES: AGENT_STATES, TRANSITIONS: TRANSITIONS,
      VERSION: "v234",

      /** 注册/更新用户（须 owner 或 admin 通过 check 后由外部调用本 API 直接落库；本 API 为治理动作执行体）。 */
      addUser: function (actor, userId, role, humanCtx) {
        var d = load();
        if (ROLES.indexOf(role) < 0) { log(d, actor, "user.add", userId, "deny", "invalid-role"); save(d); return { ok: false, error: "invalid-role" }; }
        // 冷启动：无任何用户时，bootstrapActor 可创建首个 owner（仍须人授权闸）；之后一律 RBAC
        var isBootstrap = Object.keys(d.users).length === 0 && actor === bootstrapActor;
        if (!isBootstrap && !capAllows(d, actor, "policy.change") && !capAllows(d, actor, "agent.register")) {
          log(d, actor, "user.add", userId, "deny", "no-capability"); save(d); return { ok: false, error: "no-capability" };
        }
        if (!humanOK("policy.change", humanCtx)) {
          log(d, actor, "user.add", userId, "deny", "human-authorization-required"); save(d);
          return { ok: false, error: "human-authorization-required" };
        }
        d.users[userId] = { role: role, addedAt: nowIso(), addedBy: actor };
        log(d, actor, "user.add", userId, "allow", "role=" + role);
        save(d);
        return { ok: true, userId: userId, role: role };
      },

      /**
       * 权限判定（核心）：动作是否在角色能力内 + 配额 + 高危人授权。
       * 返回 {allow, reason, role, source}。
       */
      check: function (userId, action, humanCtx, target) {
        var d = load();
        var role = roleOf(d, userId);
        if (!role) { log(d, userId, action, target, "deny", "unknown-user"); save(d); return { allow: false, reason: "unknown-user", role: null, source: "rbac" }; }
        if (!capAllows(d, userId, action)) { log(d, userId, action, target, "deny", "capability-denied"); save(d); return { allow: false, reason: "capability-denied", role: role, source: "rbac" }; }
        if (!quotaOK(d, userId)) { log(d, userId, action, target, "deny", "quota-exceeded"); save(d); return { allow: false, reason: "quota-exceeded", role: role, source: "quota" }; }
        if (!humanOK(action, humanCtx)) { log(d, userId, action, target, "deny", "human-authorization-required"); save(d); return { allow: false, reason: "human-authorization-required", role: role, source: "human-gate" }; }
        d.quotaUsed[userId] = (d.quotaUsed[userId] || 0) + 1;
        log(d, userId, action, target, "allow", "ok");
        save(d);
        return { allow: true, reason: "ok", role: role, source: "rbac" };
      },

      /** Agent 生命周期迁移：declared→granted→suspended→revoked，非法迁移拒绝，吊销终态。 */
      transitionAgent: function (actor, agentId, toState, humanCtx) {
        var d = load();
        var perm = STATE_PERM[toState] || ("agent." + toState);
        if (!capAllows(d, actor, perm)) {
          log(d, actor, "agent.transition", agentId, "deny", "no-capability"); save(d);
          return { ok: false, error: "no-capability" };
        }
        if (!humanOK(perm, humanCtx)) {
          log(d, actor, "agent.transition", agentId, "deny", "human-authorization-required"); save(d);
          return { ok: false, error: "human-authorization-required" };
        }
        var cur = d.agents[agentId] || "declared";
        if (AGENT_STATES.indexOf(toState) < 0) { log(d, actor, "agent.transition", agentId, "deny", "invalid-state"); save(d); return { ok: false, error: "invalid-state" }; }
        if ((TRANSITIONS[cur] || []).indexOf(toState) < 0) { log(d, actor, "agent.transition", agentId, "deny", "illegal-transition:" + cur + "->" + toState); save(d); return { ok: false, error: "illegal-transition" }; }
        d.agents[agentId] = toState;
        // 同步 AgentRoot 注册中心（复用权威源，不另造）
        // v236 修复断点 C：registry 无 suspended 态，暂停/吊销一律 revoke（fail-closed），
        // 否则治理已 suspended 而 registry 仍 granted，被暂停 Agent 仍可发件（MailSystem 只查 registry）。
        // 重新授权 suspended→granted 时 authorize 恢复，双源重新一致。
        if (registry && typeof registry.get === "function") {
          try {
            if (toState === "granted") registry.authorize(agentId);
            else if (toState === "suspended" || toState === "revoked") registry.revoke(agentId);
          } catch (e) {}
        }
        log(d, actor, "agent.transition", agentId, "allow", cur + "->" + toState);
        save(d);
        return { ok: true, agentId: agentId, from: cur, to: toState,
                 forwardOnly: toState === "revoked", registrySynced: !!(registry && typeof registry.get === "function") };
      },

      /** Agent 当前治理态（未登记视为 declared）。 */
      agentState: function (agentId) { return load().agents[agentId] || "declared"; },

      /** 设置策略覆盖（高危，须人授权）：显式 grant/revoke 某用户对某动作的权能。 */
      setPolicy: function (actor, userId, action, allow, humanCtx) {
        var d = load();
        if (!capAllows(d, actor, "policy.change")) { log(d, actor, "policy.set", userId + ":" + action, "deny", "no-capability"); save(d); return { ok: false, error: "no-capability" }; }
        if (!humanOK("policy.change", humanCtx)) { log(d, actor, "policy.set", userId + ":" + action, "deny", "human-authorization-required"); save(d); return { ok: false, error: "human-authorization-required" }; }
        if (PERMS[action] === undefined || typeof allow !== "boolean") { log(d, actor, "policy.set", userId + ":" + action, "deny", "invalid-policy"); save(d); return { ok: false, error: "invalid-policy" }; }
        if (!d.policies[userId]) d.policies[userId] = {};
        d.policies[userId][action] = allow;
        log(d, actor, "policy.set", userId + ":" + action, "allow", "value=" + allow);
        save(d);
        return { ok: true, userId: userId, action: action, allow: allow };
      },

      /** 审计日志查询（须 audit.read 权能）。 */
      auditLog: function (actor) {
        var d = load();
        if (!capAllows(d, actor, "audit.read")) return { ok: false, error: "no-capability", entries: [] };
        return { ok: true, entries: d.audit.slice() };
      },

      /** 治理自审（无需权能，供系统内省）。 */
      audit: function () {
        var d = load();
        var agents = {};
        AGENT_STATES.forEach(function (s) { agents[s] = 0; });
        Object.keys(d.agents).forEach(function (k) { agents[d.agents[k]] = (agents[d.agents[k]] || 0) + 1; });
        var users = {};
        ROLES.forEach(function (r) { users[r] = 0; });
        Object.keys(d.users).forEach(function (k) { var r = d.users[k].role; users[r] = (users[r] || 0) + 1; });
        return {
          users: users, agents: agents,
          auditEntries: d.audit.length,
          defaultDenyUnknownUser: true,
          highRiskRequiresHuman: HIGH_RISK.slice(),
          revokedIsTerminal: TRANSITIONS.revoked.length === 0,
          noEndpoints: !/(?:smtp|imap|pop3|https?:\/\/|api[_-]?key|token|secret|password)/i.test(JSON.stringify({ users: d.users, agents: d.agents })),
          note: "本机同源治理逻辑；逻辑 ID 非真实身份；人授权为逻辑 API；审计本地自签非合规审计；有限规则集非 AGI。"
        };
      },
    };
  }

  var API = {
    ROLES: ROLES, ROLE_ZH: ROLE_ZH, PERMS: PERMS, ROLE_CAPS: ROLE_CAPS,
    HIGH_RISK: HIGH_RISK, AGENT_STATES: AGENT_STATES, TRANSITIONS: TRANSITIONS,
    Governance: Governance, VERSION: "v234",
  };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (root) root.GovernanceSystem = API;
})(typeof window !== "undefined" ? window : null);

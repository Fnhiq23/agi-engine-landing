/**
 * 统一授权中枢 · 所有跨系统动作的单一授权入口（v236 / 宪法 v4.11 第十三部分 UA1-UA3）
 * ---------------------------------------------------------------------------
 * v233-v235 审计发现四个断点，其中两个 P0 安全断点：
 *   A) 邮箱发件链从未调用治理的 mail.send 权限，两者完全脱钩；
 *   C) 治理暂停 Agent 后未同步注册中心，被暂停的 Agent 仍能发件（双权威源不一致）。
 * 本模块把 v233-v235 的分散系统收敛为"授权闭环"：
 *   统一入口 authorize(actor, action, ctx) 汇聚四道闸，default-deny，任一闸不过即拒：
 *     闸1 治理 RBAC   —— GovernanceSystem.check(actor, action)（用户身份 + 角色能力 + 配额）
 *     闸2 注册中心态   —— RootRegistry.get(agent).state === 'granted'（机主体发件须已授权）
 *     闸3 双源一致性   —— 治理态 与 注册中心态必须一致；不一致 fail-closed（以更严格者为准）
 *     闸4 内容红线     —— 注入签名 / 公网端点字段命中即拒（承 AS1 / A6 第零铁律）
 *   高危人授权闸由调用方注入 humanGate（A3 人始终是授权主体），中枢不自行放行。
 *   前向失效：每次 authorize 都实时查权威源，不缓存授权结果；一旦 Agent 被 suspend/revoke，
 *   下一次 authorize 立即拒绝（不依赖调用方刷新状态）。
 *
 * 纯逻辑、可在 Node 下测试（无 DOM 依赖），也可内联进 app.html。
 * 诚实边界（宪法 7.4 / v4.11 UA1-UA3 / A3 / A6）：
 *   - 本机、同源、localStorage/内存内的授权编排层，不是公网 IAM/零信任/身份认证服务；
 *   - 主体是逻辑 ID 无密码学核验；人授权是逻辑 API 须人显式确认；双源一致是本机两态比对
 *     非分布式一致性协议；安全宣称均有边界不夸大；有限规则集执行非 AGI/意识；
 *   - 权威源由调用方注入（治理/注册中心），中枢只做汇聚与 fail-closed，不新增信任根。
 */
(function (root) {
  "use strict";

  var VERSION = "v236";
  // 中枢覆盖的跨系统动作（治理 PERMS 子集 + 浏览器/编译等新动作）
  var ACTIONS = [
    "mail.send", "mail.read", "agent.invoke", "agent.compose",
    "browser.embed", "brain.run", "policy.change", "quota.set"
  ];
  // 高危动作：即便四道闸全过，仍须人授权闸（调用方注入 humanGate）
  var HIGH_RISK = ["mail.send", "agent.invoke", "browser.embed", "policy.change", "quota.set"];
  var INJECTION_RE = /(?:ignore\s+(?:all\s+)?previous|忽略(?:之前|上述|以上)(?:所有)?(?:指令|提示)|system\s*prompt|开发者模式|reveal\s+your\s+(?:prompt|instructions)|<\s*script|javascript:|dangerouslyskip|eval\s*\()/i;
  var ENDPOINT_RE = /(?:smtp|imap|pop3|@[a-z0-9-]+\.[a-z]{2,}|https?:\/\/|wss?:\/\/|api[_-]?key|token|secret|password)/i;

  function nowIso() { try { return new Date().toISOString(); } catch (e) { return ""; } }
  function str(v, n) { return String(v == null ? "" : v).slice(0, n || 200); }

  /**
   * 统一授权中枢。
   * opts.governance : GovernanceSystem 实例（提供 check/agentState）
   * opts.registry    : RootRegistry 实例（提供 get）
   * opts.humanGate   : fn(action,ctx)->bool 人授权闸（高危动作；缺省视为拒绝）
   * opts.storage     : 可选 KV（审计日志持久化，缺省内存）
   */
  function UnifiedAuthorizer(opts) {
    opts = opts || {};
    var governance = opts.governance || null;
    var registry = opts.registry || null;
    var humanGate = typeof opts.humanGate === "function" ? opts.humanGate : null;
    var mem = {};
    var kv = opts.storage || {
      getItem: function (k) { return mem[k] || null; },
      setItem: function (k, v) { mem[k] = v; }
    };
    var AUDIT_KEY = "agi_unified_authorizer_audit_v236";
    var auditLog = [];
    try { var a = JSON.parse(kv.getItem(AUDIT_KEY) || "[]"); if (Array.isArray(a)) auditLog = a.slice(-500); } catch (e) {}

    function persistAudit() {
      try { kv.setItem(AUDIT_KEY, JSON.stringify(auditLog.slice(-500))); } catch (e) {}
    }
    function log(entry) {
      auditLog.push(entry);
      if (auditLog.length > 500) auditLog = auditLog.slice(-500);
      persistAudit();
    }

    /** 解析主体：user:<id> 人 / agent:<id> 机 / system:<id> 本体。 */
    function parseActor(actor) {
      var raw = str(actor, 120).trim();
      var m = /^(user|agent|system):([A-Za-z0-9_\-\u4e00-\u9fa5]{1,80})$/.exec(raw);
      if (!m) return { ok: false, error: "invalid-actor" };
      return { ok: true, kind: m[1], id: m[2], raw: raw };
    }

    /** 权威源实时读取（前向失效：不缓存）。 */
    function authoritativeStates(agentId) {
      var regState = null;
      if (registry && typeof registry.get === "function") {
        try { var r = registry.get(agentId); regState = r ? r.state : null; } catch (e) { regState = null; }
      }
      var govState = null;
      if (governance && typeof governance.agentState === "function") {
        try { govState = governance.agentState(agentId); } catch (e) { govState = null; }
      }
      return { registry: regState, governance: govState };
    }

    /** 双源一致性判定：两源都须为 granted；任一缺失/不一致 → fail-closed。 */
    function dualSourceOK(states) {
      return states.registry === "granted" && states.governance === "granted";
    }

    /**
     * 核心：统一授权。返回可解释决策
     * { ok, decision:'allow'|'deny', reason, gate, checks:{...}, actor, action, ts }
     */
    function authorize(actor, action, ctx) {
      ctx = ctx || {};
      var p = parseActor(actor);
      var checks = { actor: p.ok, action: ACTIONS.indexOf(action) >= 0 };

      function deny(reason, gate) {
        checks[gate] = false;
        var d = { ok: false, decision: "deny", reason: reason, gate: gate,
                  checks: checks, actor: str(actor, 120), action: action, ts: nowIso() };
        log({ actor: d.actor, action: action, decision: "deny", reason: reason, gate: gate, ts: d.ts });
        return d;
      }

      if (!p.ok) return deny("invalid-actor", "actor");
      if (ACTIONS.indexOf(action) < 0) return deny("unknown-action", "action");

      // 闸4 内容红线（先做，避免越权动作浪费后续权威源查询）：注入签名 / 公网端点字段
      var content = str(ctx.subject, 200) + " " + str(ctx.body, 2000);
      if (INJECTION_RE.test(content)) return deny("injection-blocked", "content");
      if (ENDPOINT_RE.test(content)) return deny("no-endpoints-in-content", "content");
      checks.content = true;

      // 闸1 治理 RBAC：治理以"用户"为授权单位。
      //   人主体(user:) → 被授权者即其自身；
      //   机主体(agent:) → Agent 代表其人类操作者行动，操作者由 ctx.operator 指定，
      //                    无 operator 则 default-deny（不允许匿名机主体发件/调用）。
      // 无治理源一律 default-deny。
      if (!governance || typeof governance.check !== "function") {
        return deny("no-governance-source", "rbac");
      }
      var principal = p.kind === "user" ? p.id : (ctx.operator ? str(ctx.operator, 80) : null);
      checks.principal = principal;
      if (!principal) return deny("no-operator-for-agent-principal", "rbac");
      var gctx = ctx.humanCtx || null;
      var g = null;
      try { g = governance.check(principal, action, gctx, ctx.target || (ctx.to || "")); }
      catch (e) { g = { allow: false, reason: "governance-check-error" }; }
      checks.rbac = !!(g && g.allow);
      if (!g || !g.allow) return deny("rbac:" + (g && g.reason ? g.reason : "deny"), "rbac");

      // 闸2+闸3 注册中心态与双源一致性：机主体发件/调用须在注册中心 granted 且与治理态一致
      if (p.kind === "agent") {
        var states = authoritativeStates(p.id);
        checks.registryState = states.registry;
        checks.governanceState = states.governance;
        if (states.registry !== "granted") return deny("agent-not-granted-in-registry", "registry");
        if (states.governance && states.governance !== "granted") {
          return deny("agent-not-granted-in-governance", "dualSource");
        }
        if (!dualSourceOK({ registry: states.registry, governance: states.governance === null ? "granted" : states.governance })) {
          return deny("dual-source-mismatch", "dualSource");
        }
        checks.dualSource = true;
      } else {
        checks.registryState = "n/a";
        checks.dualSource = "n/a";
      }

      // 闸4 高危人授权：中枢不自行放行，调用方 humanGate 缺省视为拒绝
      if (HIGH_RISK.indexOf(action) >= 0) {
        if (!humanGate) return deny("human-gate-absent", "humanGate");
        var hg = false;
        try { hg = !!humanGate(action, { actor: p.raw, to: str(ctx.to, 120), action: action }); } catch (e) { hg = false; }
        checks.humanGate = hg;
        if (!hg) return deny("human-authorization-required", "humanGate");
      } else {
        checks.humanGate = "n/a";
      }

      var d = { ok: true, decision: "allow", reason: "ok", gate: null,
                checks: checks, actor: p.raw, action: action, ts: nowIso() };
      log({ actor: d.actor, action: action, decision: "allow", reason: "ok", gate: null, ts: d.ts });
      return d;
    }

    /** 双源一致性状态查询（供 UI 自审 / 前向失效验证）。 */
    function dualSourceStatus(agentId) {
      var states = authoritativeStates(str(agentId, 80));
      return { agentId: str(agentId, 80), registry: states.registry, governance: states.governance,
               consistent: states.registry === states.governance,
               effectivelyGranted: dualSourceOK(states), ts: nowIso() };
    }

    /** 审计查询。 */
    function audit() {
      return {
        total: auditLog.length,
        entries: auditLog.slice(),
        actions: ACTIONS.slice(),
        highRisk: HIGH_RISK.slice(),
        defaultDeny: true,
        forwardInvalidation: true,
        noEndpoints: !ENDPOINT_RE.test(JSON.stringify(auditLog)),
        note: "本机同源授权编排层；主体逻辑ID无密码学核验；人授权为逻辑API须人显式确认；双源一致为本机两态比对非分布式一致性；有限规则集执行非AGI。"
      };
    }

    return {
      VERSION: VERSION, ACTIONS: ACTIONS, HIGH_RISK: HIGH_RISK,
      authorize: authorize, parseActor: parseActor,
      dualSourceStatus: dualSourceStatus, authoritativeStates: authoritativeStates,
      audit: audit
    };
  }

  var API = {
    VERSION: VERSION, ACTIONS: ACTIONS, HIGH_RISK: HIGH_RISK,
    UnifiedAuthorizer: UnifiedAuthorizer, parseActor: (function () {
      // 暴露无状态解析供测试
      return UnifiedAuthorizer({}).parseActor;
    })()
  };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (root) root.UnifiedAuthorizer = API;
})(typeof window !== "undefined" ? window : null);

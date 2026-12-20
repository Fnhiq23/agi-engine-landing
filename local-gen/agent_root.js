/**
 * 类互联网根 · 无边框浏览器 · Agent 集群底座（v233 / 宪法 v4.8 SW3-SW5）
 * ---------------------------------------------------------------------------
 * 在现有 OpenGateway（能力卡/default-deny/吊销/同源总线/K4 门）之上叠加：
 *   1) RootRegistry：第三方 Agent 注册中心（复用 OpenGateway 能力卡注册语义）
 *   2) AgentBus：工作/交流/学习/交易四类任务通道，经本体大脑神经路由决策分发
 *   3) 沙箱白名单：iframe sandbox 权限分级（default-deny，最小权限）
 *
 * 纯逻辑、可在 Node 下测试（无 DOM 依赖），也可内联进 app.html。
 * 诚实边界（宪法 7.4 目标≠现状 / v4.8 SW4/SW5）：
 *   - 本机、同源、沙箱内的阶段性底座验证，不是公网互联网根服务器；
 *   - 第三方进驻须经能力卡校验 + 人授权，非自动信任；
 *   - 四类通道是消息路由，不是已服务全球用户的生产交易系统；
 *   - 神经路由是有限动作集意图分发，非 AGI/意识。
 */
(function (root) {
  "use strict";

  var TASKS = ["work", "chat", "learn", "trade"]; // 四类底座通道
  var TASK_ZH = { work: "工作", chat: "交流", learn: "学习", trade: "交易" };
  // 每类任务允许的认知动作（与 neuro_brain_router 的 ACTIONS 取交集）
  var TASK_ACTIONS = {
    work: ["compose", "fit_model", "predict", "verify"],
    chat: ["describe", "retrieve"],
    learn: ["describe", "fit_model", "verify"],
    trade: ["verify", "retrieve", "reject"]
  };
  // iframe sandbox 权限分级：default-deny，逐能力最小授权
  var SANDBOX_TIER = {
    readonly: "allow-scripts",                       // 只读展示
    interactive: "allow-scripts allow-forms",        // 可交互
    // 绝不给 allow-same-origin + allow-scripts 组合（等于去沙箱）；不写公网跨域
  };

  function nowIso() { try { return new Date().toISOString(); } catch (e) { return ""; } }
  function str(v, n) { return String(v == null ? "" : v).slice(0, n || 120); }

  /**
   * 类互联网根注册中心。storage 为可注入的 KV（Node 用内存对象，浏览器用 localStorage 适配）。
   * 不自行造存储，复用注入接口——浏览器端传入 localStorage 适配器即可。
   */
  function RootRegistry(storage) {
    var mem = {};
    var kv = storage || {
      getItem: function (k) { return mem[k] || null; },
      setItem: function (k, v) { mem[k] = v; },
    };
    var KEY = "agi_root_registry_v233";
    function load() { try { var a = JSON.parse(kv.getItem(KEY) || "[]"); return Array.isArray(a) ? a : []; } catch (e) { return []; } }
    function save(a) { try { kv.setItem(KEY, JSON.stringify(a.slice(-200))); return true; } catch (e) { return false; } }

    return {
      // 注册第三方 Agent：默认 unverified + declared + default-deny，需人授权
      register: function (card) {
        if (!card || typeof card !== "object") return { ok: false, error: "not-object" };
        var name = str(card.name, 60).trim();
        if (!name) return { ok: false, error: "missing-name" };
        var tasks = Array.isArray(card.tasks) ? card.tasks.filter(function (t) { return TASKS.indexOf(t) >= 0; }) : [];
        if (!tasks.length) return { ok: false, error: "no-valid-task" };
        var id = str(card.id, 80) || ("agent_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6));
        var reg = load();
        if (reg.some(function (r) { return r.id === id; })) return { ok: true, id: id, existed: true };
        var rec = {
          id: id, name: name, tasks: tasks,
          description: str(card.description, 200),
          tier: card.tier === "interactive" ? "interactive" : "readonly",
          trust: "unverified", state: "declared",
          authorization: { required: true, by: "human", revocable: true, default: "deny" },
          registeredAt: nowIso(),
          note: "本机自描述注册；非第三方认证；沙箱内同源；无公网端点字段。"
        };
        reg.push(rec); save(reg);
        return { ok: true, id: id, existed: false, state: "declared" };
      },
      // 人授权（逐次/授权态切换）——真实系统须人显式确认；此处为逻辑 API
      authorize: function (id) {
        var reg = load(), hit = null;
        reg.forEach(function (r) { if (r.id === id) { r.state = "granted"; r.trust = "human-authorized"; hit = r; } });
        if (hit) save(reg);
        return { ok: !!hit, state: hit ? hit.state : "not-found" };
      },
      revoke: function (id) {
        var reg = load(), hit = null;
        reg.forEach(function (r) { if (r.id === id) { r.state = "revoked"; r.trust = "revoked"; hit = r; } });
        if (hit) save(reg);
        return { ok: !!hit, forwardOnly: true };
      },
      list: function () { return load(); },
      get: function (id) { return load().find(function (r) { return r.id === id; }) || null; },
      sandboxFor: function (id) {
        var r = this.get(id);
        if (!r || r.state !== "granted") return null; // default-deny
        return SANDBOX_TIER[r.tier] || SANDBOX_TIER.readonly;
      },
      audit: function () {
        var reg = load();
        return {
          agents: reg.length,
          granted: reg.filter(function (r) { return r.state === "granted"; }).length,
          revoked: reg.filter(function (r) { return r.state === "revoked"; }).length,
          allDefaultDeny: reg.every(function (r) { return !r.authorization || r.authorization.default === "deny"; }),
          noEndpoints: reg.every(function (r) { return !/(endpoint|url|uri|domain|host|port|token|secret|apikey)/i.test(JSON.stringify(r)); })
        };
      },
    };
  }

  /**
   * AgentBus：四类任务通道。router 为可注入的神经决策函数 (intent, points)->{action,conf}。
   * 不直接依赖 DOM/Brain，便于 Node 测试与浏览器内联两种装配。
   */
  function AgentBus(registry, router) {
    var logs = [];
    function decisionFor(task, intent, points) {
      var d = null;
      if (typeof router === "function") {
        try { d = router(intent || TASK_ZH[task] || task, points); } catch (e) { d = null; }
      }
      var action = d && d.action ? d.action : null;
      var allowed = TASK_ACTIONS[task] || [];
      // 神经动作若不在该任务白名单内，回退到该任务默认动作（最小权限 + 零退化）
      var chosen = action && allowed.indexOf(action) >= 0 ? action : allowed[0];
      return { action: chosen, conf: d && isFinite(d.conf) ? d.conf : 0,
               source: action ? (chosen === action ? "neural-router" : "task-fallback") : "default" };
    }
    return {
      TASKS: TASKS,
      TASK_ACTIONS: TASK_ACTIONS,
      // 发起任务：校验代理授权 → 神经路由决策 → 生成任务信封（不含任何端点字段）
      dispatch: function (agentId, task, intent, points) {
        if (TASKS.indexOf(task) < 0) return { ok: false, error: "unknown-task" };
        var agent = registry.get(agentId);
        if (!agent) return { ok: false, error: "unregistered-agent" };
        if (agent.state !== "granted") return { ok: false, error: "not-authorized" };
        if (agent.tasks.indexOf(task) < 0) return { ok: false, error: "task-not-in-scope" };
        var dec = decisionFor(task, intent, points);
        var env = {
          schema: "agi-task-envelope/1",
          id: "t_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
          from: agentId, task: task, intent: str(intent, 160),
          decision: dec, ts: nowIso(),
          note: "本机沙箱任务路由；非公网执行；人授权可随时撤销。"
        };
        logs.push({ id: env.id, agent: agentId, task: task, decision: dec.action, ts: env.ts });
        if (logs.length > 200) logs = logs.slice(-200);
        return { ok: true, envelope: env };
      },
      logs: function () { return logs.slice(); },
      audit: function () {
        var byTask = {};
        TASKS.forEach(function (t) { byTask[t] = logs.filter(function (l) { return l.task === t; }).length; });
        return { total: logs.length, byTask: byTask, routerBacked: typeof router === "function" };
      },
    };
  }

  var API = {
    TASKS: TASKS, TASK_ZH: TASK_ZH, TASK_ACTIONS: TASK_ACTIONS, SANDBOX_TIER: SANDBOX_TIER,
    RootRegistry: RootRegistry, AgentBus: AgentBus,
    VERSION: "v233",
  };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (root) root.AgentRoot = API;
})(typeof window !== "undefined" ? window : null);

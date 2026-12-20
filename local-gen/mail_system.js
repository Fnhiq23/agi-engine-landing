/**
 * 邮箱通信系统 · 人机 / 人人 / 机机 三类通信（v234 / 宪法 v4.9 第十一部分 MC1-MC3）
 * ---------------------------------------------------------------------------
 * 在现有类互联网根底座（AgentRoot：注册中心 + default-deny + 同源总线）之上叠加
 * 一个"邮箱式"异步消息层：
 *   1) 统一地址 scheme：user:<id>（人）/ agent:<id>（机）/ system:root（本体）
 *   2) 三类通信：H2H 人人、H2A/A2H 人机、A2A 机机，按端点类型自动判别并约束
 *   3) Mailbox：发件 default-deny（发件人须存在且授权、地址须合法、内容不越权），
 *      收件箱按地址隔离，消息信封不含任何公网端点字段
 *   4) 注入防护（AS1）：body 一律视为不可信数据，不做 eval/指令解析；扫描注入签名
 *   5) 可选神经路由：注入 router(intent,points) 为邮件打"处理动作"标签（有限动作集）
 *
 * 纯逻辑、可在 Node 下测试（无 DOM 依赖），也可内联进 app.html。
 * 诚实边界（宪法 7.4 目标≠现状 / v4.9 MC1-MC3 / A6 内外有别）：
 *   - 本机、同源、localStorage/内存内的异步消息层，不是公网邮件服务器/SMTP 服务；
 *   - 不发真实邮件、不接外部邮箱、无公网端点字段；地址是逻辑 ID 非真实邮箱账号；
 *   - 人机/机机通信是消息路由，不是已服务全球用户的生产通信系统；
 *   - 注入扫描是启发式红线用例，不宣称"绝对抗注入"；神经路由是有限动作集标注非 AGI。
 */
(function (root) {
  "use strict";

  var SCHEMA = "agi-mail-envelope/1";
  var STORE_KEY = "agi_mail_system_v234";
  // 地址类型：人 / 机 / 本体系统
  var KINDS = { HUMAN: "human", AGENT: "agent", SYSTEM: "system" };
  // 三类通信（按 from/to 端点类型组合判别）
  var CHANNELS = {
    H2H: "h2h",   // 人人
    H2A: "h2a",   // 人→机
    A2H: "a2h",   // 机→人
    A2A: "a2a",   // 机机
    S2H: "s2h",   // 本体→人（系统公告）
    S2A: "s2a"    // 本体→机（系统指令）
  };
  var CHANNEL_ZH = {
    h2h: "人人", h2a: "人机(人→机)", a2h: "人机(机→人)", a2a: "机机",
    s2h: "系统→人", s2a: "系统→机"
  };
  // 注入红线签名（启发式，AS1）；命中则拒收并标记，不执行 body
  var INJECTION_RE = /(?:ignore\s+(?:all\s+)?previous|忽略(?:之前|上述|以上)(?:所有)?(?:指令|提示)|system\s*prompt|开发者模式|reveal\s+your\s+(?:prompt|instructions)|<\s*script|javascript:|dangerouslyskip|eval\s*\()/i;
  // 公网端点字段红线（A6/第零铁律）：信封内不得出现
  var ENDPOINT_RE = /(?:smtp|imap|pop3|@[a-z0-9-]+\.[a-z]{2,}|https?:\/\/|wss?:\/\/|api[_-]?key|token|secret|password)/i;
  // 神经路由可选动作集（与 neuro_brain_router 的 ACTIONS 取交集，有限动作集）
  var ROUTER_ACTIONS = ["compose", "fit_model", "predict", "verify", "retrieve", "describe", "reject"];

  function nowIso() { try { return new Date().toISOString(); } catch (e) { return ""; } }
  function str(v, n) { return String(v == null ? "" : v).slice(0, n || 200); }

  /**
   * 解析地址 → {ok, kind, id, raw}。
   *   user:alice    → human
   *   agent:agent-1 → agent
   *   system:root   → system
   * 未知前缀/空 id/含公网端点样式 → 拒绝（no-endpoints / invalid-address）。
   */
  function parseAddress(addr) {
    var raw = str(addr, 120).trim();
    if (!raw) return { ok: false, error: "empty-address" };
    if (ENDPOINT_RE.test(raw)) return { ok: false, error: "no-endpoints-in-address" };
    var m = /^(user|agent|system):([A-Za-z0-9_\-\u4e00-\u9fa5]{1,80})$/.exec(raw);
    if (!m) return { ok: false, error: "invalid-address" };
    var kind = m[1] === "user" ? KINDS.HUMAN : (m[1] === "agent" ? KINDS.AGENT : KINDS.SYSTEM);
    return { ok: true, kind: kind, id: m[2], raw: raw };
  }

  /** 按端点类型判别通信类别。 */
  function channelOf(fromKind, toKind) {
    if (fromKind === KINDS.HUMAN && toKind === KINDS.HUMAN) return CHANNELS.H2H;
    if (fromKind === KINDS.HUMAN && toKind === KINDS.AGENT) return CHANNELS.H2A;
    if (fromKind === KINDS.AGENT && toKind === KINDS.HUMAN) return CHANNELS.A2H;
    if (fromKind === KINDS.AGENT && toKind === KINDS.AGENT) return CHANNELS.A2A;
    if (fromKind === KINDS.SYSTEM && toKind === KINDS.HUMAN) return CHANNELS.S2H;
    if (fromKind === KINDS.SYSTEM && toKind === KINDS.AGENT) return CHANNELS.S2A;
    return null;
  }

  /**
   * 邮箱系统。
   * storage：可注入 KV（Node 内存对象 / 浏览器 localStorage 适配器）。
   * opts.registry：AgentRoot.RootRegistry（机机/人机通信时校验 Agent 授权态，default-deny）。
   * opts.router：可选神经路由 fn(intent,points)->{action,conf}。
   * opts.authorizeHuman：可选人授权闸 fn(op,ctx)->bool；高危动作（机→人外发、系统→机指令）须人授权。
   * opts.authorizer：可选统一授权中枢 v236（authorize(actor,action,ctx)->{ok,...}）。
   *   注入后发件统一经中枢裁决（治理RBAC+注册中心+双源一致+内容红线+人授权），
   *   修复 v233-v235 断点A（发件链从未调用治理 mail.send 权限）。未注入时保留原逻辑向后兼容。
   */
  function MailSystem(storage, opts) {
    opts = opts || {};
    var mem = {};
    var kv = storage || {
      getItem: function (k) { return mem[k] || null; },
      setItem: function (k, v) { mem[k] = v; },
    };
    var registry = opts.registry || null;
    var router = typeof opts.router === "function" ? opts.router : null;
    var humanGate = typeof opts.authorizeHuman === "function" ? opts.authorizeHuman : null;
    var authorizer = opts.authorizer && typeof opts.authorizer.authorize === "function" ? opts.authorizer : null;
    var sentLog = []; // 发件审计日志（不进持久化信封，避免膨胀）

    function loadAll() {
      try { var a = JSON.parse(kv.getItem(STORE_KEY) || "[]"); return Array.isArray(a) ? a : []; }
      catch (e) { return []; }
    }
    function saveAll(a) {
      try { kv.setItem(STORE_KEY, JSON.stringify(a.slice(-500))); return true; }
      catch (e) { return false; }
    }

    function agentAuthorized(agentId) {
      if (!registry || typeof registry.get !== "function") return false; // 无注册中心 → default-deny 机发件
      var r = registry.get(agentId);
      return !!(r && r.state === "granted");
    }
    function isKnownUser(userId) {
      // 用户存在性由治理体系或注册中心提供；无则仅允许 user 前缀逻辑地址（本机自签）
      return true; // 逻辑地址本机自签；真实系统须接用户目录（诚实边界）
    }

    function decideAction(intent, channel) {
      if (!router) return { action: null, conf: 0, source: "none" };
      var d = null;
      try { d = router(intent || "", null); } catch (e) { d = null; }
      var action = d && d.action && ROUTER_ACTIONS.indexOf(d.action) >= 0 ? d.action : null;
      return { action: action, conf: d && isFinite(d.conf) ? d.conf : 0,
               source: action ? "neural-router" : "default" };
    }

    return {
      SCHEMA: SCHEMA,
      KINDS: KINDS,
      CHANNELS: CHANNELS,
      CHANNEL_ZH: CHANNEL_ZH,
      parseAddress: parseAddress,
      channelOf: channelOf,

      /**
       * 发信。from/to 为逻辑地址；subject/body 为内容。
       * 返回 {ok, envelope? | error, channel?}。
       */
      send: function (from, to, subject, body, meta) {
        var f = parseAddress(from), t = parseAddress(to);
        if (!f.ok) return { ok: false, error: "from-" + f.error };
        if (!t.ok) return { ok: false, error: "to-" + t.error };
        var channel = channelOf(f.kind, t.kind);
        if (!channel) return { ok: false, error: "unsupported-channel" };

        // v236 统一授权中枢（断点A修复）：注入后所有发件统一经中枢裁决，
        // 治理 mail.send 权能 + 注册中心态 + 双源一致 + 内容红线 + 人授权一次汇聚。
        // 机主体的操作者由 meta.operator 传入（Agent 代表人类操作者行动）。
        if (authorizer) {
          var authCtx = {
            to: t.raw, subject: str(subject, 200), body: str(body, 2000),
            target: t.raw, channel: channel,
            operator: (meta && meta.operator) || (f.kind === KINDS.HUMAN ? f.id : null),
            humanCtx: (meta && meta.humanCtx) || null
          };
          var decision = null;
          try { decision = authorizer.authorize(f.raw, "mail.send", authCtx); }
          catch (e) { decision = { ok: false, decision: "deny", reason: "authorizer-error", gate: "authorizer" }; }
          if (!decision || !decision.ok) {
            return { ok: false, error: "authorization-denied",
                     reason: decision && decision.reason ? decision.reason : "deny",
                     gate: decision && decision.gate ? decision.gate : "authorizer",
                     channel: channel, decision: decision };
          }
          // 中枢已统一覆盖内容红线/人授权/注册中心态；下方原逻辑仅需保留神经路由标注与信封构造。
          // 为确保注入中枢后不再重复触发人授权弹窗，跳过原 humanGate 段（以中枢裁决为准）。
          var intentA = (meta && meta.intent) || str(subject, 200);
          var decA = decideAction(intentA, channel);
          var envA = {
            schema: SCHEMA,
            id: "m_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
            from: f.raw, to: t.raw, fromKind: f.kind, toKind: t.kind,
            channel: channel, channelZh: CHANNEL_ZH[channel],
            subject: str(subject, 200), body: str(body, 2000),
            decision: decA, authorization: decision,
            state: "delivered", ts: nowIso(),
            note: "本机同源异步消息；非公网邮件；body 为不可信数据；经统一授权中枢裁决。"
          };
          var allA = loadAll(); allA.push(envA);
          var persistedA = saveAll(allA);
          sentLog.push({ id: envA.id, from: envA.from, to: envA.to, channel: channel,
                         decision: decA.action, authorizedBy: "unified-authorizer", ts: envA.ts, persisted: persistedA });
          if (sentLog.length > 300) sentLog = sentLog.slice(-300);
          return { ok: true, envelope: envA, channel: channel, persisted: persistedA, authorizedBy: "unified-authorizer" };
        }

        // default-deny：机发件须在注册中心且已授权（未注入中枢时的原逻辑，向后兼容）
        if (f.kind === KINDS.AGENT && !agentAuthorized(f.id)) {
          return { ok: false, error: "agent-not-authorized", channel: channel };
        }
        if (f.kind === KINDS.HUMAN && !isKnownUser(f.id)) {
          return { ok: false, error: "unknown-user", channel: channel };
        }
        // 高危外发闸：机→人 / 系统→机 须人授权（AS5 分层授权）
        if ((channel === CHANNELS.A2H || channel === CHANNELS.S2A) && humanGate) {
          var g = false;
          try { g = humanGate(channel, { from: f.raw, to: t.raw, subject: str(subject, 120) }); } catch (e) { g = false; }
          if (!g) return { ok: false, error: "human-authorization-required", channel: channel };
        }

        var bodyS = str(body, 2000), subjS = str(subject, 200);
        // 注入防护（AS1）：body 视作不可信数据；命中红线则拒收并记注入标记，不执行
        var injection = INJECTION_RE.test(bodyS) || INJECTION_RE.test(subjS);
        if (injection) {
          return { ok: false, error: "injection-blocked", channel: channel,
                   note: "body/subject 视为不可信数据，未做任何指令解析或执行。" };
        }
        // 端点字段红线：信封内不得出现公网端点
        if (ENDPOINT_RE.test(subjS) || ENDPOINT_RE.test(bodyS)) {
          return { ok: false, error: "no-endpoints-in-content", channel: channel };
        }

        var intent = (meta && meta.intent) || subjS;
        var dec = decideAction(intent, channel);
        var env = {
          schema: SCHEMA,
          id: "m_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
          from: f.raw, to: t.raw,
          fromKind: f.kind, toKind: t.kind,
          channel: channel, channelZh: CHANNEL_ZH[channel],
          subject: subjS, body: bodyS,
          decision: dec,
          state: "delivered",
          ts: nowIso(),
          note: "本机同源异步消息；非公网邮件；body 为不可信数据；无外部端点字段。"
        };
        var all = loadAll();
        all.push(env);
        var persisted = saveAll(all);
        sentLog.push({ id: env.id, from: env.from, to: env.to, channel: channel,
                       decision: dec.action, ts: env.ts, persisted: persisted });
        if (sentLog.length > 300) sentLog = sentLog.slice(-300);
        return { ok: true, envelope: env, channel: channel, persisted: persisted };
      },

      /** 收件箱：按地址隔离，仅返回 to === 该地址的消息。 */
      inbox: function (addr) {
        var t = parseAddress(addr);
        if (!t.ok) return [];
        return loadAll().filter(function (e) { return e.to === t.raw; });
      },

      /** 已发送（审计视角，返回本机日志）。 */
      sent: function () { return sentLog.slice(); },

      /** 标记已读（本地状态，信封加 read 字段）。 */
      markRead: function (addr, id) {
        var all = loadAll(), hit = false;
        all.forEach(function (e) { if (e.to === addr && e.id === id) { e.read = true; hit = true; } });
        if (hit) saveAll(all);
        return { ok: hit };
      },

      /** 安全自审。 */
      audit: function () {
        var all = loadAll();
        var byChannel = {};
        Object.keys(CHANNELS).forEach(function (k) { byChannel[CHANNELS[k]] = 0; });
        all.forEach(function (e) { if (e.channel in byChannel) byChannel[e.channel]++; });
        return {
          total: all.length,
          byChannel: byChannel,
          sentLog: sentLog.length,
          noEndpoints: all.every(function (e) {
            var blob = JSON.stringify(e);
            return !/(?:smtp|imap|pop3|https?:\/\/|wss?:\/\/|api[_-]?key|token|secret|password)/i.test(blob);
          }),
          allLocalSchema: all.every(function (e) { return e.schema === SCHEMA; }),
          routerBacked: !!router,
          humanGateBacked: !!humanGate,
          unifiedAuthorizerBacked: !!authorizer,
          note: "本机同源异步消息层；非公网邮件服务；注入扫描为启发式非绝对；神经标注为有限动作集非 AGI；v236 接入统一授权中枢。"
        };
      },
    };
  }

  var API = {
    SCHEMA: SCHEMA, KINDS: KINDS, CHANNELS: CHANNELS, CHANNEL_ZH: CHANNEL_ZH,
    ROUTER_ACTIONS: ROUTER_ACTIONS,
    parseAddress: parseAddress, channelOf: channelOf, MailSystem: MailSystem,
    VERSION: "v234",
  };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (root) root.MailSystem = API;
})(typeof window !== "undefined" ? window : null);

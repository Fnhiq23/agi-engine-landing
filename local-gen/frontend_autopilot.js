/**
 * 智能前端 · 自动驾驶层（v235 / 宪法 v4.10 第十二部分 UI1-UI3）
 * ---------------------------------------------------------------------------
 * 把 "#tab-knowledge 手动粘贴数据 + 逐个点按钮" 的摩擦，收敛为"一次意图输入 →
 * 自动全流程"：
 *   1) 意图路由：调本体大脑神经路由 brain.route(intent, points) 决策动作族
 *   2) 无数据自生成：意图里没给数据时用确定性合成器造点集（"没工具就造" TI3），
 *      按意图关键词猜一个目标函数族，避免用户手工准备输入
 *   3) 全流水线自动跑：discover → fit → verify → forward/inverse → 结构化结论，
 *      按路由动作裁剪步骤（少做无用功）
 *   4) 后台默认接通：可选 backend.ask(text) 先问本机后台，失败/未连则回退本体大脑
 *   5) 自动生成结果 + 下一步建议（suggest），用户只做"读+确认"，不做"填+点"
 *   6) 高危动作（对外发送/改策略/执行任务）须人授权闸（A3/AS5），默认拒绝
 *
 * 纯逻辑、可在 Node 下测试（brain/backend 全部注入），也可内联进 app.html。
 * 诚实边界（宪法 7.4 目标≠现状 / v4.10 UI1-UI3 / A4）：
 *   - 这是"编排/自动化"层，不是新的认知能力；智能程度受注入的大脑/后台能力上限约束；
 *   - 自动生成数据是确定性合成、非真实观测；路由是有限动作集、非 AGI/意识；
 *   - "少动手"是减少手动步骤，不绕过人授权默认拒绝；不宣称已实现全自动通用智能。
 */
(function (root) {
  "use strict";

  var SCHEMA = "agi-autopilot-result/1";
  var ACTIONS = ["fit_model", "predict", "inverse", "verify", "retrieve", "describe", "compose", "reject"];
  var ACTION_ZH = {
    fit_model: "拟合/发现规律", predict: "预测/外推", inverse: "反解", verify: "验证",
    retrieve: "检索/理解", describe: "描述", compose: "编排/生成", reject: "拒绝"
  };
  // 意图关键词 → 动作族（神经路由不可用时的确定性回退；与 brain.route 的输出同空间）
  var INTENT_HINT = [
    { re: /(拟[合]|发现|规律|公式|拟合|回归|曲线|趋势|关系)/i, action: "fit_model" },
    { re: /(预测|外推|未来|forecast|predict|估值)/i, action: "predict" },
    { re: /(反解|反推|求解|多少|inverse|反函数)/i, action: "inverse" },
    { re: /(验证|检验|核对|符合|verify|r2|r²)/i, action: "verify" },
    { re: /(检索|搜索|查询|理解|图片|地图|图文|retrieve|find)/i, action: "retrieve" },
    { re: /(描述|概括|介绍|说明|describe)/i, action: "describe" },
    { re: /(编排|生成|组合|任务链|工作流|compose|workflow)/i, action: "compose" }
  ];
  // 高危动作：须人授权闸（A3/AS5），与邮箱/治理的高危集对齐
  var HIGH_RISK = ["compose", "execute", "external_send", "policy_change"];
  // 自动合成的目标函数族（确定性，纯本机）
  var SYNTH_FAMILIES = ["linear", "quadratic", "reciprocal", "sqrt", "power", "exp", "log"];

  function nowIso() { try { return new Date().toISOString(); } catch (e) { return ""; } }
  function str(v, n) { return String(v == null ? "" : v).slice(0, n || 200); }
  function isFiniteNum(v) { return typeof v === "number" && isFinite(v); }

  /** 意图关键词猜测动作（确定性回退）。 */
  function hintAction(intent) {
    var s = str(intent, 200);
    for (var i = 0; i < INTENT_HINT.length; i++) {
      if (INTENT_HINT[i].re.test(s)) return INTENT_HINT[i].action;
    }
    return "fit_model"; // 无匹配默认发现规律
  }

  /**
   * 从意图文本解析点集/标量；无则自动生成（确定性）。
   * ctx.points 显式给点集优先；否则意图里 "y=..." 也不解析公式（避免 eval），
   * 仅按意图 hash 选一个合成族造点，保证"少动手、零注入风险"。
   */
  function autoData(intent, ctx) {
    ctx = ctx || {};
    if (Array.isArray(ctx.points) && ctx.points.length >= 2) {
      return { points: ctx.points, source: "user", note: "用户显式提供点集" };
    }
    // 确定性合成：由意图 hash 选族与参数，绝不 eval 意图文本
    var s = str(intent, 200);
    var h = 0;
    for (var i = 0; i < s.length; i++) { h = (h * 31 + s.charCodeAt(i)) >>> 0; }
    var fam = SYNTH_FAMILIES[h % SYNTH_FAMILIES.length];
    var a = 1 + ((h >>> 5) % 3) * 0.5;      // 1 / 1.5 / 2
    var b = ((h >>> 9) % 5) * 0.2;          // 0 .. 0.8
    var pts = [], n = 12;
    for (var k = 0; k < n; k++) {
      var x = 0.4 + k * 0.35;               // 0.4 .. 4.25，避开 0
      var y;
      if (fam === "linear") y = a * x + b;
      else if (fam === "quadratic") y = a * x * x + b;
      else if (fam === "reciprocal") y = a / (x + 0.5) + b;
      else if (fam === "sqrt") y = a * Math.sqrt(x) + b;
      else if (fam === "power") y = a * Math.pow(x, 1.4) + b;
      else if (fam === "exp") y = a * Math.exp(x / 3) + b;
      else y = a * Math.log(x) + b;
      pts.push([+x.toFixed(4), +y.toFixed(4)]);
    }
    return { points: pts, source: "auto-synth", synthFamily: fam,
             note: "意图未提供数据；按意图确定性合成点集（非真实观测），仅供演示自动化链路" };
  }

  /**
   * 智能自动驾驶层。
   * brain：{ route(intent,points)->{action,conf,source}, discover(points)->{best,candidates,neural},
   *          fit(points,model), verify(formula,points)->{ok,r2,...}, forward(f,x), inverse(f,y),
   *          run(query,opts)->{text,count,trace} }（可只实现部分）
   * opts.backend：{ ask(text)->Promise<{ok,answer,source}>|{ok,...} } 本机后台（可选）
   * opts.humanGate：fn(action,ctx)->bool 高危动作人授权闸，缺省视为拒绝
   */
  function AutoPilot(brain, opts) {
    brain = brain || {};
    opts = opts || {};
    var backend = opts.backend || null;
    var humanGate = typeof opts.humanGate === "function" ? opts.humanGate : null;
    var auditLog = [];

    function log(action, decision, detail) {
      auditLog.push({ action: action, decision: decision, detail: str(detail, 160), ts: nowIso() });
      if (auditLog.length > 200) auditLog = auditLog.slice(-200);
    }
    function route(intent, points) {
      var d = null;
      if (typeof brain.route === "function") {
        try { d = brain.route(intent, points); } catch (e) { d = null; }
      }
      var action = d && ACTIONS.indexOf(d.action) >= 0 ? d.action : null;
      return { action: action || hintAction(intent), conf: d && isFiniteNum(d.conf) ? d.conf : 0,
               source: action ? (d.source || "brain-route") : "hint-fallback" };
    }
    function needHuman(action, ctx) {
      if (HIGH_RISK.indexOf(action) < 0) return true;
      if (!humanGate) return false; // 高危无闸 → default-deny
      try { return !!humanGate(action, ctx || {}); } catch (e) { return false; }
    }

    /**
     * 一次意图 → 自动全流程。返回结构化结果（含 honesty / boundary_and_handling）。
     * 同步执行大脑流水线；若 backend.ask 返回 Promise，调用方可用 runAsync 等待后台。
     */
    function run(intent, ctx) {
      ctx = ctx || {};
      var s = str(intent, 300);
      if (!s.trim()) return { ok: false, error: "empty-intent" };

      var data = autoData(s, ctx);
      var dec = route(s, data.points);
      var action = dec.action;
      var steps = [];
      var facts = {};

      // 高危动作先过人授权闸 default-deny
      if (HIGH_RISK.indexOf(action) >= 0 && !needHuman(action, Object.assign({ intent: s }, ctx))) {
        log(action, "deny", "human-authorization-required");
        return { ok: false, error: "human-authorization-required", action: action,
                 decision: dec, honesty: ["高危动作须人显式授权，默认拒绝（A3/AS5）。"] };
      }

      // 步骤1：发现/拟合（除纯检索/描述外都可能需要先得到模型）
      if (typeof brain.discover === "function" && ["fit_model", "predict", "inverse", "verify"].indexOf(action) >= 0) {
        try {
          var disc = brain.discover(data.points);
          facts.discover = disc;
          steps.push({ step: "discover", ok: !!(disc && disc.best), engine: disc && disc.neural && disc.neural.family ? "neural+symbolic" : "symbolic" });
        } catch (e) { steps.push({ step: "discover", ok: false, error: String(e && e.message || e) }); }
      }
      // 步骤2：验证
      if (facts.discover && facts.discover.best && typeof brain.verify === "function") {
        try {
          var vf = brain.verify(facts.discover.best.expr, data.points);
          facts.verify = vf;
          steps.push({ step: "verify", ok: !!(vf && vf.ok), r2: vf && vf.r2 });
        } catch (e) { steps.push({ step: "verify", ok: false, error: String(e && e.message || e) }); }
      }
      // 步骤3：预测/反解（按路由裁剪）
      if ((action === "predict" || action === "inverse") && facts.discover && facts.discover.best) {
        var f = facts.discover.best;
        if (action === "predict" && typeof brain.forward === "function") {
          var qx = isFiniteNum(ctx.x) ? ctx.x : (data.points[data.points.length - 1][0] + 1);
          try { facts.predict = { x: qx, y: brain.forward(f, qx) }; steps.push({ step: "predict", ok: isFiniteNum(facts.predict.y) }); }
          catch (e) { steps.push({ step: "predict", ok: false, error: String(e && e.message || e) }); }
        }
        if (action === "inverse" && typeof brain.inverse === "function") {
          var qy = isFiniteNum(ctx.y) ? ctx.y : f.b != null ? f.b + 1 : 1;
          try { facts.inverse = { y: qy, x: brain.inverse(f, qy) }; steps.push({ step: "inverse", ok: isFiniteNum(facts.inverse.x) }); }
          catch (e) { steps.push({ step: "inverse", ok: false, error: String(e && e.message || e) }); }
        }
      }
      // 步骤4：理解/检索/描述/编排 → 调本体大脑统一编排 CortexBrain.run
      if (["retrieve", "describe", "compose"].indexOf(action) >= 0 && typeof brain.run === "function") {
        try {
          var o = brain.run(s, { channel: ctx.channel || "autopilot" });
          facts.brain = { text: str(o && o.text, 1200), count: o && o.count, trace: o && o.trace };
          steps.push({ step: "brain-run", ok: !!(o && typeof o.text === "string"), count: o && o.count });
        } catch (e) { steps.push({ step: "brain-run", ok: false, error: String(e && e.message || e) }); }
      }

      var conclusion = buildConclusion(action, facts, data, dec);
      var result = {
        schema: SCHEMA, ok: true, intent: s, action: action,
        actionZh: ACTION_ZH[action] || action,
        decision: dec, data: { source: data.source, n: data.points.length,
                               synthFamily: data.synthFamily || null, note: data.note },
        steps: steps, facts: facts, conclusion: conclusion,
        suggestions: suggest(action, facts),
        ts: nowIso(),
        honesty: [
          "本层是自动化编排，不新增认知能力；智能程度受注入的大脑/后台能力上限约束。",
          "自动生成数据为确定性合成、非真实观测；路由为有限动作集，非 AGI/意识。",
          "少动手是减少手动步骤，不绕过人授权默认拒绝；不宣称全自动通用智能。",
        ],
        boundary_and_handling: [
          { defect: "无用户提供数据时只能确定性合成数据，结论不对真实世界负责",
            handling: "结果标注 data.source=auto-synth 并提示非真实观测；真实分析须用户提供数据或接真实数据源。" },
          { defect: "神经路由为有限动作集，意图可能误判动作族",
            handling: "路由附 conf/source，误判时提供 suggest 下一步让用户一键纠正；不把路由当权威真理。" },
        ],
      };
      log(action, "allow", "自动全流程 " + steps.length + " 步");
      return result;
    }

    /** 等后台异步答复并合并（可选；无后台或失败则原结果不变，标 backend=unavailable）。 */
    function runAsync(intent, ctx) {
      var r = run(intent, ctx);
      if (!r.ok || !backend || typeof backend.ask !== "function") {
        r.backend = { available: false, reason: !backend ? "no-backend" : "no-ask" };
        return Promise.resolve(r);
      }
      var s = r.intent;
      var p;
      try { p = backend.ask(s); } catch (e) { p = null; }
      if (!p || typeof p.then !== "function") {
        r.backend = { available: true, answer: p && p.answer ? str(p.answer, 1200) : null,
                      source: p && p.source || "backend-sync", ok: !!(p && p.ok) };
        return Promise.resolve(r);
      }
      return p.then(function (b) {
        r.backend = { available: true, ok: !!(b && b.ok),
                      answer: b && b.answer ? str(b.answer, 1200) : null,
                      source: b && b.source || "backend" };
        log("backend.ask", b && b.ok ? "allow" : "fallback", r.backend.source);
        return r;
      }).catch(function (e) {
        r.backend = { available: false, reason: "error:" + String(e && e.message || e),
                      note: "后台不可用，已回退本体大脑结果" };
        log("backend.ask", "fallback", r.backend.reason);
        return r;
      });
    }

    function buildConclusion(action, facts, data, dec) {
      var out = [];
      if (facts.discover && facts.discover.best) {
        var b = facts.discover.best;
        out.push("规律：" + (b.expr || b.model) + "（r²=" + (isFiniteNum(b.r2) ? b.r2.toFixed(4) : "n/a") +
                 "，引擎 " + (b.engine || "symbolic") + "）");
      }
      if (facts.verify) out.push("验证：" + (facts.verify.ok ? "通过" : "未通过") +
                                   "（r²=" + (isFiniteNum(facts.verify.r2) ? facts.verify.r2.toFixed(4) : "n/a") + "）");
      if (facts.predict) out.push("预测：x=" + facts.predict.x + " → y=" + facts.predict.y);
      if (facts.inverse) out.push("反解：y=" + facts.inverse.y + " → x=" + facts.inverse.x);
      if (facts.brain) out.push("大脑编排：" + facts.brain.count + " 条认知节点（" + str(facts.brain.text, 160) + "）");
      if (!out.length) out.push("本次动作：" + (ACTION_ZH[action] || action) + "，已按路由完成自动编排。");
      if (data.source === "auto-synth") out.push("注意：输入未含数据，以上基于自动合成数据，非真实观测。");
      return out.join("\n");
    }

    function suggest(action, facts) {
      var s = [];
      if (facts.discover && facts.discover.best && !facts.verify) s.push({ label: "验证这条规律", action: "verify" });
      if (facts.discover && facts.discover.best && !facts.predict) s.push({ label: "用规律做预测", action: "predict", hint: "给 x 值" });
      if (facts.discover && facts.discover.best && !facts.inverse) s.push({ label: "反解一个目标值", action: "inverse", hint: "给 y 值" });
      if (facts.discover && facts.discover.best) s.push({ label: "把规律写入知识库", action: "compose", highRisk: true });
      if (!s.length) s.push({ label: "换一种问法再试", action: action });
      return s;
    }

    return {
      SCHEMA: SCHEMA, ACTIONS: ACTIONS, ACTION_ZH: ACTION_ZH, HIGH_RISK: HIGH_RISK,
      VERSION: "v235",
      hintAction: hintAction, autoData: autoData, route: route, suggest: suggest,
      run: run, runAsync: runAsync,
      audit: function () {
        return { total: auditLog.length, entries: auditLog.slice(),
                 humanGateBacked: !!humanGate, backendBacked: !!backend,
                 note: "本机编排审计；非合规审计；高危动作默认拒绝。" };
      },
    };
  }

  var API = {
    SCHEMA: SCHEMA, ACTIONS: ACTIONS, ACTION_ZH: ACTION_ZH, HIGH_RISK: HIGH_RISK,
    hintAction: hintAction, autoData: autoData, AutoPilot: AutoPilot, VERSION: "v235",
  };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (root) root.AutoPilot = API;
})(typeof window !== "undefined" ? window : null);

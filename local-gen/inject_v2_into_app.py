#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把神经路由器 v2 注入 app.html：权重常量 + 词级特征 + 纯JS前向引擎，
并把 NeuroRouter.route 无缝切换到 v2（v233 保留为 routeV233 供回退）。
幂等：重复执行不会重复注入。"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # agi-engine-landing
APP = os.path.join(ROOT, "app.html")
HERE = os.path.dirname(os.path.abspath(__file__))
V2JS = os.path.join(HERE, "neuro_router_v2_weights.js.txt")

s = open(APP, encoding="utf-8").read()
if "NEURO_ROUTER_V2_W" in s:
    print("已注入过 v2，跳过（幂等）")
    sys.exit(0)

w2 = open(V2JS, encoding="utf-8").read().strip()
assert "</script" not in w2.lower(), "权重含破坏性字符"

anchor = "if (typeof window !== 'undefined') window.NeuroRouter = NeuroRouter;"
assert s.count(anchor) == 1, f"锚点应唯一，实际 {s.count(anchor)}"

inject = anchor + "\n\n" + w2 + "\n\n" + r'''// ═══════════════════════════════════════════════════════════
// 本体大脑神经主决策路由 v2（词级语义特征）——宪法 v4.8 SW1 本体核心升级
// 修 v233 字符哈希过拟合缺陷；词级 one-hot + OOV 哈希兜底，纯JS逐层Linear+ReLU。
// 权重/词表/特征函数全部内联，零网络、file:// 可用（与项目"纯本机"铁律一致）。
// 诚实边界：有限8类意图路由，非开放域语义理解/AGI；PARAPHRASE零锚点由符号护栏兜底。
// ═══════════════════════════════════════════════════════════
var NeuroRouterV2 = (function () {
  var W = (typeof NEURO_ROUTER_V2_W !== 'undefined') ? NEURO_ROUTER_V2_W : null;
  var STOP = {};
  if (W && W.stop_chars) { for (var _i = 0; _i < W.stop_chars.length; _i++) STOP[W.stop_chars.charAt(_i)] = 1; }
  var VOCAB = W && W.vocab ? W.vocab : {};
  var VOCAB_SIZE = Object.keys(VOCAB).length;

  function tokens(text) {
    var s = String(text || '').toLowerCase(), toks = [];
    var re = /[a-z]{2,}|\d+/g, m;
    while ((m = re.exec(s)) !== null) toks.push('w:' + m[0]);
    var zh = [];
    var chars = Array.from(s);
    for (var i = 0; i < chars.length; i++) { var c = chars[i]; if (c >= '\u4e00' && c <= '\u9fff') zh.push(c); }
    for (var j = 0; j < zh.length; j++) { if (!STOP[zh[j]]) toks.push('c:' + zh[j]); }
    for (var k = 0; k < zh.length - 1; k++) { if (!STOP[zh[k]] || !STOP[zh[k+1]]) toks.push('b:' + zh[k] + zh[k+1]); }
    return toks;
  }
  function oovHash(x, mod) {
    var h = 0, cs = Array.from(x);
    for (var i = 0; i < cs.length; i++) h = (h * 131 + cs[i].codePointAt(0)) % 1000000007;
    return h % mod;
  }
  function featWord(text) {
    var v = new Array(W.n_in).fill(0), ts = tokens(text);
    for (var i = 0; i < ts.length; i++) {
      var x = ts[i];
      if (Object.prototype.hasOwnProperty.call(VOCAB, x)) v[VOCAB[x]] += 1.0;
      else v[VOCAB_SIZE + oovHash(x, W.n_oov_hash)] += 0.5;
    }
    var n = 0; for (var j = 0; j < v.length; j++) n += v[j]*v[j]; n = Math.sqrt(n);
    return n > 0 ? v.map(function (x) { return x/n; }) : v;
  }
  function linear(x, layer) {
    var Wr = layer.W, b = layer.b, o = new Array(b.length);
    for (var r = 0; r < b.length; r++) { var s = b[r], w = Wr[r];
      for (var c = 0; c < w.length; c++) s += x[c]*w[c]; o[r] = s; }
    return o;
  }
  function relu(x) { return x.map(function (v) { return v > 0 ? v : 0; }); }
  function route(intent) {
    if (!W) return null;
    var z = featWord(intent || ''), layers = W.layers;
    for (var i = 0; i < layers.length - 1; i++) z = relu(linear(z, layers[i]));
    var logits = linear(z, layers[layers.length - 1]);
    var mx = Math.max.apply(null, logits), ex = logits.map(function (v) { return Math.exp(v-mx); });
    var sm = ex.reduce(function (a, b) { return a+b; }, 0), pr = ex.map(function (v) { return v/sm; });
    var best = 0; for (var q = 1; q < pr.length; q++) if (pr[q] > pr[best]) best = q;
    return { action: W.actions[best], index: best, conf: pr[best], probs: pr,
             engine: 'neural-router-v2', vocabHit: tokens(intent||'').length };
  }
  return { route: route, tokens: tokens, featWord: featWord, available: !!W,
           vocabSize: VOCAB_SIZE, version: 'v2' };
})();
if (typeof window !== 'undefined') window.NeuroRouterV2 = NeuroRouterV2;

// 无缝切换：NeuroRouter.route 优先用 v2，v233 保留为 routeV233 供审计/回退。
// 所有既有调用点（routeFor / AgentRootBridge.route）自动获得 v2 能力，无需改动。
if (typeof NeuroRouter !== 'undefined' && NeuroRouterV2 && NeuroRouterV2.available
    && !NeuroRouter._v2Patched) {
  NeuroRouter.routeV233 = NeuroRouter.route;
  NeuroRouter.route = function (intent, points) {
    var d = NeuroRouterV2.route(intent);
    if (d) { d.source = (d.source || 'neural-router-v2'); return d; }
    return NeuroRouter.routeV233 ? NeuroRouter.routeV233(intent, points) : null;
  };
  NeuroRouter._v2Patched = true;
  NeuroRouter.v2Version = 'v2';
}'''

s = s.replace(anchor, inject, 1)
open(APP, "w", encoding="utf-8").write(s)
print("注入完成：app.html 新增 v2 神经路由模块")
print("v2 权重字节:", len(w2))
print("注入后 app.html 字节:", len(s))

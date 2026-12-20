/**
 * 本体大脑神经主决策路由 · 纯 JS 前向引擎（v233）
 * 与 neuro_brain_router.py 的 NeuroRouterNet + 特征抽取严格一一对应。
 * 浏览器无 torch，权重离线训练导出为 NEURO_ROUTER_W，本引擎纯前向推理。
 * 诚实边界：有限动作集意图路由，非开放域语义理解/规划，不是 AGI/意识。
 */
(function (root) {
  "use strict";

  var N_HASH = 16, N_SHAPE = 8, N_IN = 24;

  function linear(x, layer) {
    var Wr = layer.W, b = layer.b, o = new Array(b.length);
    for (var r = 0; r < b.length; r++) {
      var s = b[r], w = Wr[r];
      for (var c = 0; c < w.length; c++) s += x[c] * w[c];
      o[r] = s;
    }
    return o;
  }
  function relu(x) { return x.map(function (v) { return v > 0 ? v : 0; }); }
  function clamp01(x) { return Math.min(1, Math.max(0, x)); }

  // 字符 unigram+bigram 哈希 → N_HASH 桶，L1 归一化；与 Python text_hash_feats 一致
  function textHashFeats(text) {
    var v = new Array(N_HASH).fill(0);
    var chars = Array.from(String(text)); // 中文按码点单字符
    for (var i = 0; i < chars.length; i++) {
      var c = chars[i].codePointAt(0);
      v[c % N_HASH] += 1;
      if (i + 1 < chars.length) {
        var d = chars[i + 1].codePointAt(0);
        v[(c * 31 + d) % N_HASH] += 1;
      }
    }
    var s = v.reduce(function (a, b) { return a + b; }, 0);
    if (s > 0) v = v.map(function (x) { return x / s; });
    return v;
  }

  // 从归一化点集 [n,2] 提取 8 维形状特征；与 Python shape_feats 一致
  function shapeFeats(pts) {
    var ys = pts.map(function (p) { return p[1]; });
    var n = ys.length, d1 = [], d2 = [];
    for (var i = 1; i < n; i++) d1.push(ys[i] - ys[i - 1]);
    for (var j = 1; j < d1.length; j++) d2.push(d1[j] - d1[j - 1]);
    function mean(a) { return a.length ? a.reduce(function (x, y) { return x + y; }, 0) / a.length : 0; }
    function absMean(a) { return a.length ? a.reduce(function (x, y) { return x + Math.abs(y); }, 0) / a.length : 0; }
    function maxAbs(a) { return a.length ? Math.max.apply(null, a.map(Math.abs)) : 0; }
    function std(a) { var m = mean(a); return Math.sqrt(mean(a.map(function (v) { return (v - m) * (v - m); }))); }
    var mid = Math.floor(n / 2);
    return [
      clamp01(ys[n - 1] - ys[0] + 0.5),
      clamp01(absMean(ys.map(function (v) { return v - 0.5; })) * 2),
      clamp01(std(ys) * 2),
      clamp01(maxAbs(d1) * 2),
      clamp01(absMean(d2) * 4),
      d1.length ? d1.filter(function (v) { return v >= 0; }).length / d1.length : 0,
      clamp01(Math.abs(ys[mid] - (ys[0] + ys[n - 1]) / 2) * 2),
      clamp01(absMean(d1) * 3)
    ];
  }

  /** 决策：给定意图文本 + 归一化点集（可空），返回 {action, conf, probs, feats} */
  function route(text, points, W) {
    if (!W) return null;
    var shp = (points && points.length >= 2) ? shapeFeats(points) : new Array(N_SHAPE).fill(0);
    var feat = textHashFeats(text).concat(shp);
    var z = feat;
    var layers = W.layers;
    for (var i = 0; i < layers.length - 1; i++) {
      z = relu(linear(z, layers[i]));
    }
    var logits = linear(z, layers[layers.length - 1]);
    var mx = Math.max.apply(null, logits);
    var ex = logits.map(function (v) { return Math.exp(v - mx); });
    var sm = ex.reduce(function (a, b) { return a + b; }, 0);
    var probs = ex.map(function (v) { return v / sm; });
    var best = 0;
    for (var q = 1; q < probs.length; q++) if (probs[q] > probs[best]) best = q;
    return { action: W.actions[best], index: best, conf: probs[best], probs: probs, feats: feat };
  }

  /** 数学等价验证用：直接吃特征向量跑前向，返回 logits */
  function forwardFeats(feats, W) {
    var z = feats, layers = W.layers;
    for (var i = 0; i < layers.length - 1; i++) z = relu(linear(z, layers[i]));
    return linear(z, layers[layers.length - 1]);
  }

  var API = { route: route, forwardFeats: forwardFeats, textHashFeats: textHashFeats,
              shapeFeats: shapeFeats, linear: linear, relu: relu, clamp01: clamp01,
              N_HASH: N_HASH, N_SHAPE: N_SHAPE, N_IN: N_IN };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (root) root.NeuroRouter = API;
})(typeof window !== "undefined" ? window : null);

/* 本体大脑纯 JS 神经网络前向引擎（无 torch / 无外部依赖）
 * 与 local-gen/neuro_brain.py 的 NeuroBrainNet 严格逐层对应：
 *   point_mlp(Linear→ReLU→Linear→ReLU) → mean-pool → head(Linear→ReLU→Linear→ReLU) → out(Linear)
 * 权重由离线 torch 训练导出到 NEURO_BRAIN_W（见 neuro_brain_weights.js.txt）。
 * 浏览器只做前向推理，不训练。非大语言模型/意识/AGI。
 */
(function (root) {
  'use strict';

  var FAMILIES = ['const', 'linear', 'quadratic', 'reciprocal', 'sqrt', 'power', 'exp', 'log'];

  // 点集预处理：x→等距[0,1]网格(16点)，y 用样本内 min-max 缩放。与 Python preprocess_points 一致。
  function preprocess(xs, ys, nPoints) {
    nPoints = nPoints || 16;
    var pairs = [];
    for (var i = 0; i < Math.min(xs.length, ys.length); i++) pairs.push([+xs[i], +ys[i]]);
    pairs.sort(function (a, b) { return a[0] - b[0]; });
    var sx = pairs.map(function (p) { return p[0]; });
    var sy = pairs.map(function (p) { return p[1]; });
    var xlo = sx[0], xhi = sx[sx.length - 1];
    var span = (xhi - xlo) > 1e-12 ? (xhi - xlo) : 1.0;
    var yi = [];
    for (var j = 0; j < nPoints; j++) {
      var t = xlo + (j / (nPoints - 1)) * span;
      // 线性插值（等价 numpy.interp）
      var k = 0;
      while (k < sx.length - 1 && sx[k + 1] < t) k++;
      var y;
      if (k >= sx.length - 1) y = sy[sy.length - 1];
      else {
        var x0 = sx[k], x1 = sx[k + 1];
        if (x1 - x0 < 1e-12) y = sy[k];
        else y = sy[k] + (sy[k + 1] - sy[k]) * (t - x0) / (x1 - x0);
      }
      yi.push(y);
    }
    var ymin = Math.min.apply(null, yi), ymax = Math.max.apply(null, yi);
    var yr = (ymax - ymin) > 1e-12 ? (ymax - ymin) : 1.0;
    var out = [];
    for (var m = 0; m < nPoints; m++) out.push([j2grid(m, nPoints), (yi[m] - ymin) / yr]);
    return out;
  }
  function j2grid(m, n) { return n <= 1 ? 0 : m / (n - 1); }

  // 单层线性 y = x·W^T + b
  function linear(x, layer) {
    var W = layer.W, b = layer.b, outDim = b.length;
    var o = new Array(outDim);
    for (var r = 0; r < outDim; r++) {
      var s = b[r];
      var wr = W[r];
      for (var c = 0; c < wr.length; c++) s += x[c] * wr[c];
      o[r] = s;
    }
    return o;
  }
  function relu(x) { return x.map(function (v) { return v > 0 ? v : 0; }); }

  // 前向：返回 {logits, probs, family, conf}
  function forward(points, W) {
    W = W || (typeof NEURO_BRAIN_W !== 'undefined' ? NEURO_BRAIN_W : null);
    if (!W) return null;
    var pts = preprocess(points[0], points[1], W.n_points || 16);
    // point_mlp：对每个点跑两层，再均值池化
    var pooled = null;
    for (var i = 0; i < pts.length; i++) {
      var h = relu(linear(pts[i], W.point_mlp[0]));
      h = relu(linear(h, W.point_mlp[1]));
      if (pooled === null) pooled = h.map(function (v) { return v; });
      else for (var d = 0; d < h.length; d++) pooled[d] += h[d];
    }
    for (var d2 = 0; d2 < pooled.length; d2++) pooled[d2] /= pts.length;
    // head
    var z = relu(linear(pooled, W.head[0]));
    z = relu(linear(z, W.head[1]));
    // out
    var logits = linear(z, W.out);
    // softmax
    var mx = Math.max.apply(null, logits);
    var ex = logits.map(function (v) { return Math.exp(v - mx); });
    var sum = ex.reduce(function (a, b) { return a + b; }, 0);
    var probs = ex.map(function (v) { return v / sum; });
    var best = 0;
    for (var q = 1; q < probs.length; q++) if (probs[q] > probs[best]) best = q;
    return { logits: logits, probs: probs, family: W.fam[best], index: best, conf: probs[best] };
  }

  var api = { FAMILIES: FAMILIES, preprocess: preprocess, forward: forward, linear: linear, relu: relu };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.NeuroBrainEngine = api;
})(typeof window !== 'undefined' ? window : globalThis);

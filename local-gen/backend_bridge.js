/**
 * 本机后台桥接（v235 / 宪法 v4.10 第十二部分 UI2）
 * ---------------------------------------------------------------------------
 * 打通 app.html ↔ 本机 brain_web.py(8710) 的可注入桥：
 *   1) 端点白名单：仅 http://localhost|127.0.0.1:<port>，禁 userinfo/外部域名（承 safeEndpoint）
 *   2) 探测：probe() 拉 /api/health 判断后台是否在线、端点列表与能力
 *   3) 调用：ask/understand/mapQuery 调本机只读端点，带超时与失败回退
 *   4) 状态机：未探测/在线/离线，缓存 last-good 端点（localStorage 可注入，不进导出包）
 *
 * 纯逻辑、可在 Node 下测试（fetch 注入），也可内联进 app.html。
 * 诚实边界（宪法 v4.10 UI2 / A6 / 第零铁律）：
 *   - 只连本机回环地址，绝不把用户私有数据发往外部；端点永不写导出包；
 *   - 后台是在本机 Python 进程里的只读理解/检索能力，非公网服务、非外部模型；
 *   - 探测在线≠能力可用，逐端点调用结果如实返回，失败回退本体大脑不谎称后台已接通。
 */
(function (root) {
  "use strict";

  var VERSION = "v235";
  var DEFAULT_BASE = "http://127.0.0.1:8710";
  var LS_KEY = "agi_backend_bridge_v235";
  var DEFAULT_TIMEOUT = 3500;

  function nowIso() { try { return new Date().toISOString(); } catch (e) { return ""; } }

  /** 端点安全守卫：仅本机回环 http，禁 userinfo/外部 host/非 http。 */
  function safeEndpoint(u) {
    var s = String(u || "").trim();
    if (!s || /[\s@]/.test(s)) return null;
    var parsed;
    try { parsed = new URL(s); } catch (e) { return null; }
    if (parsed.username || parsed.password) return null;
    var p = (parsed.protocol || "").toLowerCase();
    var host = (parsed.hostname || "").toLowerCase();
    if (p !== "http:") return null; // 本机服务只走 http 回环
    if (host !== "localhost" && host !== "127.0.0.1" && host !== "::1") return null;
    return s.replace(/\/+$/, "");
  }

  /**
   * 后台桥。
   * opts.fetch：注入 fetch(url, {signal, ...})；缺省用 root.fetch。
   * opts.bases：候选端点数组；缺省 [DEFAULT_BASE]。
   * opts.storage：可注入 KV（存 last-good），可选。
   * opts.timeout：单请求超时 ms。
   */
  function BackendBridge(opts) {
    opts = opts || {};
    var fetchFn = typeof opts.fetch === "function" ? opts.fetch
      : (root && typeof root.fetch === "function" ? root.fetch.bind(root) : null);
    var storage = opts.storage || null;
    var timeout = isFinite(opts.timeout) && opts.timeout > 0 ? opts.timeout : DEFAULT_TIMEOUT;
    var bases = (Array.isArray(opts.bases) && opts.bases.length ? opts.bases : [DEFAULT_BASE])
      .map(safeEndpoint).filter(Boolean);
    var lastGood = null;
    try { lastGood = safeEndpoint(JSON.parse((storage && storage.getItem(LS_KEY)) || "null").base); } catch (e) {}
    var state = { status: "unknown", probedAt: null, base: lastGood || null, lastError: null, capabilities: [] };

    function order() {
      var arr = bases.slice();
      if (lastGood && arr.indexOf(lastGood) >= 0) {
        arr = [lastGood].concat(arr.filter(function (b) { return b !== lastGood; }));
      } else if (lastGood) arr = [lastGood].concat(arr);
      return arr;
    }
    function remember(base) {
      lastGood = base;
      try { storage && storage.setItem(LS_KEY, JSON.stringify({ base: base, at: nowIso() })); } catch (e) {}
    }

    function timedFetch(url, signalOpts) {
      if (!fetchFn) return Promise.reject(new Error("no-fetch"));
      var ctrl = null, timer = null;
      try { ctrl = (typeof AbortController !== "undefined") ? new AbortController() : null; } catch (e) {}
      var init = Object.assign({}, signalOpts || {});
      if (ctrl) init.signal = ctrl.signal;
      var p = fetchFn(url, init);
      if (!p || typeof p.then !== "function") return Promise.resolve(p);
      return new Promise(function (resolve, reject) {
        timer = setTimeout(function () { try { ctrl && ctrl.abort(); } catch (e) {} reject(new Error("timeout")); }, timeout);
        p.then(function (r) { clearTimeout(timer); resolve(r); },
               function (e) { clearTimeout(timer); reject(e); });
      });
    }
    function jsonOf(resp) {
      if (!resp || typeof resp.json !== "function") return Promise.resolve(resp);
      return resp.json();
    }

    /** 探测各候选端点，返回首个在线的 /api/health 结果。 */
    function probe() {
      var tries = order();
      function attempt(i) {
        if (i >= tries.length) {
          state.status = "offline"; state.probedAt = nowIso(); state.base = null;
          return Promise.resolve({ ok: false, status: "offline", tried: tries.length,
                                   note: "本机后台未启动或未接通；已保留本体大脑本地能力" });
        }
        var base = tries[i];
        return timedFetch(base + "/api/health").then(function (r) {
          return jsonOf(r).then(function (d) {
            if (r && r.ok !== false && d && (d.ok === true || d.status === "ok")) {
              state.status = "online"; state.probedAt = nowIso(); state.base = base;
              state.lastError = null; state.capabilities = Array.isArray(d.capabilities) ? d.capabilities : [];
              remember(base);
              return { ok: true, status: "online", base: base, capabilities: state.capabilities,
                       version: d.version || null, at: d.at || null };
            }
            state.lastError = "bad-health";
            return attempt(i + 1);
          });
        }).catch(function (e) {
          state.lastError = String(e && e.message || e);
          return attempt(i + 1);
        });
      }
      return attempt(0);
    }

    /** 通用调用某路径（带 query 对象），失败回退 null，不抛。 */
    function call(path, params, parser) {
      var base = state.base || order()[0];
      if (!base) return Promise.resolve({ ok: false, error: "no-endpoint" });
      var qs = "";
      if (params && typeof params === "object") {
        var parts = [];
        Object.keys(params).forEach(function (k) {
          if (params[k] == null) return;
          parts.push(encodeURIComponent(k) + "=" + encodeURIComponent(params[k]));
        });
        if (parts.length) qs = "?" + parts.join("&");
      }
      return timedFetch(base + path + qs).then(function (r) {
        return jsonOf(r).then(function (d) {
          if (r && r.ok === false) return { ok: false, error: "http-" + (r.status || "?") };
          var out = typeof parser === "function" ? parser(d) : { ok: true, data: d };
          return out && typeof out === "object" ? out : { ok: true, data: out };
        });
      }).catch(function (e) {
        state.lastError = String(e && e.message || e);
        return { ok: false, error: state.lastError, note: "后台不可用，已回退本地" };
      });
    }

    function ask(text, topK) {
      return call("/api/ask", { q: text, k: topK || 3 }, function (d) {
        if (!d || d.error) return { ok: false, error: d && d.error || "bad-response", source: "backend" };
        return { ok: true, answer: String(d.answer || ""), route: d.route || null,
                 evidence: d.evidence || null, honesty: d.honesty || null, source: "backend" };
      });
    }
    function understand(text, topK) {
      return call("/api/understand", { q: text, k: topK || 3 }, function (d) {
        if (!d || d.error) return { ok: false, error: d && d.error || "bad-response", source: "backend" };
        return { ok: true, data: d, source: "backend" };
      });
    }
    function mapQuery(text, k) {
      return call("/api/map-query", { q: text, k: k || 5 }, function (d) {
        if (!d || d.error) return { ok: false, error: d && d.error || "bad-response", source: "backend" };
        return { ok: true, data: d, source: "backend" };
      });
    }

    return {
      VERSION: VERSION, DEFAULT_BASE: DEFAULT_BASE, LS_KEY: LS_KEY,
      safeEndpoint: safeEndpoint,
      state: function () { return Object.assign({}, state); },
      probe: probe, call: call, ask: ask, understand: understand, mapQuery: mapQuery,
      bases: function () { return bases.slice(); },
      audit: function () {
        return { status: state.status, base: state.base, capabilities: state.capabilities.slice(),
                 lastError: state.lastError, localOnly: bases.every(function (b) { return safeEndpoint(b) === b; }),
                 note: "仅本机回环端点；非公网服务；探测在线≠能力可用；失败回退本体大脑。" };
      },
    };
  }

  var API = { VERSION: VERSION, DEFAULT_BASE: DEFAULT_BASE, LS_KEY: LS_KEY,
              safeEndpoint: safeEndpoint, BackendBridge: BackendBridge };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (root) root.BackendBridge = API;
})(typeof window !== "undefined" ? window : null);

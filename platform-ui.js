/* v5.18 平台控制面 UI：9 服务状态 / CRDT 密文同步 / 内容管线 / WASM 沙箱+MCP / 可观测与构建签名 */
(function () {
  'use strict';
  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]; }); }
  function api(path) { return (typeof aiApiUrl === 'function') ? aiApiUrl(path) : path; }
  // v5.19 管理令牌：仅保存在本会话 sessionStorage 与输入框，不写入任何仓库/静态文件。
  function adminToken() {
    var el = $('pfAdminToken');
    var t = (el && el.value) || '';
    if (!t) { try { t = sessionStorage.getItem('agi_admin_token') || ''; } catch (e) {} }
    return String(t || '').trim();
  }
  function adminHeaders(extra) {
    var h = Object.assign({}, extra || {});
    var t = adminToken();
    if (t) {
      // ags_ 开头为 v5.21 短时会话码（15 分钟，服务端内存会话），否则按管理令牌/签名模式传递
      if (t.indexOf('ags_') === 0) h['x-agi-admin-session'] = t;
      else h['x-agi-admin-token'] = t;
    }
    return h;
  }
  function errText(d, status) {
    if (d && d.error === 'admin_token_required') return '需要管理凭据：请填入会话码（ags_ 开头，admin-key login 生成，15 分钟有效）或服务端管理令牌';
    if (d && d.error === 'admin_session_expired') return '会话已过期：请用 admin-key login 重新生成会话码，或填入管理令牌';
    if (d && d.error === 'admin_session_invalid') return '会话无效：服务重启或令牌轮换后会话会失效，请重新生成';
    if (d && d.error === 'too_many_attempts') return '认证失败次数过多，请稍后重试';
    if (d && d.error === 'token_in_query_rejected') return '请勿在 URL 中携带令牌，请用输入框（请求头）传递';
    return (d && (d.error || d.message)) || ('http-' + status);
  }
  function saveAdminToken(v) {
    v = String(v || '').trim();
    try { sessionStorage.setItem('agi_admin_token', v); } catch (e) {}
    setText('pfAdminState', v ? (v.indexOf('ags_') === 0
      ? '会话码已保存到本会话（短时会话，仅内存会话，默认 15 分钟过期）。'
      : '管理令牌已保存到本会话（仅 sessionStorage，不落盘、不入库；建议改用 Ed25519 签名 + 会话码）。')
      : '管理凭据已清空：控制面写接口将返回 401。');
    if (v) refresh();
  }
  async function jget(path) {
    var r = await fetch(api(path), { headers: adminHeaders({}) }); var d = await r.json().catch(function () { return {}; });
    if (!r.ok && d.ok !== true) throw new Error(errText(d, r.status));
    return d;
  }
  async function jpost(path, body) {
    var r = await fetch(api(path), { method: 'POST', headers: adminHeaders({ 'content-type': 'application/json' }), body: JSON.stringify(body || {}) });
    var d = await r.json().catch(function () { return {}; });
    if (!r.ok && d.ok !== true) throw new Error(errText(d, r.status));
    return d;
  }
  function setText(id, text) { var e = $(id); if (e) e.textContent = text; }
  function setHtml(id, html) { var e = $(id); if (e) e.innerHTML = html; }

  // ---------- CRDT（LWW-Element-Map + HLC + 墓碑；与 platform/lib/crdt.mjs 同算法） ----------
  function pad(n, w) { return String(n).padStart(w, '0'); }
  function hlcTick(prev, node, wall) {
    wall = wall || Date.now();
    var cur = String(prev || '');
    var w = parseInt(cur.slice(0, 12), 16) || 0, c = parseInt(cur.slice(12, 16), 16) || 0;
    var nw = wall, nc = 0;
    if (wall <= w) { nw = w; nc = c + 1; }
    if (nc > 0xffff) { nw = w + 1; nc = 0; }
    return pad(nw.toString(16), 12) + pad(nc.toString(16), 4) + '-' + String(node || 'node').slice(0, 24);
  }
  function tsFromMs(ms, node) { return pad(Math.max(0, ms || Date.now()).toString(16), 12) + '0000-' + String(node || 'node').slice(0, 24); }
  function cmpTs(a, b) {
    var A = String((a && a.ts) || ''), B = String((b && b.ts) || '');
    if (A !== B) return A < B ? -1 : 1;
    var AN = String((a && a.node) || ''), BN = String((b && b.node) || '');
    if (AN !== BN) return AN < BN ? -1 : 1;
    return 0;
  }
  function emptyDoc(node) { return { v: 1, type: 'agi-lww-map/1', node: String(node || 'node'), clock: '', items: {} }; }
  function setItem(doc, id, value, opts) {
    opts = opts || {};
    var node = opts.node || doc.node || 'node';
    var ts = opts.ts || hlcTick(doc.clock, node, opts.wall);
    var cur = doc.items[id];
    var ent = { id: String(id), value: value === undefined ? null : value, ts: ts, node: node, deleted: !!opts.deleted };
    if (!cur || cmpTs(ent, cur) > 0) doc.items[id] = ent;
    if (!doc.clock || ts > doc.clock) doc.clock = ts;
    return doc;
  }
  function mergeDocs(a, b) {
    var out = emptyDoc((a && a.node) || (b && b.node) || 'node'), clock = '';
    [a, b].forEach(function (s) {
      if (!s || !s.items) return;
      if (s.clock && String(s.clock) > clock) clock = String(s.clock);
      Object.keys(s.items).forEach(function (id) {
        var it = s.items[id]; if (!it) return;
        var cand = { id: String(id), value: it.value === undefined ? null : it.value, ts: String(it.ts || ''), node: String(it.node || ''), deleted: !!it.deleted };
        var cur = out.items[id];
        if (!cur || cmpTs(cand, cur) > 0) out.items[id] = cand;
        if (cand.ts > clock) clock = cand.ts;
      });
    });
    var sorted = {}; Object.keys(out.items).sort().forEach(function (k) { sorted[k] = out.items[k]; }); out.items = sorted;
    out.clock = clock; out.node = (a && a.node) || (b && b.node) || 'node';
    return out;
  }
  function crdtStats(doc) {
    var items = Object.keys((doc && doc.items) || {}).map(function (k) { return doc.items[k]; });
    return { total: items.length, live: items.filter(function (x) { return !x.deleted; }).length, tombstones: items.filter(function (x) { return x.deleted; }).length };
  }
  function nodeId() {
    var n = ''; try { n = localStorage.getItem('agi_crdt_node') || ''; } catch (e) {}
    if (!n) { n = 'dev-' + Math.random().toString(36).slice(2, 8); try { localStorage.setItem('agi_crdt_node', n); } catch (e) {} }
    return n;
  }
  function loadLocalDoc() {
    try { var raw = localStorage.getItem('agi_crdt_doc'); if (raw) { var d = JSON.parse(raw); if (d && d.items) return d; } } catch (e) {}
    return emptyDoc(nodeId());
  }
  function saveLocalDoc(d) { try { localStorage.setItem('agi_crdt_doc', JSON.stringify(d)); } catch (e) {} }
  function buildLocalDoc() {
    var doc = loadLocalDoc();
    doc.node = nodeId();
    var mems = (typeof GAME !== 'undefined' && Array.isArray(GAME.memories)) ? GAME.memories : [];
    mems.forEach(function (m) {
      if (!m || m.id == null) return;
      var ms = Number(m.updatedAtMs) || Date.parse(m.time || '') || Date.now();
      var ts = tsFromMs(ms, doc.node);
      var val = { content: String(m.content || ''), tags: Array.isArray(m.tags) ? m.tags : [], category: String(m.category || ''), time: String(m.time || '') };
      var cur = doc.items[String(m.id)];
      if (!cur || cur.ts !== ts || cur.deleted) {
        setItem(doc, String(m.id), val, { ts: ts, node: doc.node });
      }
    });
    saveLocalDoc(doc);
    return doc;
  }
  function applyDocToGame(doc) {
    if (typeof GAME === 'undefined') return 0;
    GAME.memories = Array.isArray(GAME.memories) ? GAME.memories : [];
    var changed = 0;
    Object.keys(doc.items || {}).forEach(function (id) {
      var it = doc.items[id];
      var idx = GAME.memories.findIndex(function (m) { return m && String(m.id) === String(id); });
      if (it.deleted) {
        if (idx >= 0 && !GAME.memories[idx].deleted) { GAME.memories[idx].deleted = true; changed++; }
        return;
      }
      var v = it.value || {};
      if (idx >= 0) {
        var m = GAME.memories[idx];
        if (m.content !== v.content || m.category !== v.category) { m.content = v.content; m.category = v.category; m.tags = v.tags || m.tags; m.updatedAtMs = parseInt(it.ts.slice(0, 12), 16) || Date.now(); changed++; }
      } else {
        GAME.memories.push({ id: /^\d+$/.test(id) ? Number(id) : id, content: v.content || '', tags: v.tags || [], category: v.category || '其他', time: v.time || new Date().toISOString(), encrypted: true, source: 'crdt-sync', updatedAtMs: parseInt(it.ts.slice(0, 12), 16) || Date.now() });
        changed++;
      }
    });
    if (changed) {
      try { if (typeof saveGame === 'function') saveGame(); } catch (e) {}
      try { if (typeof renderMemories === 'function') renderMemories(); } catch (e) {}
    }
    return changed;
  }

  // ---------- 加密（WebCrypto PBKDF2-SHA256 210k + AES-256-GCM） ----------
  function b64(bytes) { var s = ''; bytes = new Uint8Array(bytes); for (var i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]); return btoa(s); }
  function unb64(s) { var bin = atob(s); var out = new Uint8Array(bin.length); for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i); return out; }
  async function deriveKey(pass, salt) {
    var base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pass), 'PBKDF2', false, ['deriveKey']);
    return crypto.subtle.deriveKey({ name: 'PBKDF2', salt: salt, iterations: 210000, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
  }
  async function encryptDoc(doc, pass) {
    var salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
    var key = await deriveKey(pass, salt);
    var ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv: iv }, key, new TextEncoder().encode(JSON.stringify(doc)));
    return { format: 'crdt-doc/1', v: 1, alg: 'AES-256-GCM', kdf: 'PBKDF2-SHA256', iter: 210000, salt: b64(salt), iv: b64(iv), data: b64(ct) };
  }
  async function decryptDoc(env, pass) {
    var key = await deriveKey(pass, unb64(env.salt));
    var pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: unb64(env.iv) }, key, unb64(env.data));
    return JSON.parse(new TextDecoder().decode(pt));
  }
  async function sha256hex(str) {
    var d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(str));
    return Array.from(new Uint8Array(d)).map(function (b) { return ('0' + b.toString(16)).slice(-2); }).join('');
  }

  // ---------- 状态卡片 ----------
  async function loadHealth() {
    setText('pfHealthState', '正在探测 9 个服务…');
    try {
      var d = await jget('/api/cp/health');
      var html = (d.services || []).map(function (s) {
        var h = s.health || {}, w = s.worker || {};
        var ok = h.ok === true;
        return '<div class="pf-card" data-service="' + esc(s.name) + '">' +
          '<div class="pf-card-h"><b>' + esc(s.name) + '</b><span class="pf-pill ' + (ok ? 'pf-ok' : 'pf-bad') + '">' + (ok ? '在线' : '异常') + '</span></div>' +
          '<div class="pf-card-d">' + esc((h && (h.description || h.note)) || '') + '</div>' +
          '<div class="pf-card-m">worker ' + (w.up ? 'UP' : 'DOWN') + ' · 调用 ' + (w.calls || 0) + ' · 错误 ' + (w.errors || 0) + '</div></div>';
      }).join('');
      setHtml('pfServices', html);
      setText('pfHealthState', '9 服务控制面：' + d.up + '/' + d.serviceCount + ' 在线 · worker 线程隔离' +
        (d.adminProtected ? ' · 管理令牌 ' + (d.adminTokenSource || 'kms') + (d.adminTokenFingerprint ? ' · 指纹 ' + d.adminTokenFingerprint : '') + '（KMS 封装，明文不落盘' + (d.kms && d.kms.provider ? ' · provider=' + d.kms.provider : '') + '）' : ' · 管理令牌未初始化') +
        (d.adminSigning ? ' · Ed25519 公钥 ' + d.adminSigning.keys + ' · 会话 ' + d.adminSigning.sessionTtlSec + 's' : ''));
      window.__PF_HEALTH = d;
    } catch (e) { setText('pfHealthState', '控制面探测失败：' + (e && e.message)); }
  }

  async function crdtPush() {
    var pass = (($('pfSyncPass') && $('pfSyncPass').value) || '').trim();
    var code = (($('pfSyncCode') && $('pfSyncCode').value) || '').trim() || pass;
    var out = $('pfCrdtOut');
    if (!pass) { if (out) out.textContent = '请先填写同步口令（两端一致；口令不上传，只用于本机加密）。'; return; }
    try {
      var doc = buildLocalDoc();
      var ns = (await sha256hex('agi-sync-v1|' + code)).slice(0, 40);
      var env = await encryptDoc(doc, pass);
      var key = 'crdt-' + (await sha256hex(JSON.stringify(doc))).slice(0, 32);
      var res = await jpost('/api/cp/sync/push', { ns: ns, key: key, env: env });
      var st = crdtStats(doc);
      if (out) out.innerHTML = '✓ CRDT 快照已加密上传：文档含 <b>' + st.live + '</b> 条有效 / ' + st.tombstones + ' 条墓碑 · 块 ' + String(res.key).slice(0, 14) + '… · 中继仅存密文';
      window.__PF_LAST_PUSH = { ns: ns, key: key, blocks: res.blocks };
    } catch (e) { if (out) out.textContent = '上传失败：' + ((e && e.message) || e); }
  }

  async function crdtPull() {
    var pass = (($('pfSyncPass') && $('pfSyncPass').value) || '').trim();
    var code = (($('pfSyncCode') && $('pfSyncCode').value) || '').trim() || pass;
    var out = $('pfCrdtOut');
    if (!pass) { if (out) out.textContent = '请填写与上传端一致的同步口令。'; return; }
    try {
      var ns = (await sha256hex('agi-sync-v1|' + code)).slice(0, 40);
      var res = await jget('/api/cp/sync/pull?ns=' + encodeURIComponent(ns));
      var blocks = res.blocks || [];
      if (!blocks.length) { if (out) out.textContent = '该同步空间下暂无 CRDT 密文块。'; return; }
      var local = buildLocalDoc();
      var merged = local, decrypted = 0, mergedDocs = [];
      for (var i = 0; i < blocks.length; i++) {
        try { var d = await decryptDoc(blocks[i].env, pass); d.node = d.node || ('remote-' + i); mergedDocs.push(d); decrypted++; } catch (e) {}
      }
      if (!decrypted) { if (out) out.textContent = '拉取到 ' + blocks.length + ' 个密文块，但口令不匹配或密文损坏，未写入任何数据。'; return; }
      mergedDocs.forEach(function (d) { merged = mergeDocs(merged, d); });
      saveLocalDoc(merged);
      var changed = applyDocToGame(merged);
      var st = crdtStats(merged);
      if (out) out.innerHTML = '✓ 已拉取 ' + decrypted + '/' + blocks.length + ' 个密文块并 CRDT 合并：有效 <b>' + st.live + '</b> 条 · 墓碑 ' + st.tombstones + ' 条 · 本机写入/更新 ' + changed + ' 条<br><span style="color:var(--sub);">合并为 HLC LWW-Element-Map，交换律/结合律/幂等；冲突按 (时钟, 节点) 全序收敛。</span>';
      window.__PF_LAST_PULL = { decrypted: decrypted, blocks: blocks.length, merged: st, changed: changed };
    } catch (e) { if (out) out.textContent = '拉取失败：' + ((e && e.message) || e); }
  }

  async function crdtSelfTest() {
    var out = $('pfCrdtOut');
    try {
      var n1 = 'dev-a', n2 = 'dev-b';
      var a = emptyDoc(n1), b = emptyDoc(n2);
      setItem(a, 'm1', { content: 'A 版本' }, { ts: hlcTick('', n1, 1000), node: n1 });
      setItem(b, 'm1', { content: 'B 版本' }, { ts: hlcTick('', n2, 2000), node: n2 });
      setItem(a, 'm2', { content: '仅 A' }, { ts: hlcTick('', n1, 1500), node: n1 });
      setItem(b, 'm3', { content: '仅 B' }, { ts: hlcTick('', n2, 1600), node: n2 });
      var ab = mergeDocs(a, b), ba = mergeDocs(b, a);
      var c1 = JSON.stringify(ab.items), c2 = JSON.stringify(ba.items);
      var srv = await jpost('/api/cp/sync/crdt-merge', { docs: [a, b] });
      if (out) out.innerHTML = '✓ CRDT 自测：交换律 ' + (c1 === c2) + ' · 冲突取较新 B=' + (ab.items.m1.value.content === 'B 版本') + ' · 条目 ' + Object.keys(ab.items).length +
        ' · 服务端合并摘要 <span class="mono">' + esc(((srv && srv.digest) || '').slice(0, 16)) + '…</span>';
      window.__PF_CRDT_SELFTEST = { commutative: c1 === c2, winner: ab.items.m1.value.content, items: Object.keys(ab.items).length, serverDigest: srv && srv.digest };
    } catch (e) { if (out) out.textContent = '自测失败：' + ((e && e.message) || e); }
  }

  // ---------- 内容管线 ----------
  async function contentSubmit() {
    var text = (($('pfContentText') && $('pfContentText').value) || '').trim();
    var out = $('pfContentOut');
    if (!text) { if (out) out.textContent = '请输入待检测内容。'; return; }
    try {
      var person = (($('pfContentPerson') && $('pfContentPerson').value) || '').trim();
      var r = await jpost('/api/cp/content/submit', { text: text, title: 'UI 提交', targetPerson: person });
      window.__PF_CONTENT_ID = r.id;
      var stages = (r.stages || []).map(function (s) {
        return '<div class="pf-stage"><b>' + esc(s.name) + '</b> · ' + esc(s.note || '') + '</div>';
      }).join('');
      if (out) out.innerHTML = '提交 ID <span class="mono">' + esc(r.id) + '</span> · 状态 <b>' + esc(r.status) + '</b> · 风险分 ' + r.riskScore + '（' + esc(r.riskLevel) + '）<br>' +
        '<div style="margin:6px 0;">AI 标识：' + esc(r.aiLabel && r.aiLabel.visibleLabel) + ' · 水印 ' + esc(r.aiLabel && r.aiLabel.watermarkId) + '</div>' +
        stages +
        '<div style="margin-top:6px;">人工闸门：' + (r.status === 'pending_human'
          ? '<button class="btn btn-sm btn-primary" onclick="PlatformUI.contentReview(\'approve\')">人工通过</button> <button class="btn btn-sm btn-secondary" onclick="PlatformUI.contentReview(\'reject\')">人工驳回</button> <button class="btn btn-sm btn-secondary" onclick="PlatformUI.contentPublish()">未审批直接发布（应被拒）</button>'
          : '<span class="pf-pill pf-bad">' + esc(r.status) + '</span>') + '</div>';
      window.__PF_LAST_CONTENT = r;
    } catch (e) { if (out) out.textContent = '提交失败：' + ((e && e.message) || e); }
  }

  async function contentReview(decision) {
    var id = window.__PF_CONTENT_ID; var out = $('pfContentOut');
    if (!id) { if (out) out.textContent = '请先提交一条内容。'; return; }
    try {
      var r = await jpost('/api/cp/content/review', { id: id, decision: decision, reviewer: 'ui-human', note: 'UI 人工审核' });
      if (out) out.innerHTML = '人工回首：<b>' + esc(r.status) + '</b> · 审核人 ' + esc((r.review && r.review.reviewer) || '') +
        (r.status === 'approved' ? ' <button class="btn btn-sm btn-primary" onclick="PlatformUI.contentPublish()">发布并签名清单</button>' : '');
      window.__PF_LAST_REVIEW = r;
    } catch (e) { if (out) out.textContent = '审批失败：' + ((e && e.message) || e); }
  }

  async function contentPublish() {
    var id = window.__PF_CONTENT_ID; var out = $('pfContentOut');
    if (!id) return;
    try {
      var r = await jpost('/api/cp/content/publish', { id: id });
      if (out) out.innerHTML = '✓ 已发布（人工闸门通过）：<b>' + esc(r.status) + '</b><br>清单根 <span class="mono">' + esc((r.manifest && r.manifest.contentHash || '').slice(0, 24)) + '…</span> · 签名 <span class="mono">' + esc(String(r.signature || '').slice(0, 36)) + '…</span><br><span style="color:var(--sub);">AI 标识已随清单签名；不等同 C2PA 联盟认证。</span>';
      window.__PF_LAST_PUBLISH = r;
    } catch (e) {
      if (out) out.innerHTML = '✗ 发布被拒：<b>' + esc((e && e.message) || e) + '</b><br><span style="color:var(--sub);">未通过人工闸门的内容不能发布（预期行为）。</span>';
      window.__PF_LAST_PUBLISH_ERR = (e && e.message) || String(e);
    }
  }

  // ---------- WASM 沙箱 + MCP ----------
  async function wasmSample() {
    try {
      var r = await jpost('/api/cp/agent/wasm-sample', {});
      var ta = $('pfWasmInput'); if (ta) ta.value = r.runnable || '';
      setText('pfWasmNote', '已填入最小示例 (i32 -> i32 +1)；也可填带宿主 import 的模块测试拒绝。');
    } catch (e) { setText('pfWasmNote', '示例获取失败：' + (e && e.message)); }
  }
  async function wasmRun() {
    var ta = $('pfWasmInput'); var out = $('pfWasmOut');
    var wasm = ta ? ta.value.trim() : '';
    if (!wasm) { if (out) out.textContent = '请先填入 WASM base64（可点“填入示例”）。'; return; }
    try {
      var r = await jpost('/api/cp/agent/wasm-run', { wasm: wasm, input: 41 });
      if (r.result && r.result.ok) {
        if (out) out.innerHTML = '✓ 沙箱执行成功：run(41) = <b>' + esc(r.result.result) + '</b> · ' + esc(r.result.elapsedMs) + ' ms · 导入 0 个 · 超时上限 ' + r.sandbox.timeoutMs + 'ms';
        window.__PF_WASM = r;
      } else {
        if (out) out.innerHTML = '✗ 沙箱拒绝/失败：<b>' + esc((r.result && r.result.error) || r.error || 'failed') + '</b>' + (r.result && r.result.imports ? ' · imports=' + esc(JSON.stringify(r.result.imports)) : '');
        window.__PF_WASM = r;
      }
    } catch (e) { if (out) out.textContent = '执行失败：' + ((e && e.message) || e); }
  }
  async function wasmImportsTest() {
    try {
      var s = await jpost('/api/cp/agent/wasm-sample', {});
      var ta = $('pfWasmInput'); if (ta) ta.value = s.withImports || '';
      await wasmRun();
    } catch (e) {}
  }
  async function loadMcp() {
    try {
      var r = await jpost('/api/cp/agent/tools', {});
      var m = r.mcp || {};
      setHtml('pfMcpOut', 'MCP 协议 ' + esc(m.protocol) + ' · 传输 ' + esc((m.transport || []).join('/')) +
        '<br>工具：' + (m.tools || []).map(function (t) { return '<span class="pf-tag">' + esc(t) + '</span>'; }).join('') +
        '<br><span class="mono" style="font-size:11px;">' + esc((m.config && (m.config.command + ' ' + m.config.args.join(' '))) || '') + '</span>' +
        '<br><span style="color:var(--sub);">stdio 服务：<code>node platform/mcp-server.mjs</code>；HTTP JSON-RPC：<code>POST /api/mcp</code></span>');
      window.__PF_MCP = m;
    } catch (e) { setHtml('pfMcpOut', '加载失败：' + esc(e && e.message)); }
  }

  // ---------- 可观测性 / SBOM / 构建签名 ----------
  async function refreshSlo() {
    try {
      var d = await jget('/api/cp/observability/slo');
      var rows = (d.slo || []).map(function (s) {
        return '<div class="pf-stage"><b>' + esc(s.id) + '</b> · 实际 ' + esc(s.actual) + ' / 目标 ' + esc(s.target) + ' · ' +
          (s.ok ? '<span class="pf-pill pf-ok">达标</span>' : '<span class="pf-pill pf-bad">未达标</span>') + ' · 预算剩余 ' + esc(s.budgetRemaining) + '%</div>';
      }).join('');
      setHtml('pfSloOut', '采样窗口 ' + esc(d.samples) + ' 次请求 · 可用性 ' + esc(d.availability) + ' · p95 ' + esc(d.p95ms) + ' ms' + rows +
        '<div style="margin-top:5px;"><a href="/metrics" target="_blank" rel="noopener">/metrics（Prometheus 文本）</a> · <span style="color:var(--sub);">' + esc(d.note || '') + '</span></div>');
      window.__PF_SLO = d;
    } catch (e) { setHtml('pfSloOut', 'SLO 读取失败：' + esc(e && e.message)); }
  }
  async function loadAttestation() {
    try {
      var d = await jget('/api/cp/gateway/attestation');
      var m = d.manifest || {};
      setHtml('pfBuildOut', '构建版本 <b>' + esc(m.version) + '</b> · 工件 ' + esc(m.artifactCount) + ' 个 · 根哈希 <span class="mono">' + esc(String(m.rootHash || '').slice(0, 24)) + '…</span><br>' +
        '签名 <span class="mono">' + esc(String(d.signature || '').slice(0, 40)) + '…</span><br>' +
        '<span style="color:var(--sub);">' + esc(d.note || '') + '</span>');
      window.__PF_BUILD = d;
    } catch (e) { setHtml('pfBuildOut', '构建清单失败：' + esc(e && e.message)); }
  }
  async function loadSbom() {
    try {
      var r = await fetch(api('/sbom.json'));
      var d = await r.json();
      if (!d.ok) throw new Error(d.error || 'sbom_failed');
      var by = {};
      (d.sbom.components || []).forEach(function (c) {
        var eco = (c.properties || []).filter(function (p) { return p.name === 'agi:ecosystem'; })[0];
        var k = eco ? eco.value : 'platform';
        by[k] = (by[k] || 0) + 1;
      });
      setHtml('pfSbomOut', 'CycloneDX ' + esc(d.sbom.specVersion) + ' · 组件 ' + esc((d.sbom.components || []).length) + ' 个（' +
        Object.keys(by).map(function (k) { return esc(k) + ' ' + by[k]; }).join(' · ') + '）· 摘要 <span class="mono">' + esc(String(d.digest || '').slice(0, 16)) + '…</span>');
      window.__PF_SBOM = d;
    } catch (e) { setHtml('pfSbomOut', 'SBOM 读取失败：' + esc(e && e.message)); }
  }

  function refresh() {
    var el = $('pfAdminToken');
    if (el && !el.value) { try { el.value = sessionStorage.getItem('agi_admin_token') || ''; } catch (e) {} }
    loadHealth(); refreshSlo(); loadMcp(); loadAttestation();
  }

  window.PlatformUI = {
    refresh: refresh, loadHealth: loadHealth,
    crdtPush: crdtPush, crdtPull: crdtPull, crdtSelfTest: crdtSelfTest,
    contentSubmit: contentSubmit, contentReview: contentReview, contentPublish: contentPublish,
    wasmSample: wasmSample, wasmRun: wasmRun, wasmImportsTest: wasmImportsTest, loadMcp: loadMcp,
    refreshSlo: refreshSlo, loadAttestation: loadAttestation, loadSbom: loadSbom, saveAdminToken: saveAdminToken,
    // 暴露纯函数供端到端验证
    _crdt: { emptyDoc: emptyDoc, setItem: setItem, mergeDocs: mergeDocs, hlcTick: hlcTick, tsFromMs: tsFromMs, stats: crdtStats },
  };
})();

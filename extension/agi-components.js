/*!
 * AGI Engine Reusable Components v1.0 (agi-components/1)
 * ------------------------------------------------------------------
 * 零依赖、零网络、零外链的可复用组件库。任意网页引入本文件后即可：
 *   1) <agi-plan-templates>       5 步执行计划 · 可复用模板组件
 *   2) <agi-pricing-subscribe>    创作定价 · 积分订阅组件
 *   3) <agi-module-graph>         模块联动图谱组件（含浏览器插件安装区）
 *   4) AgiComponents.PlanTemplates / PricingSubscribe / ModuleGraph 纯逻辑 API
 *   5) AgiComponents.bookmarklet() 生成可拖入书签栏的「一键插入图谱」插件代码
 *   6) AgiComponents.injectGraph() 在任意页面直接插入模块联动图谱浮层
 *
 * 诚实边界（与宿主平台一致）：
 *   - 全部为本机确定性模板与本机演示记账；积分非代币、不可提现/转让、不承诺收益。
 *   - 真实跨用户结算与收款需后端权威账本 + 身份 + 持牌支付 + 代扣个税，本版本未部署。
 *   - 连接器仅指向官方授权入口，不收集第三方账号密码/令牌、不代登录、不代发。
 *   - 图谱为本机模块联动可视化，不是训练中的神经网络，不宣称 GPU 训练或外部模型。
 */
(function (root) {
  'use strict';

  var SIG = 'agi-components/1';
  function zhDefault() { return true; }
  function B(z, e, Bfn) { return typeof Bfn === 'function' ? Bfn(z, e) : (zhDefault() ? z : e); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function readJSON(k, d) {
    try { var v = JSON.parse(localStorage.getItem(k) || ''); return v != null ? v : d; }
    catch (e) { return d; }
  }
  function writeJSON(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function uid(p) { return p + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 5); }
  function emit(el, name, detail) {
    try { el.dispatchEvent(new CustomEvent(name, { detail: detail, bubbles: true, composed: true })); } catch (e) {}
  }

  /* ── 1. 5 步执行计划 · 可复用模板引擎 ─────────────────────────────────── */
  var DEFAULT_CATALOG = [
    { id: 'xhs', zh: '小红书', en: 'Xiaohongshu', docs: 'https://open.xiaohongshu.com/' },
    { id: 'feishu', zh: '飞书', en: 'Feishu', docs: 'https://open.feishu.cn/' },
    { id: 'notion', zh: 'Notion', en: 'Notion', docs: 'https://www.notion.so/my-integrations' },
    { id: 'email', zh: '邮箱', en: 'Email', docs: 'https://developers.google.com/gmail/api' },
    { id: 'weibo', zh: '微博', en: 'Weibo', docs: 'https://open.weibo.com/' }
  ];
  var DEFAULT_ACTS = [
    { kw: /发布|发一条|发到|发去|分享到|post|publish|share/i, zh: '发布内容', en: 'Publish content', sc: ['content.write'] },
    { kw: /汇总|整理|读取|看看|抓取|统计|summarize|read|fetch|collect/i, zh: '读取并汇总', en: 'Read & summarize', sc: ['content.read'] },
    { kw: /回复|评论|私信|reply|comment|message/i, zh: '回复互动', en: 'Reply & interact', sc: ['content.read', 'content.write'] },
    { kw: /上传|备份|同步|upload|backup/i, zh: '上传备份', en: 'Upload & back up', sc: ['file.write'] },
    { kw: /定时|排期|提醒|schedule|remind/i, zh: '定时排期', en: 'Schedule', sc: ['content.write'] }
  ];
  var DEFAULT_BUILTIN = [
    { id: 'b_xhs', zh: '汇总发小红书', en: 'Summarize → Xiaohongshu', line: '把记忆汇总发到小红书', enLine: 'Summarize memories and publish to Xiaohongshu' },
    { id: 'b_feishu', zh: '周计划到飞书', en: 'Weekly plan → Feishu', line: '把本周计划整理到飞书', enLine: 'Organize this week plan and upload to Feishu' },
    { id: 'b_notion', zh: '笔记备份到Notion', en: 'Notes → Notion', line: '把笔记备份到 Notion', enLine: 'Back up reading notes to Notion' },
    { id: 'b_email', zh: '邮箱定时提醒', en: 'Scheduled Email', line: '给邮箱设置定时提醒', enLine: 'Schedule a reminder in Email' },
    { id: 'b_weibo', zh: '回复微博评论', en: 'Reply on Weibo', line: '回复微博评论', enLine: 'Reply to Weibo comments' }
  ];

  function PlanTemplates(opts) {
    opts = opts || {};
    this.B = opts.B || function (z, e) { return B(z, e, opts.bi); };
    this.esc = opts.esc || esc;
    this.K_TPL = opts.storageKey || 'agi_agent_plan_tpl_v1';
    this.catalog = opts.catalog || DEFAULT_CATALOG;
    this.acts = opts.acts || DEFAULT_ACTS;
    this.builtin = opts.builtin || DEFAULT_BUILTIN;
    this.markStatus = opts.markStatus || function () { return null; };
  }
  PlanTemplates.prototype.custom = function () {
    var a = readJSON(this.K_TPL, []); return Array.isArray(a) ? a : [];
  };
  PlanTemplates.prototype.saveCustom = function (list) { writeJSON(this.K_TPL, list.slice(0, 40)); };
  PlanTemplates.prototype.plan = function (text) {
    var t = String(text || '').trim(); if (!t) return null;
    var self = this, Bf = this.B;
    var c = null;
    this.catalog.forEach(function (x) {
      if (c) return;
      var pat = String(x.zh || '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '|' + x.id + '|' + String(x.en || '').split(' / ')[0];
      try { if (new RegExp(pat, 'i').test(t)) c = x; } catch (e) {}
    });
    var a = this.acts.find(function (x) { return x.kw.test(t); }) || { zh: '执行一句话意图', en: 'Carry out one-line intent', sc: ['action.plan'] };
    var target = c ? Bf(c.zh, c.en) : Bf('未指定平台（先选一个连接器）', 'No platform specified (pick a connector first)');
    var st = c ? this.markStatus(c.id) : null;
    var connText = st === 'persistent'
      ? Bf('永久标记·未核验', 'persistent mark · unverified')
      : st === 'session'
        ? Bf('会话标记·未核验', 'session mark · unverified')
        : Bf('未标记（需你先在官方渠道授权）', 'not marked (authorize via official channel first)');
    var connEn = st ? 'marked on device · unverified' : 'not marked (official authorization needed)';
    var steps = [
      Bf('① 识别目标：' + target, '① Identify target: ' + target),
      Bf('② 拆解意图：' + a.zh, '② Parse intent: ' + a.en),
      Bf('③ 检查连接器状态：' + connText, '③ Check connector: ' + connEn),
      Bf('④ 所需权限：' + a.sc.join(' / ') + '（最小权限）', '④ Required scopes: ' + a.sc.join(' / ') + ' (least privilege)'),
      Bf('⑤ 执行状态：未真实执行——本版本无服务端 OAuth 代理，不代登录、不代发、不读他人账号',
        "⑤ Execution: not actually run — no server-side OAuth proxy in this version; no login, posting, or reading others' accounts")
    ];
    return { platform: c ? c.id : null, target: target, action: a.zh, scopes: a.sc, steps: steps, marked: !!st };
  };
  PlanTemplates.prototype.list = function () {
    var Bf = this.B;
    return this.builtin.map(function (t) {
      return { id: t.id, name: Bf(t.zh, t.en), line: Bf(t.line, t.enLine), builtin: true };
    }).concat(this.custom().map(function (t) {
      return { id: t.id, name: String(t.name || '').slice(0, 40), line: String(t.line || '').slice(0, 160), builtin: false, ts: t.ts };
    }));
  };
  PlanTemplates.prototype.save = function (name, line) {
    var n = String(name || '').trim().slice(0, 40), l = String(line || '').trim().slice(0, 160);
    if (!n || !l) return { ok: false, msg: this.B('请填模板名和一句话意图', 'Enter a template name and one-line intent') };
    var p = this.plan(l); if (!p) return { ok: false, msg: this.B('先写一句话意图', 'Write a one-line intent first') };
    var rec = { id: uid('t_'), name: n, line: l, ts: Date.now() };
    var list = this.custom(); list.unshift(rec); this.saveCustom(list);
    return { ok: true, tpl: rec, steps: p.steps, msg: this.B('已保存可复用模板「' + n + '」（5 步计划可一键套用）', 'Saved reusable template "' + n + '" (5-step plan, one-tap reuse)') };
  };
  PlanTemplates.prototype.remove = function (id) {
    this.saveCustom(this.custom().filter(function (t) { return t.id !== id; }));
    return { ok: true, msg: this.B('已删除自建模板', 'Custom template deleted') };
  };
  PlanTemplates.prototype.apply = function (id) {
    var t = this.list().find(function (x) { return x.id === id; });
    if (!t) return { ok: false, msg: this.B('模板不存在', 'Template not found') };
    return { ok: true, tpl: t, plan: this.plan(t.line) };
  };
  PlanTemplates.prototype.exportJSON = function () {
    return JSON.stringify({ sig: SIG, kind: 'plan-templates', v: 1, templates: this.custom() }, null, 2);
  };
  PlanTemplates.prototype.importJSON = function (json) {
    try {
      var d = JSON.parse(String(json || '{}'));
      var arr = Array.isArray(d) ? d : (d && Array.isArray(d.templates) ? d.templates : []);
      var list = this.custom(), added = 0, self = this;
      arr.forEach(function (t) {
        if (t && t.name && t.line && !list.some(function (x) { return x.name === t.name && x.line === t.line; })) {
          list.unshift({ id: uid('t_'), name: String(t.name).slice(0, 40), line: String(t.line).slice(0, 160), ts: Date.now() });
          added++;
        }
      });
      this.saveCustom(list);
      return { ok: true, added: added, msg: this.B('已导入 ' + added + ' 个模板', 'Imported ' + added + ' template(s)') };
    } catch (e) { return { ok: false, msg: this.B('模板 JSON 格式不正确', 'Invalid template JSON') }; }
  };
  PlanTemplates.prototype.panelHtml = function (ids) {
    ids = ids || {};
    var Bf = this.B, e = this.esc, self = this;
    var tpls = this.list();
    var nameId = ids.name || 'agiTplName', fileId = ids.file || 'agiTplFile';
    var head = '<div style="font-size:12px;font-weight:700;color:var(--pri,#4fd1ff);margin:10px 0 6px;">' +
      e(Bf('◈ 5 步执行计划 · 可复用模板（一键套用，随时保存自己的）', '◈ Reusable 5-step plan templates (one-tap reuse, save your own)')) + '</div>';
    var form = '<div class="cs-row"><input class="cs-input" id="' + e(nameId) + '" maxlength="40" aria-label="' + e(Bf('给这套执行计划起个模板名', 'Name this plan template')) + '" placeholder="' + e(Bf('模板名，如「每日汇总发布」', 'Template name, e.g. "Daily digest post"')) + '">' +
      '<button type="button" class="cs-btn" data-act="save">' + e(Bf('＋ 存为模板', '＋ Save template')) + '</button></div>';
    var cards = '<div class="cs-tpl-grid">' + tpls.map(function (t) {
      return '<div class="cs-tpl-card" data-tpl="' + e(t.id) + '"><b>' + e(t.name) + '</b>' +
        '<div class="cs-tpl-meta">' + e(Bf('示例意图：', 'Example: ')) + e(t.line) + '</div>' +
        '<div class="cs-tpl-actions"><button type="button" data-act="apply" data-id="' + e(t.id) + '">' + e(Bf('▶ 一键套用', '▶ Apply')) + '</button>' +
        (t.builtin ? '' : '<button type="button" class="danger" data-act="remove" data-id="' + e(t.id) + '">' + e(Bf('删除', 'Delete')) + '</button>') +
        '</div></div>';
    }).join('') + '</div>';
    var io = '<div class="cs-row"><button type="button" class="cs-btn" data-act="export">' + e(Bf('⬇ 导出模板 JSON', '⬇ Export templates')) + '</button>' +
      '<button type="button" class="cs-btn" data-act="import">' + e(Bf('⬆ 导入模板 JSON', '⬆ Import templates')) + '</button>' +
      '<input type="file" id="' + e(fileId) + '" accept="application/json,.json" aria-label="' + e(Bf('选择模板 JSON 文件导入', 'Choose a template JSON file to import')) + '" style="display:none;" data-act="file"></div>';
    return head + form + cards + io;
  };

  /* ── 2. 创作定价 · 积分订阅引擎 ───────────────────────────────────────── */
  function PricingSubscribe(opts) {
    opts = opts || {};
    this.B = opts.B || function (z, e) { return B(z, e, opts.bi); };
    this.esc = opts.esc || esc;
    this.K_PRICE = opts.priceKey || 'agi_creator_works_v1';
    this.K_ACCESS = opts.accessKey || 'agi_work_access_log_v1';
    this.settle = opts.settle || null;       // 宿主注入的分账函数 (id, price) -> {ok,price,platformFee,creatorShare}
    this.balance = opts.balance || function () { return 0; };
    this.topUpFn = opts.topUpFn || null;
    this.withdrawFn = opts.withdrawFn || null;
    this.compliance = opts.compliance || function () { return { payoutRailEnabled: false, met: 0, total: 8 }; };
  }
  PricingSubscribe.prototype.priceMap = function () {
    var m = readJSON(this.K_PRICE, {}); return m && typeof m === 'object' && !Array.isArray(m) ? m : {};
  };
  PricingSubscribe.prototype.accessLog = function () {
    var a = readJSON(this.K_ACCESS, []); return Array.isArray(a) ? a : [];
  };
  PricingSubscribe.prototype.works = function (items) {
    var pm = this.priceMap();
    return (items || []).map(function (w) {
      return Object.assign({ mode: 'free', price: 0, sub: 'once' }, pm[w.id] || {}, w);
    });
  };
  PricingSubscribe.prototype.setPrice = function (id, mode, price) {
    var m = mode === 'paid' ? 'paid' : 'free';
    var p = m === 'paid' ? Math.max(1, Math.min(100000, Math.round(Number(price) || 0))) : 0;
    var pm = this.priceMap(); pm[id] = { mode: m, price: p, sub: 'once', ts: Date.now() };
    writeJSON(this.K_PRICE, pm);
    return { ok: true, msg: m === 'paid'
      ? this.B('已设为有偿 ' + p + ' 积分解锁（本机演示记账）', 'Set to paid: ' + p + ' points to unlock (on-device demo)')
      : this.B('已设为无偿公开查看', 'Set to free to view') };
  };
  PricingSubscribe.prototype.logAccess = function (ev) {
    var a = this.accessLog(); a.unshift(ev); writeJSON(this.K_ACCESS, a.slice(0, 120));
  };
  PricingSubscribe.prototype.unlock = function (id, items) {
    var w = this.works(items).find(function (x) { return x.id === id; });
    if (!w) return { ok: false, msg: this.B('作品不存在', 'Work not found') };
    if (w.mode !== 'paid' || w.price <= 0) {
      this.logAccess({ id: uid('acc_'), workId: id, title: w.title, price: 0, fee: 0, share: 0, free: true, ts: Date.now() });
      return { ok: true, free: true, msg: this.B('《' + w.title + '》无偿公开，可直接查看（已记一条本机访问）', '"' + w.title + '" is free to view (local access logged)') };
    }
    if (!this.settle) return { ok: false, msg: this.B('结算组件未就绪', 'Settlement module not ready') };
    var r = this.settle(id, w.price);
    if (!r || !r.ok) return { ok: false, msg: this.B('积分不足或分账未就绪，当前余额 ' + this.balance() + '，需 ' + w.price + ' 分', 'Insufficient points or settlement not ready: balance ' + this.balance() + ', need ' + w.price) };
    this.logAccess({ id: uid('acc_'), workId: id, title: w.title, price: r.price, fee: r.platformFee, share: r.creatorShare, free: false, simulation: true, ts: Date.now() });
    return { ok: true, free: false, price: r.price, fee: r.platformFee, share: r.creatorShare,
      msg: this.B('已用 ' + r.price + ' 积分解锁《' + w.title + '》· 平台 ' + r.platformFee + ' 分 + 创作者 ' + r.creatorShare + ' 分（本机同一身份演示记账，非真实跨用户支付）',
        'Unlocked "' + w.title + '" for ' + r.price + ' pts · platform ' + r.platformFee + ' + creator ' + r.creatorShare + ' (same-identity local demo, not real cross-user payment)') };
  };
  PricingSubscribe.prototype.topUp = function (cny) {
    if (!this.topUpFn) return { ok: false, msg: this.B('演示充值组件未接入', 'Demo top-up not wired') };
    var r = this.topUpFn(cny);
    return { ok: !!r.ok, simulation: !!r.simulation, order: r.order,
      msg: r.ok ? (r.simulation
        ? this.B('已生成本机演示充值单 +' + r.order.points + ' 积分（非真实付款、非真实货币；真实收单需持牌通道，当前未启用）', 'Demo top-up +' + r.order.points + ' pts (no real charge, not real money; licensed acquiring not enabled)')
        : this.B('充值单已创建，等待持牌通道回调', 'Top-up order created, awaiting licensed rail callback'))
        : this.B('充值未成功', 'Top-up failed') };
  };
  PricingSubscribe.prototype.withdrawPreview = function (cny, months) {
    if (!this.withdrawFn) return { ok: false, msg: this.B('真实资金通道未启用（fail-closed），未入账、未打款、不承诺收益', 'Real payout rail disabled (fail-closed): no booking, no transfer, no income promise') };
    return this.withdrawFn(cny, months);
  };
  PricingSubscribe.prototype.stats = function (items) {
    var ws = this.works(items), log = this.accessLog(), comp = this.compliance();
    return { works: ws.length, paid: ws.filter(function (w) { return w.mode === 'paid'; }).length,
      free: ws.filter(function (w) { return w.mode !== 'paid'; }).length, unlocks: log.length,
      balance: this.balance(), railOn: !!comp.payoutRailEnabled, met: comp.met, total: comp.total };
  };
  PricingSubscribe.prototype.honestNote = function () {
    return this.B('诚实边界：对话生成的文档/书/电影/小应用都是你的本机创作；无偿或有偿积分解锁由你自己设定。积分只是本机演示记账、非代币、不可提现/转让、不承诺收益；真实「别人充值买积分看你作品 + 你依法提现」需要后端权威账本 + 身份 + 持牌支付 + 代扣个税，本版本未部署、默认关闭（fail-closed），故不虚报已可收款或提现。',
      'Honest limits: docs/books/films/apps you make in chat are your on-device creations; you decide free or paid point access. Points are on-device demo bookkeeping, not tokens, not withdrawable/transferable, no income promise. Real "others top up to unlock your work + lawful creator payout" needs a backend ledger + identity + licensed payment + tax withholding, not deployed here and fail-closed by default — no false claim of live payouts.');
  };
  PricingSubscribe.prototype.panelHtml = function (items, ids) {
    ids = ids || {};
    var Bf = this.B, e = this.esc;
    var st = this.stats(items), ws = this.works(items), comp = this.compliance();
    var head = '<div class="cs-stats">' + e(Bf('可定价作品 ', 'Priced works ')) + '<b>' + st.works + '</b>' +
      e(Bf(' · 有偿 ', ' · paid ')) + '<b>' + st.paid + '</b>' + e(Bf(' · 无偿 ', ' · free ')) + '<b>' + st.free + '</b>' +
      e(Bf(' · 解锁 ', ' · unlocks ')) + '<b>' + st.unlocks + '</b>' +
      e(Bf(' · 积分 ', ' · points ')) + '<b>' + st.balance + '</b>' +
      e(Bf(' · 真实资金通道 ', ' · payout rail ')) + '<b>' + (st.railOn ? e(Bf('已启用', 'enabled')) : e(Bf('未启用 ' + st.met + '/' + st.total, 'disabled ' + st.met + '/' + st.total))) + '</b></div>';
    var note = '<p class="cs-note">' + e(this.honestNote()) + '</p>';
    var docTitle = ids.docTitle || 'agiDocTitle', docPrice = ids.docPrice || 'agiDocPrice';
    var reg = '<div class="cs-row"><input class="cs-input" id="' + e(docTitle) + '" maxlength="40" aria-label="' + e(Bf('把对话文档登记为可定价作品的标题', 'Title to register a chat document as a priced work')) + '" placeholder="' + e(Bf('给一份对话文档起名，登记为作品', 'Name a chat document to register as a work')) + '">' +
      '<input class="cs-input" id="' + e(docPrice) + '" type="number" min="1" max="100000" value="10" aria-label="' + e(Bf('作品积分价格', 'Work price in points')) + '" style="flex:0 0 80px;">' +
      '<button type="button" class="cs-btn" data-act="reg-free">' + e(Bf('＋ 无偿作品', '＋ Free work')) + '</button>' +
      '<button type="button" class="cs-btn" data-act="reg-paid">' + e(Bf('＋ 有偿作品', '＋ Paid work')) + '</button></div>';
    var list = ws.length ? '<div class="cs-work-grid">' + ws.map(function (w) {
      return '<div class="cs-work-card" data-work="' + e(w.id) + '"><b>' + e(w.title) + '</b>' +
        '<div class="cs-work-meta">' + e(w.desc) + ' · <span class="cs-work-price">' + (w.mode === 'paid' ? e(Bf('有偿 ' + w.price + ' 积分', 'Paid · ' + w.price + ' pts')) : e(Bf('无偿', 'Free'))) + '</span></div>' +
        '<div class="cs-work-actions">' +
        '<input type="number" min="1" max="100000" value="' + (w.price || 10) + '" aria-label="' + e(Bf('积分价格', 'Price in points')) + '">' +
        '<button type="button" data-act="price-paid" data-id="' + e(w.id) + '">' + e(Bf('设有偿', 'Set paid')) + '</button>' +
        '<button type="button" data-act="price-free" data-id="' + e(w.id) + '">' + e(Bf('设无偿', 'Set free')) + '</button>' +
        '<button type="button" data-act="unlock" data-id="' + e(w.id) + '">' + e(Bf('🔓 解锁查看', '🔓 Unlock')) + '</button>' +
        '</div></div>';
    }).join('') + '</div>' : '<div class="cs-out">' + e(Bf('还没有可定价作品。去「一句话做小应用」「生成文档」或「书与电影」创作，再回来定价；也可以直接在上面登记一份对话文档。', 'No works yet. Create via "One sentence → app", "Docs / files", or "Book & film", then set a price here — or register a chat document above.')) + '</div>';
    var outId = ids.out || 'agiWorkOut';
    var topCny = ids.topCny || 'agiTopCny', wdCny = ids.wdCny || 'agiWdCny';
    var reader = '<div style="font-size:12px;font-weight:700;color:var(--pri,#4fd1ff);margin:10px 0 6px;">' + e(Bf('◈ 读者：充值买积分 → 解锁作品', '◈ Readers: top up points → unlock works')) + '</div>' +
      '<div class="cs-row"><input class="cs-input" id="' + e(topCny) + '" type="number" min="1" max="10000" value="10" aria-label="' + e(Bf('演示充值金额（元）', 'Demo top-up amount (CNY)')) + '" style="flex:0 0 90px;">' +
      '<button type="button" class="cs-btn" data-act="topup">' + e(Bf('＋ 充值积分（演示）', '＋ Top up points (demo)')) + '</button></div>' +
      '<div class="cs-out" id="' + e(outId) + '">' + e(Bf('点作品卡片「🔓 解锁查看」即按你设定的无偿/有偿积分执行本机演示记账；真实读者付费需后端账本，本版本未部署。', 'Tap "Unlock" on any work to run on-device demo bookkeeping at your chosen free/paid price; real reader payments need a backend ledger, not deployed here.')) + '</div>';
    var creator = '<div style="font-size:12px;font-weight:700;color:var(--pri,#4fd1ff);margin:10px 0 6px;">' + e(Bf('◈ 创作者：分成与依法提现预览', '◈ Creator: revenue share & lawful payout preview')) + '</div>' +
      '<div class="cs-row"><input class="cs-input" id="' + e(wdCny) + '" type="number" min="1" max="100000" value="100" aria-label="' + e(Bf('预览劳务报酬金额（元）', 'Preview gross remuneration (CNY)')) + '" style="flex:0 0 90px;">' +
      '<button type="button" class="cs-btn" data-act="withdraw">' + e(Bf('计算个税 + 提现申请预览', 'Tax calc + payout request preview')) + '</button></div>' +
      '<div style="font-size:10px;color:var(--muted,#8aa);margin-bottom:8px;">' + e(Bf('平台 10% / 创作者 90% · 合规就绪 ' + comp.met + '/' + comp.total + ' · 真实资金通道未启用；依法提现按劳务报酬累计预扣个税，当前仅公式预览，不打款。', 'Platform 10% / creator 90% · compliance ' + comp.met + '/' + comp.total + ' · payout rail disabled; lawful withholding formula preview only, no transfer.')) + '</div>';
    return head + note + '<div style="font-size:12px;font-weight:700;color:var(--pri,#4fd1ff);margin:10px 0 6px;">' + e(Bf('◈ 我的创作：无偿 / 有偿自己定', '◈ My works: you choose free or paid')) + '</div>' + reg + list + reader + creator;
  };

  /* ── 3. 模块联动图谱 + 浏览器可直接插入插件 ───────────────────────────── */
  var NODES = [
    { id: 'home', zh: '首页全景', en: 'Home map', act: "switchTab('home')" },
    { id: 'chat', zh: '对话入口', en: 'Chat entry', act: "switchTab('chat')" },
    { id: 'memory', zh: '记忆', en: 'Memory', act: "switchTab('memory')" },
    { id: 'knowledge', zh: '知识库', en: 'Knowledge', act: "switchTab('knowledge')" },
    { id: 'theater', zh: '记忆剧场', en: 'Theater', act: "switchTab('theater')" },
    { id: 'apps', zh: '一句话应用', en: 'Light apps', act: "switchTab('chat');ChatStudio.open('apps')" },
    { id: 'files', zh: '文档文件', en: 'Docs & files', act: "switchTab('chat');ChatStudio.open('files')" },
    { id: 'book', zh: '高清书/电影', en: 'HD book/film', act: "switchTab('chat');ChatStudio.open('book')" },
    { id: 'agent', zh: '5步模板/Agent', en: 'Plan/Agent', act: "switchTab('chat');ChatStudio.open('agent')" },
    { id: 'pricing', zh: '创作定价', en: 'Priced works', act: "switchTab('chat');ChatStudio.open('earn')" },
    { id: 'vault', zh: '资产保险箱', en: 'Vault', act: "switchTab('vault')" },
    { id: 'social', zh: '社交裂变', en: 'Social', act: "switchTab('social')" },
    { id: 'grid', zh: '算力网格', en: 'Compute grid', act: "switchTab('grid')" },
    { id: 'earn', zh: '收益结算', en: 'Settlement', act: "switchTab('theater')" },
    { id: 'govern', zh: '本机治理', en: 'Governance', act: "switchTab('govern')" }
  ];
  var LINKS = [
    { f: 'chat', t: 'apps', zh: '对话一句话 → 生成可运行单文件轻应用，可反复迭代', en: 'Chat one line → runnable light app, refine anytime' },
    { f: 'chat', t: 'files', zh: '对话生成可下载的 Markdown/HTML/JSON/CSV', en: 'Chat → downloadable Markdown/HTML/JSON/CSV' },
    { f: 'chat', t: 'book', zh: '对话成书/成片，1920×1080 分镜帧真生成', en: 'Chat → HD book/film with real 1920×1080 frames' },
    { f: 'chat', t: 'agent', zh: '一句话生成可复用 5 步连接器执行计划模板', en: 'Chat → reusable 5-step connector plan templates' },
    { f: 'chat', t: 'pricing', zh: '对话产物登记为作品，自设无偿/有偿积分', en: 'Chat outputs registered as free/paid point works' },
    { f: 'memory', t: 'chat', zh: '本机记忆按相关性召回，透明展示参考片段', en: 'On-device memory recalled into chat, sources shown' },
    { f: 'knowledge', t: 'memory', zh: '知识条目沉淀进本机记忆，可检索可导出', en: 'Knowledge distilled into local memory' },
    { f: 'vault', t: 'memory', zh: '记忆可导出 AES-256-GCM 加密副本', en: 'Memory exportable as AES-256-GCM encrypted copy' },
    { f: 'grid', t: 'chat', zh: '算力节点由你自选，对话链路不经过本项目服务器', en: 'You choose compute nodes; chat does not route via our server' },
    { f: 'apps', t: 'theater', zh: '轻应用与剧场作品同存本机，入口互通', en: 'Light apps & theater works share local storage' },
    { f: 'book', t: 'theater', zh: '高清书/电影与剧场共用作品与章节，双向直达', en: 'HD book/film share works & scenes with Theater' },
    { f: 'agent', t: 'social', zh: '连接器目录指向官方授权；分享带推荐码可再裂变', en: 'Connector catalog links to official auth; shares carry referral codes' },
    { f: 'pricing', t: 'earn', zh: '解锁按平台 10% / 创作者 90% 记入结算演示账本', en: 'Unlock split 10% platform / 90% creator into demo ledger' },
    { f: 'social', t: 'earn', zh: '真实分享记录与裂变积分读数同源', en: 'Real share records and referral points share one source' },
    { f: 'govern', t: 'vault', zh: '本机数据主权、授权审计与一键内置凭证清单', en: 'On-device sovereignty, audit & built-in credential list' }
  ];
  var GRAPH_CSS = [
    '.agig-host{position:fixed;right:16px;bottom:16px;z-index:2147483000;font:12px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;color:#e8f3ff;}',
    '.agig-fab{border:1px solid #38bdf8;border-radius:999px;background:#0b1726;color:#7dd3fc;padding:9px 14px;font-weight:700;cursor:pointer;box-shadow:0 6px 22px rgba(0,0,0,.45);}',
    '.agig-fab:hover{background:#12263c;}',
    '.agig-panel{width:min(760px,calc(100vw - 24px));max-height:min(82vh,680px);overflow:auto;background:#0b1726;border:1px solid #1e3a5f;border-radius:14px;padding:14px;box-shadow:0 18px 60px rgba(0,0,0,.6);}',
    '.agig-panel[hidden]{display:none;}',
    '.agig-hd{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;font-size:13px;font-weight:700;}',
    '.agig-hd button{background:transparent;border:1px solid #1e3a5f;color:#e8f3ff;border-radius:8px;padding:4px 9px;cursor:pointer;}',
    '.agig-svg{width:100%;height:auto;display:block;background:#07101c;border-radius:10px;border:1px solid #16304d;}',
    '.agig-svg .ln{fill:none;stroke:#2b5c85;stroke-width:1.5;cursor:pointer;}',
    '.agig-svg .ln:hover,.agig-svg .ln.active{stroke:#38bdf8;stroke-width:2.6;}',
    '.agig-svg .nd rect{fill:#10263e;stroke:#38bdf8;stroke-width:1;rx:8;}',
    '.agig-svg .nd text{fill:#e8f3ff;font-size:11px;font-weight:600;}',
    '.agig-detail{margin-top:8px;padding:8px 10px;border-radius:8px;background:#10263e;font-size:12px;}',
    '.agig-note{margin-top:8px;font-size:11px;color:#8fb4d4;}',
    '.agig-cats{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px;}',
    '.agig-cats button{background:#10263e;border:1px solid #1e3a5f;color:#b7d8f5;border-radius:999px;font-size:10px;padding:3px 8px;cursor:pointer;}'
  ].join('');

  function ModuleGraph(opts) {
    opts = opts || {};
    this.B = opts.B || function (z, e) { return B(z, e, opts.bi); };
    this.esc = opts.esc || esc;
    this.nodes = opts.nodes || NODES;
    this.links = opts.links || LINKS;
    this.onNode = opts.onNode || null;
    this.active = -1;
  }
  ModuleGraph.prototype.coords = function (i) { return { x: 20 + (i % 5) * 145, y: 22 + Math.floor(i / 5) * 92 }; };
  ModuleGraph.prototype.center = function (id) {
    var i = this.nodes.findIndex(function (n) { return n.id === id; });
    var c = this.coords(i); return { x: c.x + 59, y: c.y + 18 };
  };
  ModuleGraph.prototype.svgHtml = function (hookPrefix, cls) {
    hookPrefix = hookPrefix || 'AgiComponents.injectGraph';
    cls = cls || 'agig-svg';
    var self = this, e = this.esc, Bf = this.B;
    var paths = this.links.map(function (l, i) {
      var a = self.center(l.f), b = self.center(l.t);
      var mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2 + (a.x === b.x ? 0 : (i % 2 ? 12 : -12));
      return '<path class="ln' + (self.active === i ? ' active' : '') + '" d="M' + a.x + ' ' + a.y + ' Q' + mx + ' ' + my + ' ' + b.x + ' ' + b.y + '" onclick="' + hookPrefix + '.showLink(' + i + ')"><title>' + e(Bf(l.zh, l.en)) + '</title></path>';
    }).join('');
    var nodes = this.nodes.map(function (n, i) {
      var c = self.coords(i);
      return '<g class="nd" role="button" tabindex="0" transform="translate(' + c.x + ',' + c.y + ')" onclick="' + hookPrefix + '.go(\'' + n.id + '\')" onkeydown="if(event.key===\'Enter\'||event.key===\' \'){event.preventDefault();' + hookPrefix + '.go(\'' + n.id + '\');}" aria-label="' + e(Bf('打开' + (Bf('中', 'x') === '中' ? n.zh : n.en), 'Open ' + n.en)) + '">' +
        '<rect width="118" height="36" rx="8"/><text x="59" y="22" text-anchor="middle">' + e(Bf(n.zh, n.en)) + '</text></g>';
    }).join('');
    return '<svg class="' + e(cls) + '" viewBox="0 0 720 290" role="group" aria-label="' + e(Bf('本机模块联动图谱', 'On-device module link map')) + '">' + paths + nodes + '</svg>';
  };
  ModuleGraph.prototype.showLink = function (i) {
    this.active = (i === this.active) ? -1 : i;
    return this.active;
  };
  ModuleGraph.prototype.go = function (id) {
    var n = this.nodes.find(function (x) { return x.id === id; });
    if (!n) return false;
    if (typeof this.onNode === 'function') { this.onNode(n); return true; }
    try { eval(n.act); } catch (e) {}
    return true;
  };
  ModuleGraph.prototype.installBlock = function () {
    var Bf = this.B, e = this.esc;
    var bm = bookmarklet();
    return '<div class="cs-browser-ext"><div style="font-size:12px;font-weight:700;color:var(--pri,#4fd1ff);margin:10px 0 6px;">' +
      e(Bf('◈ 浏览器插件：把模块联动图谱直接插到任意浏览器页面', '◈ Browser plugin: insert the module link map into any browser page')) + '</div>' +
      '<p class="cs-note">' + e(Bf('方式一（零安装，最省事）：把下面「📌 拖我到书签栏」链接拖到浏览器书签栏，任意网页点一下即插入图谱浮层；方式二（Chrome/Edge 扩展）：下载 MV3 插件包解压，在浏览器扩展页「加载已解压的扩展程序」。插件只读自身静态图谱，不读取当前网页表单、密码或正文，不联网上传。',
        'Option 1 (no install): drag the "Bookmarklet" link below to your bookmarks bar, then click it on any page to insert the graph overlay. Option 2 (Chrome/Edge MV3): download the extension zip, unpack it, and "Load unpacked" in the extensions page. The plugin only renders its own static graph — it never reads page forms, passwords, or content, and never uploads.')) + '</p>' +
      '<div class="cs-row"><a class="cs-btn" href="' + e(bm) + '" onclick="return false;" draggable="true" title="' + e(Bf('拖动到书签栏', 'Drag to bookmarks bar')) + '">' + e(Bf('📌 拖我到书签栏（书签插件）', '📌 Drag to bookmarks bar')) + '</a>' +
      '<button type="button" class="cs-btn" data-act="copy-bm" onclick="AgiComponents.extAction(\'copy-bm\')">' + e(Bf('⧉ 复制书签插件代码', '⧉ Copy bookmarklet')) + '</button>' +
      '<button type="button" class="cs-btn" data-act="inject-now" onclick="AgiComponents.extAction(\'inject-now\')">' + e(Bf('▶ 在当前页试插图谱', '▶ Insert graph here')) + '</button>' +
      '<a class="cs-btn" href="assets/agi-module-link-extension.zip" download>' + e(Bf('⬇ 下载 MV3 浏览器插件包', '⬇ Download MV3 extension')) + '</a></div>' +
      '<div class="cs-out" data-role="ext-out">' + e(Bf('诚实边界：图谱为本机模块联动可视化，不是训练中的神经网络，不宣称 GPU 训练/外部模型/服务端算力适配；跨站点仅静态展示图谱，不读取目标站点数据。',
        'Honest limits: the graph visualizes on-device module links — not a training neural network, no claim of GPU training / external models / server compute adaptation; on other sites it is static and never reads target-site data.')) + '</div></div>';
  };

  /* ── 可注入任意页面的独立浮层（书签插件 / 扩展 content script 共用） ──── */
  function injectGraph(doc, win) {
    doc = doc || document; win = win || window;
    var host = doc.getElementById('agig-host');
    var Bf = function (z, e) { return zhDefault() ? z : e; };
    var g = new ModuleGraph({ B: Bf });
    if (host) {
      var p = host.querySelector('.agig-panel');
      if (p) p.hidden = !p.hidden;
      return true;
    }
    host = doc.createElement('div'); host.id = 'agig-host'; host.className = 'agig-host';
    var style = doc.createElement('style'); style.textContent = GRAPH_CSS;
    var fab = doc.createElement('button'); fab.type = 'button'; fab.className = 'agig-fab';
    fab.textContent = '🕸 ' + Bf('模块联动图谱', 'Module link map');
    var panel = doc.createElement('div'); panel.className = 'agig-panel'; panel.hidden = true;
    function render() {
      var active = g.active;
      var detail = active >= 0 && g.links[active]
        ? g.esc(Bf(g.links[active].zh, g.links[active].en))
        : Bf('点任一节点查看链路，点任一连线看它在本机真实做了什么。', 'Tap a node or link to inspect real on-device flows.');
      panel.innerHTML = '<div class="agig-hd"><span>🕸 ' + Bf('AGI Engine · 模块联动图谱', 'AGI Engine · Module link map') + '</span><button type="button" data-x="close">' + Bf('收起', 'Close') + '</button></div>' +
        g.svgHtml('AgiComponents.injectGraph') +
        '<div class="agig-detail">' + detail + '</div>' +
        '<div class="agig-note">' + Bf('本机模块联动可视化 · 静态展示，不读取当前页面表单/密码/正文，不联网上传；不是训练中的神经网络，不宣称 GPU 训练或外部模型。', 'On-device module link map · static display, never reads page forms/passwords/content, never uploads; not a training neural network, no GPU training or external model claim.') + '</div>' +
        '<div class="agig-cats">' + g.links.map(function (l, i) { return '<button type="button" data-x="l" data-i="' + i + '">' + l.f + ' → ' + l.t + '</button>'; }).join('') + '</div>';
    }
    render();
    panel.addEventListener('click', function (ev) {
      var t = ev.target, x = t.getAttribute && t.getAttribute('data-x');
      if (x === 'close') { panel.hidden = true; }
      else if (x === 'l') { g.showLink(Number(t.getAttribute('data-i'))); render(); }
    });
    fab.addEventListener('click', function () { panel.hidden = !panel.hidden; });
    host.appendChild(style); host.appendChild(panel); host.appendChild(fab);
    (doc.body || doc.documentElement).appendChild(host);
    AgiComponents.injectGraph.showLink = function (i) { g.showLink(i); render(); };
    AgiComponents.injectGraph.go = function (id) { return g.go(id); };
    return true;
  }
  function bookmarklet() {
    var src = '(function(){if(window.AgiComponents&&AgiComponents.injectGraph){AgiComponents.injectGraph();return;}var s=document.createElement("script");s.src="' +
      (typeof location !== 'undefined' ? location.origin : '') + '/assets/agi-components.js";s.onload=function(){window.AgiComponents.injectGraph();};document.head.appendChild(s);})();';
    return 'javascript:' + encodeURIComponent(src);
  }

  /* ── Web Components（Light DOM，沿用 cs-* 类名，便于任意宿主套用样式） ── */
  function mountComponent(el) {
    if (el.__agiMounted) return;
    el.__agiMounted = true;
    var tag = el.tagName.toLowerCase();
    var bi = el.getAttribute('lang') === 'en' ? function (z, e) { return e; } : null;
    var ids = {};
    try { ids = JSON.parse(el.getAttribute('ids') || '{}'); } catch (e) {}
    if (tag === 'agi-plan-templates') {
      var pt = new PlanTemplates({ bi: bi, storageKey: el.getAttribute('storage-key') || undefined });
      pt.render = function () { el.innerHTML = pt.panelHtml(ids); };
      pt.render();
      el.addEventListener('click', function (ev) {
        var b = ev.target.closest('[data-act]'); if (!b || !el.contains(b)) return;
        var act = b.getAttribute('data-act'), id = b.getAttribute('data-id'), r;
        if (act === 'save') {
          var n = el.querySelector('#' + (ids.name || 'agiTplName'));
          var inp = document.getElementById('csAgentInput') || el.querySelector('[data-role="line"]');
          r = pt.save(n ? n.value : '', inp ? inp.value : '');
          if (r.ok && n) n.value = '';
          emit(el, 'agi-template-save', r);
        } else if (act === 'apply') { r = pt.apply(id); emit(el, 'agi-template-apply', r); }
        else if (act === 'remove') { r = pt.remove(id); emit(el, 'agi-template-remove', r); }
        else if (act === 'export') { r = pt.exportJSON(); emit(el, 'agi-template-export', r); return; }
        else if (act === 'import') { var f = el.querySelector('[data-act="file"]'); if (f) f.click(); return; }
        if (r && r.msg) emit(el, 'agi-status', r.msg);
        pt.render();
      });
      el.addEventListener('change', function (ev) {
        var f = ev.target; if (!f || f.getAttribute('data-act') !== 'file' || !f.files || !f.files[0]) return;
        var rd = new FileReader();
        rd.onload = function () { var r = pt.importJSON(String(rd.result || '')); emit(el, 'agi-status', r.msg); pt.render(); };
        rd.readAsText(f.files[0]);
      });
      el.api = pt;
    } else if (tag === 'agi-pricing-subscribe') {
      var ps = new PricingSubscribe({ bi: bi,
        priceKey: el.getAttribute('price-key') || undefined,
        accessKey: el.getAttribute('access-key') || undefined,
        balance: function () { return Number(el.getAttribute('balance') || 0); } });
      var getItems = function () {
        try { return JSON.parse(el.getAttribute('items') || '[]'); } catch (e) { return []; }
      };
      ps.render = function () { el.innerHTML = ps.panelHtml(getItems(), ids); };
      ps.render();
      el.addEventListener('click', function (ev) {
        var b = ev.target.closest('[data-act]'); if (!b || !el.contains(b)) return;
        var act = b.getAttribute('data-act'), id = b.getAttribute('data-id'), card, inp, r;
        var out = el.querySelector('[id="' + (ids.out || 'agiWorkOut') + '"]');
        if (act === 'reg-free' || act === 'reg-paid') {
          var t = el.querySelector('#' + (ids.docTitle || 'agiDocTitle'));
          var p = el.querySelector('#' + (ids.docPrice || 'agiDocPrice'));
          emit(el, 'agi-work-register', { title: t ? t.value : '', mode: act === 'reg-paid' ? 'paid' : 'free', price: p ? p.value : 10 });
          return;
        }
        if (act === 'price-paid' || act === 'price-free') {
          card = el.querySelector('.cs-work-card[data-work="' + id + '"]');
          inp = card ? card.querySelector('input[type=number]') : null;
          r = ps.setPrice(id, act === 'price-paid' ? 'paid' : 'free', inp ? inp.value : 10);
        } else if (act === 'unlock') {
          r = ps.unlock(id, getItems()); emit(el, 'agi-work-unlock', r);
        } else if (act === 'topup') {
          var tc = el.querySelector('#' + (ids.topCny || 'agiTopCny'));
          r = ps.topUp(tc ? tc.value : 10);
        } else if (act === 'withdraw') {
          var wc = el.querySelector('#' + (ids.wdCny || 'agiWdCny'));
          r = ps.withdrawPreview(wc ? wc.value : 100, 1);
        }
        if (r && r.msg) { if (out) out.textContent = r.msg; emit(el, 'agi-status', r.msg); }
        ps.render();
      });
      el.api = ps;
    } else if (tag === 'agi-module-graph') {
      var mg = new ModuleGraph({ bi: bi, onNode: function (n) { emit(el, 'agi-node-open', n); } });
      mg.render = function () {
        var active = mg.active;
        var detail = active >= 0 && mg.links[active]
          ? mg.esc(mg.B(mg.links[active].zh, mg.links[active].en))
          : mg.esc(mg.B('点任一节点直达模块，点任一连线查看这条链路在本机真实做了什么。', 'Tap a node to jump in, or tap a link to see what it really does on this device.'));
        el.innerHTML = '<div class="cs-stats">' + mg.esc(mg.B('模块 ', 'Modules ')) + '<b>' + mg.nodes.length + '</b>' +
          mg.esc(mg.B(' · 真实链路 ', ' · real links ')) + '<b>' + mg.links.length + '</b></div>' +
          mg.svgHtml('AgiComponents.mountGraph') + '<div class="cs-link-detail">' + detail + '</div>' +
          '<div class="cs-cat-row">' + mg.links.map(function (l, i) {
            return '<button type="button" class="cs-cat" data-i="' + i + '">' + l.f + ' → ' + l.t + '</button>';
          }).join('') + '</div>' + mg.installBlock();
      };
      mg.render();
      el.addEventListener('click', function (ev) {
        var b = ev.target.closest('[data-i],[data-act]'); if (!b || !el.contains(b)) return;
        if (b.hasAttribute('data-i')) { mg.showLink(Number(b.getAttribute('data-i'))); mg.render(); return; }
        var act = b.getAttribute('data-act'), out = el.querySelector('[data-role="ext-out"]');
        if (act === 'copy-bm') {
          var bm = bookmarklet();
          try {
            if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(bm).catch(function () {});
            if (out) out.textContent = mg.B('已复制书签插件代码：新建书签，把这段贴进「网址」即可拖用。', 'Bookmarklet copied: create a bookmark and paste this into its URL.');
          } catch (e) {}
        } else if (act === 'inject-now') {
          injectGraph();
          if (out) out.textContent = mg.B('已在当前页右下角插入模块联动图谱浮层，点「🕸 模块联动图谱」展开。', 'Graph overlay inserted at bottom-right; click "Module link map" to expand.');
        }
      });
      el.api = mg;
    }
  }
  function mountAll(doc) {
    (doc || document).querySelectorAll('agi-plan-templates, agi-pricing-subscribe, agi-module-graph').forEach(mountComponent);
  }
  var AgiComponents_mountGraph = {
    showLink: function (i) {
      var el = document.querySelector('agi-module-graph');
      if (el && el.api) { el.api.showLink(i); el.api.render(); }
    },
    go: function (id) {
      var el = document.querySelector('agi-module-graph');
      if (el && el.api) return el.api.go(id);
      return false;
    }
  };

  function extAction(act) {
    var out = document.querySelector('[data-role="ext-out"]');
    if (act === 'copy-bm') {
      var bm = bookmarklet();
      try { if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(bm).catch(function () {}); } catch (e) {}
      if (out) out.textContent = B('已复制书签插件代码：新建书签，把这段贴进「网址」即可拖用。', 'Bookmarklet copied: create a bookmark and paste this into its URL.');
    } else if (act === 'inject-now') {
      injectGraph();
      if (out) out.textContent = B('已在当前页右下角插入模块联动图谱浮层，点「🕸 模块联动图谱」展开。', 'Graph overlay inserted at bottom-right; click "Module link map" to expand.');
    }
    return true;
  }
  var AgiComponents = {
    SIG: SIG,
    PlanTemplates: PlanTemplates,
    PricingSubscribe: PricingSubscribe,
    ModuleGraph: ModuleGraph,
    NODES: NODES,
    LINKS: LINKS,
    mount: mountComponent,
    mountAll: mountAll,
    injectGraph: injectGraph,
    extAction: extAction,
    bookmarklet: bookmarklet,
    mountGraph: AgiComponents_mountGraph,
    B: B,
    esc: esc
  };
  root.AgiComponents = AgiComponents;
  if (typeof customElements !== 'undefined') {
    ['agi-plan-templates', 'agi-pricing-subscribe', 'agi-module-graph'].forEach(function (tag) {
      if (!customElements.get(tag)) customElements.define(tag, class extends HTMLElement { connectedCallback() { mountComponent(this); } });
    });
  }
  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { mountAll(document); });
    else mountAll(document);
  }
})(typeof window !== 'undefined' ? window : globalThis);

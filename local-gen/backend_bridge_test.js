/**
 * 本机后台桥接 逻辑测试（Node）
 * 用法：node backend_bridge_test.js
 * 验证：端点白名单→探测在线/离线→ask/understand→超时回退→last-good缓存→诚实边界
 */
const fs = require('fs');
const path = require('path');
const B = require('./backend_bridge.js');

function memStore() {
  const m = {};
  return { getItem: k => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = v; } };
}
// 注入 fetch：按 URL 返回应答
function fakeFetch(routes) {
  return (url) => {
    for (const key of Object.keys(routes)) {
      if (url.indexOf(key) >= 0) {
        const r = routes[key];
        if (r instanceof Error) return Promise.reject(r);
        return Promise.resolve({ ok: r.ok !== false, status: r.status || 200,
                                 json: () => Promise.resolve(r.body) });
      }
    }
    return Promise.reject(new Error('unmatched:' + url));
  };
}

const results = [];
function check(name, cond, detail) { results.push({ name, pass: !!cond, detail: detail || '' }); }

// 1) 端点白名单
check('本机 http 通过', B.safeEndpoint('http://127.0.0.1:8710') === 'http://127.0.0.1:8710');
check('localhost 通过', B.safeEndpoint('http://localhost:8710/') === 'http://localhost:8710');
check('外部域名拒绝', B.safeEndpoint('http://evil.com') === null);
check('https 拒绝', B.safeEndpoint('https://127.0.0.1:8710') === null);
check('userinfo 拒绝', B.safeEndpoint('http://a@127.0.0.1:8710') === null);
check('空白拒绝', B.safeEndpoint('') === null);

(async () => {
  // 2) 探测在线
  const fetchOk = fakeFetch({
    '/api/health': { ok: true, body: { ok: true, status: 'ok', version: 'v235', capabilities: ['ask','understand'] } },
    '/api/ask': { ok: true, body: { query: 'x', route: 'rag', answer: '答案A', found: true, honesty: '溯源' } },
    '/api/understand': { ok: true, body: { query: '猫', channels: {} } },
  });
  const store = memStore();
  const br = B.BackendBridge({ fetch: fetchOk, bases: ['http://127.0.0.1:8710'], storage: store });
  const pr = await br.probe();
  check('探测在线', pr.ok && pr.status === 'online' && pr.base === 'http://127.0.0.1:8710', JSON.stringify(pr));
  check('能力列表读取', pr.capabilities.indexOf('ask') >= 0, JSON.stringify(pr.capabilities));
  check('last-good 缓存', !!store.getItem(B.LS_KEY), store.getItem(B.LS_KEY) || '');

  // 3) ask
  const ask = await br.ask('什么是重力');
  check('ask 成功', ask.ok && ask.answer === '答案A' && ask.source === 'backend', JSON.stringify(ask));
  check('ask 带溯源/honesty', ask.route === 'rag' && ask.honesty === '溯源');

  // 4) understand
  const und = await br.understand('猫');
  check('understand 成功', und.ok && und.data && und.data.channels, JSON.stringify(und).slice(0,120));

  // 5) 探测离线（全部失败）
  const fetchFail = () => Promise.reject(new Error('ECONNREFUSED'));
  const br2 = B.BackendBridge({ fetch: fetchFail, bases: ['http://127.0.0.1:8710'] });
  const pr2 = await br2.probe();
  check('探测离线', !pr2.ok && pr2.status === 'offline', JSON.stringify(pr2));
  const ask2 = await br2.ask('x');
  check('后台不可用回退', !ask2.ok && /回退/.test(ask2.note || ''), JSON.stringify(ask2));

  // 6) 超时回退（fetch 永挂）
  const fetchHang = () => new Promise(() => {});
  const br3 = B.BackendBridge({ fetch: fetchHang, bases: ['http://127.0.0.1:8710'], timeout: 50 });
  const t0 = Date.now();
  const pr3 = await br3.probe();
  check('超时触发', !pr3.ok && (Date.now() - t0) < 2000, JSON.stringify({ok:pr3.ok,ms:Date.now()-t0}));

  // 7) 无 fetch
  const br4 = B.BackendBridge({ fetch: null, bases: ['http://127.0.0.1:8710'] });
  const ask4 = await br4.ask('x');
  check('无 fetch 安全失败', !ask4.ok, JSON.stringify(ask4));

  // 8) 审计
  const au = br.audit();
  check('本地回环断言', au.localOnly === true, JSON.stringify({localOnly:au.localOnly}));
  check('非公网诚实标注', /非公网/.test(au.note));

  const passed = results.filter(r => r.pass).length;
  const out = {
    module: 'backend_bridge', version: B.VERSION,
    passed, total: results.length, rate: +(passed / results.length).toFixed(4),
    results,
    honesty: [
      '只连本机回环地址，绝不把用户私有数据发往外部；端点永不写导出包。',
      '后台是本机 Python 进程里的只读理解能力，非公网服务、非外部模型。',
      '探测在线不等于能力可用；失败回退本体大脑，不谎称后台已接通。',
    ],
    boundary_and_handling: [
      { defect: '后台进程未启动时探测离线、能力不可用', handling: 'call/ask 失败返回 ok=false 并标"已回退本地"，前端回退本体大脑，不中断主流程。' },
      { defect: '单次请求可能挂起', handling: '带 AbortController 超时（默认3.5s），超时即视为不可用并尝试下一端点/回退。' },
    ],
  };
  const outPath = path.join(__dirname, 'output/eval/backend_bridge_report.json');
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 2));
  process.exit(passed === results.length ? 0 : 1);
})();

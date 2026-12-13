/* AGI Engine — Service Worker
 * 策略：应用壳 network-first（保证更新即时，避免历史"锁在旧版"），
 *        静态资源 stale-while-revalidate；离线时回退缓存，无缓存回退 index/app。
 * 版本：CACHE 版本号递增即触发 activate 清理旧缓存（见 app.html 注册的 reg.update()）。
 * 语言包：官网 60 语种改为按需加载（i18n/<code>.js，首屏仅内联 zh-CN/en）；这些同源 .js
 *         走下方 stale-while-revalidate，用户访问过的语言自动缓存、离线可复用，未访问的不下载。
 * 隐私：绝不缓存对话 API 响应、绝不缓存带 Key 的请求；只缓存同源 GET 静态资源。
 */
const CACHE = 'agi-engine-v52';
const SHELL = [
  './', './index.html', './app.html', './verify.html', './manifest.webmanifest',
  './faq.html', './pricing.html', './privacy.html', './terms.html',
  './refund.html', './transparency.html', './killcriteria.html', './promo.html',
  './assets/logo.svg', './assets/icon-192.png', './assets/icon-512.png',
  './assets/icon-maskable-192.png', './assets/icon-maskable-512.png',
  './assets/apple-touch-icon-180.png'
  // 启动画面首屏用不到（仅 iOS 安装后由系统读取），按需 stale-while-revalidate 缓存，不进 SHELL 以免拖慢安装
];

self.addEventListener('install', function (e) {
  self.skipWaiting();
  e.waitUntil(
    caches.open(CACHE).then(function (c) {
      return Promise.all(SHELL.map(function (u) {
        return c.add(new Request(u, { cache: 'reload' })).catch(function () {});
      }));
    })
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k !== CACHE; })
        .map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function (e) {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // 跨域（模型/统计）一律不碰
  // 不缓存任何 API / 带鉴权 / 非静态路径
  if (/\/api\/|\/chat\/|Authorization|key=/i.test(req.url)) return;

  // 导航与 HTML：network-first
  if (req.mode === 'navigate' || /\.html?$/.test(url.pathname) || url.pathname.endsWith('/')) {
    e.respondWith(
      fetch(req).then(function (res) {
        if (res && res.ok) { const cp = res.clone(); caches.open(CACHE).then(function (c) { c.put(req, cp); }); }
        return res;
      }).catch(function () {
        return caches.match(req).then(function (hit) { return hit || caches.match('./app.html'); });
      })
    );
    return;
  }

  // 静态资源：stale-while-revalidate
  e.respondWith(
    caches.match(req).then(function (hit) {
      const net = fetch(req).then(function (res) {
        if (res && res.ok) { const cp = res.clone(); caches.open(CACHE).then(function (c) { c.put(req, cp); }); }
        return res;
      }).catch(function () { return hit; });
      return hit || net;
    })
  );
});

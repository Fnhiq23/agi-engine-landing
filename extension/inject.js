/* AGI Engine 模块联动图谱插件 · 页面注入入口（只读自身静态图谱） */
(function () {
  'use strict';
  try {
    if (window.AgiComponents && typeof window.AgiComponents.injectGraph === 'function') {
      window.AgiComponents.injectGraph();
    }
  } catch (e) {}
})();

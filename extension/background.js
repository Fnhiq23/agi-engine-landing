/* AGI Engine 模块联动图谱插件 · service worker（无任何网络请求、无数据收集） */
(function () {
  'use strict';
  chrome.runtime.onInstalled.addListener(function () {
    chrome.action.setBadgeText({ text: '15' });
    chrome.action.setBadgeBackgroundColor({ color: '#38bdf8' });
  });
})();

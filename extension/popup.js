/* AGI Engine 模块联动图谱插件 · popup 控制端（最小权限：activeTab + scripting） */
(function () {
  'use strict';
  var msg = document.getElementById('msg');
  var btn = document.getElementById('doInsert');
  function say(t) { if (msg) msg.textContent = t; }
  btn.addEventListener('click', function () {
    if (!chrome || !chrome.tabs || !chrome.scripting) { say('当前浏览器不支持扩展脚本注入。'); return; }
    chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
      var tab = tabs && tabs[0];
      if (!tab || !tab.id) { say('未找到当前标签页。'); return; }
      chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ['agi-components.js', 'inject.js'] }, function () {
        if (chrome.runtime.lastError) { say('注入失败：' + chrome.runtime.lastError.message); return; }
        say('已插入图谱浮层；点右下角「🕸 模块联动图谱」展开。');
      });
    });
  });
})();

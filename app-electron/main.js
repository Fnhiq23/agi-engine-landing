/* AGI Engine — Electron 桌面壳
 * 职责：把本机优先的单文件应用（app.html）包装为可安装的桌面 APP。
 * 纪律（宪法第一条）：壳层零端点、零遥测、零网络注入；所有联网行为由 app.html 内部用户主动触发的算力节点承担，
 *   壳层不新增任何外部请求、不读取/上传用户数据、不暴露任何算力来源。
 * 离线：加载本地 app.html，sw.js 在 http(s) 下由应用自身注册；file:// 下应用走本地文件直读，同样可用。
 */
const { app, BrowserWindow, Menu, shell, dialog } = require('electron');
const path = require('path');
const fs = require('fs');

// 宪法第一条 / 第三条：壳层最小化运行时后台网络。
// Chromium 默认会做组件更新、变体/同步探测（redirector.gvt1.com 等），
// 虽非业务请求，但与「壳层零端点」话术存在张力，故显式关闭，做到名副其实。
app.commandLine.appendSwitch('disable-background-networking');
app.commandLine.appendSwitch('disable-component-update');
app.commandLine.appendSwitch('disable-default-apps');
app.commandLine.appendSwitch('disable-sync');
app.commandLine.appendSwitch('disable-features', 'Translate,MediaRouter,OptimizationHints');

const APP_TITLE = 'AGI Engine — 本地优先 AI 记忆助手';
let mainWindow = null;

function resolveIndex() {
  // 打包后 app.html 位于 resources/app/app-electron/../app.html；开发时位于上一目录
  const candidates = [
    path.join(__dirname, '..', 'app.html'),
    path.join(process.resourcesPath || '', 'app', 'app.html'),
    path.join(__dirname, 'app.html')
  ];
  for (const p of candidates) { try { if (fs.existsSync(p)) return p; } catch (e) {} }
  return candidates[0];
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280, height: 860, minWidth: 420, minHeight: 560,
    title: APP_TITLE,
    backgroundColor: '#06060C',
    webPreferences: {
      nodeIntegration: false,      // 禁用 Node 注入（安全）
      contextIsolation: true,
      sandbox: false,              // 本机文件读取需要（app.html 全本地逻辑）
      webSecurity: true,
      allowRunningInsecureContent: false
    },
    icon: [path.join(__dirname, 'assets', 'icon-512.png'), path.join(__dirname, '..', 'assets', 'icon-512.png')].find(function (p) { try { return fs.existsSync(p); } catch (e) { return false; } }) || undefined
  });

  mainWindow.loadFile(resolveIndex()).catch(function (e) {
    dialog.showErrorBox('加载失败', String(e && e.message || e));
  });

  // 外部链接用系统浏览器打开，不在应用内跳转（最小权限）
  mainWindow.webContents.setWindowOpenHandler(function (details) {
    if (/^https?:\/\//i.test(details.url)) { shell.openExternal(details.url); }
    return { action: 'deny' };
  });

  // 精简菜单：去掉可能触发导航到外部的项
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: 'AGI Engine', submenu: [
      { role: 'quit', label: '退出' }
    ]},
    { label: '编辑', submenu: [
      { role: 'undo', label: '撤销' }, { role: 'redo', label: '重做' },
      { type: 'separator' }, { role: 'copy', label: '复制' }, { role: 'paste', label: '粘贴' },
      { role: 'selectAll', label: '全选' }
    ]},
    { label: '视图', submenu: [
      { role: 'reload', label: '重新加载' },
      { role: 'togglefullscreen', label: '全屏' },
      { role: 'zoomIn', label: '放大' }, { role: 'zoomOut', label: '缩小' }
    ]}
  ]));

  mainWindow.on('closed', function () { mainWindow = null; });
}

app.whenReady().then(createWindow);
app.on('window-all-closed', function () { if (process.platform !== 'darwin') app.quit(); });
app.on('activate', function () { if (mainWindow === null) createWindow(); });

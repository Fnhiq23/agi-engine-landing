import { parentPort, workerData } from 'node:worker_threads';
import { setStateEncKey } from './lib/store.mjs';

// v5.27：worker 启动即设置状态文件加密密钥（由宿主按 dataDir 解析并传入）
if (workerData.stateEncKey) {
  try { setStateEncKey(workerData.stateEncKey); } catch (e) {}
}

const mod = await import(workerData.moduleUrl);
parentPort.postMessage({ type: 'ready', name: workerData.name });

parentPort.on('message', async (msg) => {
  const id = msg && msg.id;
  try {
    const result = await mod.handle({
      action: msg.action,
      body: msg.body || {},
      query: msg.query || {},
      dataPath: workerData.dataPath,
      rootDir: workerData.rootDir,
    });
    parentPort.postMessage({ id, ok: true, result });
  } catch (e) {
    parentPort.postMessage({ id, ok: false, error: (e && e.message) || 'service_error' });
  }
});

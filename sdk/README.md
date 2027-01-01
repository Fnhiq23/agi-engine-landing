# MEM/1.0 参考 SDK

零第三方依赖、单文件、可直接对照阅读的实现，用于验证第三方对规范的理解。

- [`node/agi-memory.mjs`](node/agi-memory.mjs)（Node.js ≥ 18）：`verifyPack` / `canonicalJson` / `merkleRoot` / `lwwMerge` / `signAdminRequest` / `MemClient`
- 自检：`node sdk/node/agi-memory.mjs --selftest`

```js
import { MemClient, verifyPack, signAdminRequest } from './sdk/node/agi-memory.mjs';

const c = new MemClient({ base: 'http://127.0.0.1:3000' });
await c.remember({ content: '用户偏好浅烘的首冲咖啡', tags: ['咖啡'], category: 'preference' });
const pack = await c.exportPack();
console.log(verifyPack(pack));                       // { ok: true, root, counts }

// 管理面：不要把令牌放进 URL；生产建议 Ed25519 签名
const headers = signAdminRequest({
  method: 'POST', pathname: '/api/cp/admin/session', body: { label: 'job' },
  keyId: 'ops-1', privateKeyPem: process.env.AGI_ADMIN_KEY_PEM,
});
await c.call('POST', '/api/cp/admin/session', { label: 'job' }, headers);
```

边界说明：SDK 不做本地持久化、不做口令派生（加密/解密由端侧核心或应用完成），也不替你保管私钥。

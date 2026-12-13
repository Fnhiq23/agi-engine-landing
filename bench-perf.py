import asyncio, os, json
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")

BENCH = r"""
() => {
  const out = {};
  const now = () => (typeof performance!=='undefined' && performance.now) ? performance.now() : Date.now();
  const bench = (name, fn, reps) => {
    reps = reps || 20;
    try { fn(); } catch(e) { out[name] = 'ERR:'+(e&&e.message||e); return; }
    const t0 = now();
    for (let i=0;i<reps;i++) { try { fn(); } catch(e) { out[name]='ERR:'+(e&&e.message||e); return; } }
    const dt = now()-t0;
    out[name] = { totalMs: +dt.toFixed(2), perCallMs: +(dt/reps).toFixed(4), reps };
  };

  // === 大规模记忆检索 ===
  const NM = 5000;
  const corpus = [];
  for (let i=0;i<NM;i++) {
    corpus.push({ id:'m'+i, content:'第'+i+'条：线性代数 矩阵分解 注意力机制 向量检索 正则化 dropout 梯度下降 卷积网络',
      tags:['学习','技术'+(i%5)], time:new Date(1700000000000+i*86400000).toISOString(), category:'note', deleted:false });
  }
  GAME.memories = corpus.slice();
  bench('rankMemories_5000', () => rankRelevantMemories('注意力机制 向量检索 正则化 梯度', GAME.memories, 8), 20);

  // === HyperPool 超图 recallGraph（超边星展开 O(n²) 热点）===
  if (typeof HyperPool!=='undefined' && HyperPool.load && HyperPool.persist) {
    try {
      const p = HyperPool.load();
      const NF = 1500;
      const functions = {};
      const ids = [];
      for (let i=0;i<NF;i++) {
        const id='h'+i; ids.push(id);
        functions[id] = { id, kind:'fact', body:'知识点 '+(i%9)+' 注意力 向量 正则化 梯度下降 卷积 记忆', ts:Date.now()-i*1000 };
      }
      // 造 30 条超边，每条含 40 节点 → 星展开 30*40²/2 ≈ 24000 边
      const edges=[];
      for (let e=0;e<30;e++) {
        const nodes=[]; for(let k=0;k<40;k++) nodes.push('h'+((e*40+k)%NF));
        edges.push({ nodes, w:1 });
      }
      // 直接替换内存池（load 会优先返回 pool），persist 不接受参数
      HyperPool.pool = { ...p, functions, edges, v: (p.v||1) };
      bench('recallGraph_1500nodes_30edges', () => HyperPool.recallGraph('注意力 向量 正则化', 8), 15);
      bench('recall_1500', () => HyperPool.recall('注意力 向量 正则化', 8), 30);
    } catch(e) { out.hyperpool='ERR:'+(e&&e.message||e); }
  }

  // === CognitionBase.math._linreg（1000点）===
  if (typeof CognitionBase!=='undefined' && CognitionBase.math && CognitionBase.math._linreg) {
    const xs=[],ys=[]; for(let i=0;i<1000;i++){xs.push(i);ys.push(2*i+3+Math.sin(i));}
    bench('linreg_1000', () => CognitionBase.math._linreg(xs,ys), 50);
  }

  // === buildPersonalContext 全链路（在 5000 记忆下）===
  bench('buildPersonalContext', () => buildPersonalContext('注意力机制和向量检索怎么结合', {lang:'zh'}), 15);

  // === saveGame 序列化 ===
  bench('stringifyGAME_5000', () => JSON.stringify(GAME), 20);

  return out;
}
"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await (await b.new_context()).new_page()
        errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000)
        await pg.wait_for_timeout(500)
        r = await pg.evaluate(BENCH)
        print("pageerrors:", len(errs), errs[:2])
        print(json.dumps(r, ensure_ascii=False, indent=2))
        await b.close()

asyncio.run(main())

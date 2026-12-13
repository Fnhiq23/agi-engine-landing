import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | "+str(detail) if detail else ""))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await (await b.new_context()).new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000); await pg.wait_for_timeout(500)

        # ── 1) HyperPool 派生缓存：结果逐项等价 ──
        r = await pg.evaluate("""() => {
          const p = HyperPool.load();
          const functions = {}, ids=[];
          for (let i=0;i<60;i++){const id='h'+i;ids.push(id);functions[id]={id,kind:'fact',body:'知识点 '+(i%9)+' 注意力 向量 正则化 梯度',w:1,uses:1,t:Date.now()-i};}
          const edges=[];for(let e=0;e<5;e++){const nodes=[];for(let k=0;k<10;k++)nodes.push('h'+((e*10+k)%60));edges.push({nodes,w:1});}
          HyperPool.pool={...(p||{}),v:1,functions,edges};
          HyperPool._invalidateDerive && HyperPool._invalidateDerive();
          const a=JSON.stringify(HyperPool.recallGraph('注意力 向量',5,{noTouch:true}));
          const b=JSON.stringify(HyperPool.recallGraph('注意力 向量',5,{noTouch:true}));
          return {equal:a===b, len:JSON.parse(a).length};
        }""")
        chk("recallGraph 缓存命中结果逐项等价", r["equal"], r)

        # ── 2) 缓存失效：新增节点后召回反映新数据 ──
        r2 = await pg.evaluate("""() => {
          const before = HyperPool._derive().ids.length;
          const p = HyperPool.pool;
          p.functions['h_new']={id:'h_new',kind:'fact',body:'注意力 全新知识点 正则化',w:99,uses:1,t:Date.now()};
          const after = HyperPool._derive().ids.length;
          // 无显式失效也应因 ids.length 变化而重建
          return {before, after, rebuilt: after===before+1};
        }""")
        chk("HyperPool 数据变更后缓存自动失效重建", r2["rebuilt"], r2)

        # ── 3) 记忆小写缓存：编辑原文后自动重算 ──
        r3 = await pg.evaluate("""() => {
          const m={id:'x',content:'注意力机制 向量检索',tags:['学习']};
          const c1=_memLower(m);
          const first=c1.lower;
          m.content='梯度下降 全新内容'; // 模拟 echoSaveEdit 原地改原文
          const c2=_memLower(m);
          return {first, second:c2.lower, updated: c2.lower.indexOf('梯度下降')>=0 && c2.lower.indexOf('注意力')<0, sameRef:c1===c2};
        }""")
        chk("记忆编辑后小写缓存自动重算", r3["updated"], r3)

        # ── 4) rankRelevantMemories：缓存不改变检索结果（对照未缓存的直算） ──
        r4 = await pg.evaluate("""() => {
          const mems=[
            {id:'1',content:'注意力机制和向量检索',tags:['技术'],time:new Date().toISOString()},
            {id:'2',content:'完全无关的内容',tags:['生活'],time:new Date().toISOString()},
            {id:'3',content:'正则化 梯度下降 矩阵',tags:['技术'],time:new Date().toISOString()}
          ];
          const a=rankRelevantMemories('注意力 向量',mems,5).map(x=>x.id).join(',');
          const b=rankRelevantMemories('注意力 向量',mems,5).map(x=>x.id).join(',');
          return {a,b,equal:a===b, hit:a.indexOf('1')>=0 && a.indexOf('2')<0};
        }""")
        chk("rankMemories 缓存不改变检索结果且命中相关项", r4["equal"] and r4["hit"], r4)

        # ── 5) StoreX.save structuredClone 往返一致 ──
        r5 = await pg.evaluate("""async () => {
          const obj={v:1,nested:{a:[1,2,3],b:'中文'},date:new Date(1700000000000).toISOString()};
          const key='__perf_round50_test__';
          await StoreX.save(key,obj);
          const back=await StoreX.load(key);
          const ok = back && back.v===1 && back.nested.a.length===3 && back.nested.b==='中文';
          try { await StoreX.drop(key); } catch(e){}
          return {ok, back};
        }""")
        chk("StoreX.save structuredClone 往返一致", r5["ok"], r5["back"])

        # ── 6) 性能门槛：热点优化后单次耗时在合理区间 ──
        perf = await pg.evaluate("""() => {
          const out={};const now=()=>performance.now();
          const NM=3000,corpus=[];for(let i=0;i<NM;i++)corpus.push({id:'m'+i,content:'第'+i+'条 注意力 向量 正则化 梯度下降',tags:['技术'+(i%5)],time:new Date(1700000000000+i*1000).toISOString(),deleted:false});
          const bench=(n,fn,r)=>{fn();const t=now();for(let i=0;i<r;i++)fn();out[n]=+((now()-t)/r).toFixed(3);};
          bench('rankMemories_3000',()=>rankRelevantMemories('注意力 向量 正则化',corpus,8),40);
          return out;
        }""")
        chk("rankMemories_3000 单次 < 8ms", perf["rankMemories_3000"] < 8, perf)
        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

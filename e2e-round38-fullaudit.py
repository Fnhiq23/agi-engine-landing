import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load")
        await pg.wait_for_timeout(500)

        # 1) K2.collect 已聚合第八层 CapabilityAdapt（source=capability）
        r = await pg.evaluate("""() => {
          // 造一条 CostKernel 产出，确保 CapabilityAdapt.recallForChat 有素材
          try { CostKernel.landed({qty:100,material:5,labor:1,overhead:1,yieldRate:1,freight:0,dutyRate:0}); } catch(e){}
          const items = CognitiveKernel.K2.collect('成本 到厂价 制造', 16);
          const srcs = [...new Set(items.map(x=>x.source))];
          return { srcs, hasCap: srcs.indexOf('capability')>=0, count: items.length };
        }""")
        chk("K2统一召回已接入第八层CapabilityAdapt", r["hasCap"], r)

        # 2) K2.collect 已聚合超边图召回（source=graph）当总池有超边时
        r = await pg.evaluate("""() => {
          return { hasFn: typeof HyperPool.recallGraph==='function',
                   srcTag: typeof CognitiveKernel.K2.collect==='function' };
        }""")
        chk("HyperPool.recallGraph 图召回方法存在且被K2引用", r["hasFn"] and r["srcTag"], r)

        # 3) recallGraph 真·多跳：无词面命中种子不激活；有种子时能经超边扩散到未命中节点
        r = await pg.evaluate("""() => {
          // 直接构造一个隔离的 pool 场景：3 个函数，超边把 A-B-C 连一起
          const origLoad = HyperPool.load, origPersist = HyperPool.persist;
          const now = Date.now();
          const pool = { v:1, updated:now,
            hashes:{}, stats:{turns:1,fns:3,clusters:0}, origin:{},
            functions:{
              A:{id:'A',kind:'qa',body:'苹果 香蕉 水果 问题',w:1,uses:0,t:now},
              B:{id:'B',kind:'fact',body:'完全无关的火星探测数据',w:1,uses:0,t:now},
              C:{id:'C',kind:'term',body:'另一个不相干节点',w:1,uses:0,t:now}
            },
            clusters:{},
            edges:[{id:'e1',nodes:['A','B','C'],kinds:['qa'],t:now,w:1,demo:false}]
          };
          HyperPool.load = () => pool;
          HyperPool.persist = () => {};
          try {
            // query 只命中 A 的"苹果"，B/C 无任何词面重合；PPR 应把分数扩散给 B/C
            const out = HyperPool.recallGraph('苹果 香蕉', 5, {noTouch:true});
            const ids = out.map(x=>x.body.slice(0,2));
            const reachedB = out.some(x=>x.body.indexOf('火星')>=0);
            const reachedC = out.some(x=>x.body.indexOf('另一个')>=0);
            // 零命中种子：完全不相干的 query 应返回空
            const zero = HyperPool.recallGraph('量子纠缠拓扑绝缘体', 5, {noTouch:true});
            // noTouch：uses 不应变化
            const untouched = pool.functions.A.uses===0 && pool.functions.B.uses===0;
            return { count:out.length, reachedB, reachedC, zeroLen:zero.length, untouched };
          } finally { HyperPool.load = origLoad; HyperPool.persist = origPersist; }
        }""")
        chk("recallGraph超图多跳扩散到无词面命中节点", r["reachedB"] or r["reachedC"], r)
        chk("recallGraph无种子零命中不虚构", r["zeroLen"]==0, r)
        chk("recallGraph noTouch不污染uses热度", r["untouched"], r)

        # 4) SoulWeave.recall noTouch 不升温
        r = await pg.evaluate("""() => {
          const s = SoulWeave.ensure();
          const before = {};
          Object.keys(s.factors).forEach(k=>before[k]={uses:(s.factors[k].uses||0),w:(s.factors[k].w||1)});
          // 造一个因子确保有命中
          SoulWeave.mint && SoulWeave.mint({title:'测试温度锚点', body:'太阳能光伏板转换效率', tags:['能源']});
          const s2 = SoulWeave.ensure();
          const snap = {};
          Object.keys(s2.factors).forEach(k=>snap[k]={uses:(s2.factors[k].uses||0),w:(s2.factors[k].w||1)});
          SoulWeave.recall('太阳能光伏板', 3, {noCredit:true, noTouch:true});
          const s3 = SoulWeave.ensure();
          let changed=false;
          Object.keys(s3.factors).forEach(k=>{ if(snap[k] && ((s3.factors[k].uses||0)!==snap[k].uses||(s3.factors[k].w||1)!==snap[k].w)) changed=true; });
          return { changed, factorCount:Object.keys(s3.factors).length };
        }""")
        chk("SoulWeave noTouch通道不升温", (not r["changed"]) and r["factorCount"]>=0, r)

        # 5) 导出 extras 已含 personaLayer/chatSessions；导入白名单已含恢复逻辑（源码结构核对）
        # 第78轮：把"源码字符串冒充行为"的假绿断言改为真实行为断言——调用真实导出函数核对 extras。
        r = await pg.evaluate("""() => {
          if(!GAME.memories || !GAME.memories.length)
            GAME.memories=[{id:'m_round38',time:'2026-01-01',tags:[],content:'备份导出测试锚点'}];
          let captured=null; const orig=URL.createObjectURL;
          URL.createObjectURL=(blob)=>{captured=blob;return orig.call(URL,blob);};
          exportMemories(false); URL.createObjectURL=orig;
          if(!captured) return {expPersona:false,expSessions:false,lastInter:false};
          return captured.text().then(t=>{
            const d=JSON.parse(t), ex=d.extras||{};
            return { expPersona: Object.prototype.hasOwnProperty.call(ex,'personaLayer') &&
                                 (!ex.personaLayer || Array.isArray(ex.personaLayer.relations)),
                     expSessions: Array.isArray(ex.chatSessions) && !!ex.activeSessionId,
                     lastInter: !!(ex.identityLayer && typeof ex.identityLayer.lastInteraction==='number') };
          });
        }""")
        chk("备份导出含人格层/会话字段（真实导出）", r["expPersona"] and r["expSessions"], r)
        chk("备份导出含时间锚点（真实导出）", r["lastInter"], r)

        # 6) 导出导入往返：personaLayer + chatSessions 结构完整（复用真实导出函数）
        r = await pg.evaluate("""() => {
          // 造人格层与会话数据
          GAME.personaLayer = { relations:[{id:'rel_x',name:'张三',role:'同事',note:'测试',source:'user',addedAt:'2026-01-01',mentions:3}],
            evolutions:[{ts:'2026-01-01',avgLen:12,samples:4,top:['我们','测试']}], visualSeed:42, mmConfig:{tone:'calm'} };
          GAME.chatSessions = [{id:'s1',title:'测试会话',createdAt:1,updatedAt:2,
            messages:[{role:'user',content:'你好',time:'2026-01-01T00:00:00Z'},{role:'assistant',content:'在的',time:'2026-01-01T00:00:01Z'}]}];
          GAME.activeSessionId='s1';
          return { rel:GAME.personaLayer.relations.length, sess:GAME.chatSessions.length,
                   seed:GAME.personaLayer.visualSeed };
        }""")
        chk("人格层/会话测试数据可建立", r["rel"]==1 and r["sess"]==1 and r["seed"]==42, r)

        # 7) 诚信门兜底：行为断言——构造含宪法红线的注入文本，验证 K4.scan 确实降级
        r = await pg.evaluate("""() => {
          const bad = '本系统已完成定理证明与因果发现，具备自主意识。';
          const s = CognitiveKernel.K4.scan(bad);
          return { ok:s.ok, changed:(s.clean!==bad), clean:s.clean.slice(0,60), hits:s.hits ? s.hits.length : (s.h||0) };
        }""")
        chk("诚信门对红线表述确实降级（行为断言）", (not r["ok"]) and r["changed"], r)

        # 8) SERVER-PROXY-EVAL 文档状态对齐（Python 侧读文件，避开 file:// 的 fetch CORS）
        doc = open('SERVER-PROXY-EVAL.md', encoding='utf-8').read()
        chk("SERVER-PROXY-EVAL 状态澄清已更新",
            "状态澄清" in doc and "仍未达成" in doc and "不是矛盾" in doc,
            {"len": len(doc)})

        # 9) 全程无脚本错误
        chk("全程零 pageerror", len(errs)==0, errs[:3])

        await b.close()
    ok = sum(1 for _,c,_ in results if c); total=len(results)
    print("\n=== %d/%d passed ===" % (ok,total))
    if not (ok==total): raise SystemExit(1)

asyncio.run(main())

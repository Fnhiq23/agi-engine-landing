#!/usr/bin/env python3
# 第54轮：500万字长文上下文系统 E2E
# 覆盖：分片存储往返 / 倒排召回 / 预算封顶 / 虚拟渲染 / 幂等归档 / 诚实标注 / 宪法零端点
import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await b.new_context()
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000)
        await pg.wait_for_timeout(800)

        # ── A. 模块存在 + 硬闸提升 + 诚实标注 ──
        a = await pg.evaluate("""()=>({
          has: typeof longContext!=='undefined',
          stats: typeof longContext!=='undefined'?longContext.stats():null,
          maxChars: RELAY_CFG.maxChars, maxSeg: RELAY_CFG.maxSegments
        })""")
        chk("长文模块已加载", a["has"], a["has"])
        chk("会话硬闸提升到550万", a["maxChars"] >= 5500000, a["maxChars"])
        chk("分段闸提升到1500", a["maxSeg"] >= 1500, a["maxSeg"])
        st = a["stats"] or {}
        chk("三层架构声明", st.get("layers") == ["sharded-storage", "passage-retrieval", "virtual-render"], st.get("layers"))
        chk("纯本机零网络", st.get("localOnly") is True and st.get("network") == 0, st)
        chk("非权重蒸馏", st.get("isWeightDistillation") is False, st.get("isWeightDistillation"))
        chk("诚实标注:模型不读全文", "模型不会一次读完全文" in st.get("honest", ""), st.get("honest", "")[:40])
        chk("诚实标注:目标≠现状", "目标≠现状" in st.get("note", ""), st.get("note", "")[:40])
        chk("诚实标注:非语义检索", "词法" in st.get("honest", "") and "语义" in st.get("honest", ""), st.get("honest", "")[:40])

        # ── B. 纯函数：切块 ──
        ck = await pg.evaluate("""()=>{
          const src='abcdefghij'.repeat(100); // 1000字符
          const c=longContext.chunkText(src,200);
          return {n:c.length, join:c.map(x=>x.text).join(''), srcLen:src.length};
        }""")
        chk("切块数量正确", ck["n"] == 5, ck["n"])
        chk("切块无丢失", len(ck["join"]) == 1000, len(ck["join"]))

        # ── C. 纯函数：倒排索引 + 召回 ──
        ir = await pg.evaluate("""()=>{
          const text='量子计算的原理与应用。量子比特叠加态。'.repeat(400)
            +'今天天气很好适合散步。我们煮了咖啡。'.repeat(400);
          const idx=longContext.buildIndex(text);
          const hits=longContext.queryIndex(idx,'量子比特 叠加态',5);
          const none=longContext.queryIndex(idx,'zzz不存在的词qqq',5);
          return {n:idx.n,total:idx.total,hits:hits.length,topScore:hits[0]?hits[0].score:0,
                  topHasQuantum: hits[0]?text.slice(hits[0].start,hits[0].end).indexOf('量子')>=0:false,
                  noneCount:none.length};
        }""")
        chk("索引分段数合理", ir["n"] > 5, ir["n"])
        chk("相关查询有命中", ir["hits"] > 0, ir["hits"])
        chk("Top1命中含查询词", ir["topHasQuantum"] is True, ir["topHasQuantum"])
        chk("零命中不硬凑", ir["noneCount"] == 0, ir["noneCount"])

        # ── D. 预算封顶 ──
        bd = await pg.evaluate("""()=>{
          const text='段落内容测试abcdefg。'.repeat(3000);
          const idx=longContext.buildIndex(text);
          const hits=longContext.queryIndex(idx,'段落内容测试',8);
          const asm=longContext.assemble(hits,text,1000);
          return {chars:asm.chars,hits:asm.hits,truncated:asm.truncated,underCap:asm.chars<=1000};
        }""")
        chk("装配不超预算", bd["underCap"] is True, bd["chars"])
        chk("超预算标记truncated", bd["truncated"] is True, bd["truncated"])
        chk("装配有命中", bd["hits"] > 0, bd["hits"])

        # ── E. 内存同步召回窗口（buildPersonalContext 同步路径）──
        rl = await pg.evaluate("""()=>{
          const text='神经网络模型训练方法。'.repeat(6000)  // 约15万字，超12万窗口
            +'量子纠缠实验观测记录。'.repeat(6000);
          const r=longContext.recallLive(text,'量子纠缠',5);
          return {hits:r.hits,chars:r.chars,win:r.windowChars,cap:longContext.cfg.LIVE_INDEX_CHARS,
                  truncAll:r.truncatedAll, hasQ:r.text.indexOf('量子')>=0};
        }""")
        chk("同步召回有命中", rl["hits"] > 0, rl["hits"])
        chk("召回含查询词", rl["hasQ"] is True, rl["hasQ"])
        chk("内存窗口有上限", rl["win"] <= rl["cap"], {"win": rl["win"], "cap": rl["cap"]})
        chk("超窗口标记truncatedAll", rl["truncAll"] is True, rl["truncAll"])

        # ── F. 虚拟滚动渲染 ──
        vr = await pg.evaluate("""()=>{
          const text='这是很长的一段正文内容用于测试虚拟滚动。'.repeat(3000); // >2万字
          const html=chatAnswerHtml(text,'');
          const hasVirtual=html.indexOf('lc-virtual')>=0;
          const keyMatch=html.match(/data-lc-key="([^"]+)"/);
          const stored=keyMatch?!!longContext._texts[keyMatch[1]]:false;
          const shortHtml=chatAnswerHtml('**短文本**','');
          const shortNoVirtual=shortHtml.indexOf('lc-virtual')<0;
          return {hasVirtual,stored,shortNoVirtual,len:text.length};
        }""")
        chk("超长文走虚拟容器", vr["hasVirtual"] is True, vr["len"])
        chk("全文入内存Map而非DOM属性", vr["stored"] is True, vr["stored"])
        chk("短文本不走虚拟", vr["shortNoVirtual"] is True, vr["shortNoVirtual"])

        # ── G. 虚拟滚动真实挂载 + DOM 恒定 ──
        vdom = await pg.evaluate("""()=>{
          const text='段落内容abcdefghij。'.repeat(6000);
          const key=longContext._key(text);
          longContext._texts[key]=text;
          const el=document.createElement('div');
          el.style.height='560px'; el.style.overflow='auto';
          el.innerHTML='<div class="lc-virtual" data-lc-key="'+key+'" data-lc-ready="0" style="height:560px;overflow:auto;position:relative;">'+
            '<div class="lc-spacer" style="height:'+(Math.ceil(text.length/2000)*320)+'px;position:relative;">'+
            '<div class="lc-window" style="position:absolute;top:0;left:0;right:0;"></div></div></div>';
          document.body.appendChild(el);
          const virt=el.querySelector('.lc-virtual');
          longContext._mount(virt);
          const blocksRendered=virt.querySelectorAll('.lc-block').length;
          const ready=virt.getAttribute('data-lc-ready');
          const totalBlocks=Math.ceil(text.length/2000);
          el.remove();
          return {blocksRendered,ready,totalBlocks,constant:blocksRendered<20};
        }""")
        chk("虚拟滚动已挂载", vdom["ready"] == "1", vdom["ready"])
        chk("DOM恒定远小于总块数", vdom["constant"] is True, {"rendered": vdom["blocksRendered"], "total": vdom["totalBlocks"]})

        # ── H. 分片存储 IDB 往返 ──
        storer = await pg.evaluate("""async ()=>{
          const sid='e2e_long_'+Date.now();
          const msgs=[
            {role:'user',content:'问题一：什么是量子计算？',time:'t1'},
            {role:'assistant',content:'量子计算是利用量子力学的叠加与纠缠进行计算。'.repeat(5000),time:'t2'},
            {role:'user',content:'问题二：再讲讲神经网络。',time:'t3'},
            {role:'assistant',content:'神经网络由多层神经元组成，通过反向传播训练。'.repeat(5000),time:'t4'}
          ];
          await longContext.store.append(sid,msgs);
          const meta=await longContext.store._meta(sid);
          const hydrated=await longContext.store.hydrate(sid,0,4);
          const exact=hydrated.length===4 && hydrated[1].content===msgs[1].content && hydrated[3].content===msgs[3].content;
          const verify=await longContext.store.verify(sid);
          await longContext.store.drop(sid);
          const afterDrop=await longContext.store._meta(sid);
          return {count:meta.count,chars:meta.chars,hydrated:hydrated.length,exact,ok:verify.ok,maxSeq:verify.maxSeq,metaSeq:verify.metaSeq,dropped:!afterDrop};
        }""")
        chk("分片meta计数正确", storer["count"] == 4, storer["count"])
        chk("分片字符累计正确", storer["chars"] > 100000, storer["chars"])
        chk("hydrate逐字一致", storer["exact"] is True, storer["exact"])
        chk("分片一致性校验通过", storer["ok"] is True and storer["maxSeq"] == storer["metaSeq"], storer)
        chk("删会话级联清chunk", storer["dropped"] is True, storer["dropped"])

        # ── I. 幂等归档 ──
        arch = await pg.evaluate("""async ()=>{
          const sid='e2e_arch_'+Date.now();
          const msgs=[
            {role:'user',content:'短问题',time:'t1'},
            {role:'assistant',content:'长回答内容测试。'.repeat(20000),time:'t2'}
          ];
          const r1=await longContext.store.archive(sid,msgs);
          const r2=await longContext.store.archive(sid,msgs); // 第二次应幂等跳过
          const short=await longContext.store.archive('e2e_short_'+Date.now(),[{role:'user',content:'hi'}]);
          return {r1:r1.ok===true,r2skip:!!r2.skipped,shortSkip:short.skipped==='below-threshold'};
        }""")
        chk("超阈值归档执行", arch["r1"] is True, arch["r1"])
        chk("重复归档幂等跳过", arch["r2skip"] is True, arch["r2skip"])
        chk("短对话零开销跳过", arch["shortSkip"] is True, arch["shortSkip"])

        # ── J. 宪法：新增模块零端点泄露 ──
        leak = await pg.evaluate("""()=>{
          const html=document.documentElement.outerHTML;
          const start=html.indexOf('第88轮·500万字长文上下文系统');
          const seg=start>=0?html.slice(start,start+18000):'';
          const banned=['api.groq.com','openrouter.ai/api','pollinations.ai','sk-','AUTH_TOKEN'];
          return {has:start>=0,found:banned.filter(k=>seg.indexOf(k)>=0)};
        }""")
        chk("长文模块存在且无端点泄露", leak["has"] and len(leak["found"]) == 0, leak)

        chk("全程零 pageerror", len(errs) == 0, errs[:3])
        await b.close()
    ok = sum(1 for _, c in res if c); total = len(res)
    print("\n=== %d/%d passed ===" % (ok, total))
    if ok != total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

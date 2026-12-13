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

        # ── A. 知识库结构：20厂商 + 8方法论，全部带快照标记 ──
        a = await pg.evaluate("""()=>window.knowCards.stats()""")
        chk("知识库含20厂商卡", a["vendor"]==20, a)
        chk("知识库含8方法论卡", a["method"]==8, a)
        chk("全部卡标记为快照/来源可核", a["allMarkedSnapshot"], a)
        chk("标注认知截止日期", a["asOf"]=="2026-12-13", a["asOf"])

        # ── B. 方法论卡带可核验arXiv号 ──
        b1 = await pg.evaluate("""()=>{
          const methods=window.knowCards.cards.filter(c=>c.type==='method');
          const withRef=methods.filter(c=>/arXiv:\\d{4}\\.\\d{4,5}|Bradley/.test(c.ref||'')).length;
          const helm=methods.find(c=>c.id==='m_helm');
          const ifeval=methods.find(c=>c.id==='m_ifeval');
          return {withRef, total:methods.length, helm:helm&&helm.ref, ifeval:ifeval&&ifeval.ref};
        }""")
        chk("方法论卡带arXiv号", b1["withRef"]>=6, b1)
        chk("HELM编号准确(2211.09110)", "2211.09110" in (b1["helm"] or ""), b1["helm"])
        chk("IFEval编号准确(2311.07911)", "2311.07911" in (b1["ifeval"] or ""), b1["ifeval"])

        # ── C. 厂商卡只记能力路线，不记排名真理 ──
        c = await pg.evaluate("""()=>{
          const v=window.knowCards.cards.filter(c=>c.type==='vendor');
          return {
            allHaveStrengths:v.every(x=>Array.isArray(x.strengths)&&x.strengths.length),
            allHaveBestFor:v.every(x=>Array.isArray(x.bestFor)&&x.bestFor.length),
            allUnverified:v.every(x=>x.unverified===true),
            allHaveSource:v.every(x=>!!x.source),
            noRankNumber:v.every(x=>!/第[一二三四五六七八九十\\d]+名|rank\\s*#?\\d/i.test(x.capability||''))
          };
        }""")
        chk("厂商卡含能力标签与适用场景", c["allHaveStrengths"] and c["allHaveBestFor"], c)
        chk("厂商卡全部标记待核快照", c["allUnverified"], c)
        chk("厂商卡全部带来源口径", c["allHaveSource"], c)
        chk("厂商卡不记具体排名数字", c["noRankNumber"], c)

        # ── D. 召回：命中才返回、零命中不硬凑 ──
        d = await pg.evaluate("""()=>{
          const hit=window.knowCards.recall('数学 代码 成本',4);
          const zero=window.knowCards.recall('zzzz不存在的词qqqq',4);
          return {hit:hit.length, zero:zero.length, allKnow:hit.every(h=>h.kind==='know'),
                  allHaveRef:hit.every(h=>!!(h.ref||h.source))};
        }""")
        chk("相关查询有命中", d["hit"]>0, d)
        chk("零命中不硬凑", d["zero"]==0, d)
        chk("命中项带来源引用", d["allHaveRef"], d)

        # ── E. pass@k 公式数值正确 ──
        e = await pg.evaluate("""()=>{
          const m=window.modelEval;
          return {a:m.passAtK(10,1,1), b:m.passAtK(10,5,1), c:m.passAtK(10,0,3), d:m.passAtK(100,10,10)};
        }""")
        chk("pass@k(10,1,1)=0.1", abs(e["a"]-0.1)<1e-6, e)
        chk("pass@k(10,5,1)=0.5", abs(e["b"]-0.5)<1e-6, e)
        chk("pass@k c=0 返回0", e["c"]==0, e)

        # ── F. ECE 可算且边界正确 ──
        f = await pg.evaluate("""()=>{
          const m=window.modelEval;
          return {perfect:m.ece([[1,1],[0,0]]), bad:m.ece([[1,0],[0,1]]), empty:m.ece([])};
        }""")
        chk("ECE完美校准=0", abs(f["perfect"])<1e-9, f)
        chk("ECE完全错误=1", abs(f["bad"]-1)<1e-9, f)
        chk("ECE空输入=null", f["empty"] is None, f)

        # ── G. 选型建议纯规则、human-in-the-loop ──
        g = await pg.evaluate("""()=>window.modelEval.select('帮我做数学验证并写代码')""")
        chk("选型给出建议", g["suggestions"] and len(g["suggestions"])>0, g["suggestions"])
        chk("本机优先提示存在", bool(g["localFirst"]), g["localFirst"])
        chk("诚实标注不自动切换", "不自动切换" in g["honest"], g["honest"])

        # ── H. K2统一召回已接入知识卡 ──
        h = await pg.evaluate("""()=>{
          if (typeof CognitiveKernel==='undefined') return {na:true};
          const r=CognitiveKernel.K2.collect('数学 代码 成本',8);
          return {hasKnow:r.some(x=>x.source==='know'), total:r.length};
        }""")
        chk("K2统一召回含知识卡来源", h.get("hasKnow") is True, h)

        # ── I. 宪法：新增知识模块未引入端点/密钥泄露 ──
        # app.html 内置节点配置本就含端点（宪法1.1已承认前台技术暴露），
        # 这里只校验本轮新增的 KnowCards 模块与 M12 UI 未引入任何算力来源字段。
        i = await pg.evaluate("""()=>{
          const html=document.documentElement.outerHTML;
          const start=html.indexOf('第86轮 · KnowCards');
          const uiStart=html.indexOf('M12 · 大脑知识注入');
          const seg=(start>=0?html.slice(start,start+16000):'')+(uiStart>=0?html.slice(uiStart,uiStart+4000):'');
          const banned=['api.groq.com','openrouter.ai/api','AUTH_TOKEN','CHANNELS_JSON','pollinations','text.pollinations'];
          return {found:banned.filter(k=>seg.indexOf(k)>=0), hasModule:start>=0, hasUI:uiStart>=0};
        }""")
        chk("新增知识模块未引入端点/密钥字段", i["hasModule"] and i["hasUI"] and len(i["found"])==0, i)
        j = await pg.evaluate("""()=>{
          const el=document.getElementById('ogMsg');
          // 主界面可见区不应出现厂商品牌名作为营销（知识卡品牌仅作source元数据，在折叠卡/详情里）
          return document.documentElement.outerHTML.indexOf('M12 · 大脑知识注入')>=0;
        }""")
        chk("M12诚实边界UI存在", j is True, j)

        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

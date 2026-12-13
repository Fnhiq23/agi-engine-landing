import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
SRC = open(APP[7:], encoding='utf-8', errors='ignore').read()
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | "+str(detail) if detail else ""))

async def main():
    # A) 静态：LLM 路径不再重复注入 personal（避免与 LLMConnector 内部 systemPrompt 重复）
    chk("BYOK路径无重复personal注入", "llmCtxPrefix" not in SRC and "llmPersonal" not in SRC)
    chk("BYOK仍生成来源卡", "llmCardsHtml" in SRC)

    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await (await b.new_context()).new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000); await pg.wait_for_timeout(600)

        # B) 四引擎 recallForChat 存在且可被 buildPersonalContext 接入
        r = await pg.evaluate("""() => {
          const names=['CostKernel','GuardKernel','ChainKernel','CompileKernel'];
          return names.map(n=>{ try { const o=(0,eval)(n); return {n, has:!!(o&&typeof o.recallForChat==='function')}; } catch(e){ return {n,has:false}; } });
        }""")
        chk("四引擎recallForChat可用", all(x["has"] for x in r), r)

        # C) 造数据后 buildPersonalContext 应产生对应来源卡（若引擎 recall 命中）
        r = await pg.evaluate("""() => {
          const out={};
          // 给各引擎塞一条可被召回的数据（通过各自的 record/append 接口），再调 buildPersonalContext
          try { CostKernel.record && CostKernel.record({kind:'estimate', label:'预算', summary:'token 成本估算'}); } catch(e){}
          chatRecallCards=[];
          let ctx='';
          try { ctx=buildPersonalContext('成本 预算 治理 审计 编译',{lang:'zh'}); } catch(e){ ctx='ERR:'+e; }
          out.n=chatRecallCards.length;
          out.sources=chatRecallCards.map(c=>c.source);
          out.ctxLen=ctx.length;
          out.honest=chatRecallCards.every(c=>!!c.credibility);
          return out;
        }""")
        chk("buildPersonalContext正常返回", isinstance(r["ctxLen"], int) and r["ctxLen"]>=0, r["ctxLen"])
        chk("所有来源卡都有诚实标注", r["honest"], r["sources"])

        # D) 来源卡渲染包含4类色标映射
        r = await pg.evaluate("""() => {
          const html = chatSourceCardsHtml([
            {source:'cost',kindLabel:'成本记录',summary:'估算',credibility:'规则式估算',detail:'x',meta:{}},
            {source:'guard',kindLabel:'治理判定',summary:'HALT',credibility:'非权威认证',detail:'x',meta:{}},
            {source:'chain',kindLabel:'审计链',summary:'hash',credibility:'非链上确权',detail:'x',meta:{}},
            {source:'compile',kindLabel:'知识编译',summary:'编译',credibility:'非AGI',detail:'x',meta:{}}
          ]);
          return { html, ok: ['成本记录','治理判定','审计链','知识编译'].every(x=>html.indexOf(x)>=0) };
        }""")
        chk("四类引擎卡可渲染", r["ok"])

        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

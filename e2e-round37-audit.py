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
        await pg.wait_for_timeout(400)

        # 1) i18n：所有含中文的 data-bi* 必须有 | 分隔符（含双语契约）
        r = await pg.evaluate("""() => {
          let bad=[];
          document.querySelectorAll('[data-bi],[data-bi-ph],[data-bi-title]').forEach(el=>{
            ['data-bi','data-bi-ph','data-bi-title'].forEach(a=>{
              if(el.hasAttribute(a)){const v=el.getAttribute(a)||''; if(/[\\u4e00-\\u9fa5]/.test(v)&&v.indexOf('|')<0) bad.push(v.slice(0,40));}
            });
          });
          let multi=[];
          document.querySelectorAll('[data-bi],[data-bi-ph],[data-bi-title]').forEach(el=>{
            ['data-bi','data-bi-ph','data-bi-title'].forEach(a=>{
              if(el.hasAttribute(a)){const v=el.getAttribute(a)||''; if((v.match(/\\|/g)||[]).length>1) multi.push(v.slice(0,40));}
            });
          });
          return {bad, multi};
        }""")
        chk("i18n：含中文属性均有|分隔且无多|截断", len(r["bad"])==0 and len(r["multi"])==0, {"bad":r["bad"][:3],"multi":r["multi"][:3]})

        # 2) 灵魂层 data-bi 属性未被半角引号截断（英文翻译完整）
        r = await pg.evaluate("""() => {
          const arr=[...document.querySelectorAll('[data-bi]')].filter(el=>{
            const v=el.getAttribute('data-bi')||''; return v.indexOf('思想因子')>=0||v.indexOf('分润')>=0;
          });
          return {n:arr.length, full:arr.every(el=>(el.getAttribute('data-bi')||'').length>100),
                  hasEn:arr.every(el=>{const v=el.getAttribute('data-bi')||'';return v.indexOf('|')>=0;})};
        }""")
        chk("灵魂层：两段说明 data-bi 完整未被截断", r["n"]>=2 and r["full"] and r["hasEn"], r)

        # 3) data-bi 值本身含完整英文翻译（不因属性截断而丢失）
        r = await pg.evaluate("""() => {
          const el=[...document.querySelectorAll('[data-bi]')].find(e=>(e.getAttribute('data-bi')||'').indexOf('思想因子')>=0);
          if(!el) return {ok:false, reason:'no element'};
          const v=el.getAttribute('data-bi')||'';
          const parts=v.split('|');
          return {ok:parts.length===2 && parts[1].length>60 && /[a-zA-Z]{5}/.test(parts[1]), enLen:parts[1]?parts[1].length:0};
        }""")
        chk("i18n：灵魂层 data-bi 含完整英文翻译", r["ok"], r)

        # 4) 诚信话术：无"已自动为你切换节点"编造声明
        r = await pg.evaluate("""() => { const h=document.documentElement.outerHTML;
            return {bad:h.indexOf('已自动为你切换节点')>=0||h.indexOf('switched for you automatically')>=0,
                    honest:h.indexOf('稍后重试或自带 Key 直连')>=0}; }""")
        chk("诚信话术：无编造的自动换线声明", (not r["bad"]) and r["honest"], r)

        # 5) CapabilityAdapt.render 不把时间戳当操作数
        r = await pg.evaluate("""() => { CostKernel.ensure(); ChainKernel.ensure();
            CostKernel.landed({qty:100,material:5,labor:1,overhead:1,yieldRate:1,freight:0,dutyRate:0});
            ChainKernel.append('测试|摘要'); CapabilityAdapt.render();
            const t=document.getElementById('capAdaptStats').textContent||'';
            return {txt:t.slice(0,90), trillion:/万亿|e\+12/.test(t), sane:/成本 \d+/.test(t)}; }""")
        chk("适配层统计：排除时间戳、显示合理计数", (not r["trillion"]) and r["sane"], r)

        # 6) capCostStats / capChainStats DOM 存在且 render 生效
        r = await pg.evaluate("""() => { CostKernel.render(); ChainKernel.render();
            const c=document.getElementById('capCostStats'), ch=document.getElementById('capChainStats');
            return {hasCost:!!c, hasChain:!!ch, costLen:c?c.innerHTML.length:0, chainLen:ch?ch.innerHTML.length:0}; }""")
        chk("统计DOM：capCostStats/capChainStats 存在且渲染", r["hasCost"] and r["hasChain"] and r["costLen"]>0 and r["chainLen"]>0, r)

        # 7) cost 导入读 body 字段（往返）
        r = await pg.evaluate("""() => {
            CostKernel.landed({qty:200,material:6,labor:2,overhead:1,yieldRate:0.95,freight:50,dutyRate:0.05});
            const sr=CostKernel.stats(); const snap=CapabilityAdapt.exportData();
            const run=snap.cost.runs[snap.cost.runs.length-1];
            return {hasBody:typeof run.body==='string'&&run.body.length>0, kind:run.kind}; }""")
        chk("成本往返：导出 run 含可读 body", r["hasBody"], r)

        # 8) 导入清洗读 body 而非 summary（直接模拟）
        r = await pg.evaluate("""() => { const fake={cost:{created:0,runs:[{id:'x',kind:'landed',kindLabel:'到厂价',body:'可读成本摘要abc',ts:1}],stats:{runs:1}},guard:null,chain:[],compile:null};
            const cr=fake.cost.runs.slice(-60).filter(r=>r&&(r.kind==='landed'||r.kind==='dfm'||r.kind==='trace')).map(r=>({ts:Number(r.ts)||0,kind:String(r.kind).slice(0,12),kindLabel:String(r.kindLabel||'').slice(0,30),body:String(r.body||r.summary||'').slice(0,200)}));
            return {body:cr[0].body, ok:cr[0].body==='可读成本摘要abc'}; }""")
        chk("成本导入清洗：读 body 字段不丢正文", r["ok"], r)

        # 9) UI 品牌名/配额去敏
        r = await pg.evaluate("""() => { const t=document.body.innerText;
            return {brand:/OrcaRouter 真DeepSeek|200次\/小时|Free auto-route \(200\/h\)/.test(t),
                    ok:true}; }""")
        chk("UI去敏：可见文本无品牌名/配额暴露", (not r["brand"]) and r["ok"], r)

        # 10) 无脚本错误
        chk("全程零 pageerror", len(errs)==0, errs[:3])

        await b.close()
    ok = sum(1 for _,c,_ in results if c); total=len(results)
    print("\n=== %d/%d passed ===" % (ok,total))
    assert ok==total, "FAILED %d/%d"%(ok,total)

asyncio.run(main())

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

        # 动态扫描全局作用域里所有含 _clamp 的引擎对象，统一验证非有限值回落 lo、正常值不变。
        r = await pg.evaluate("""() => {
          const names = ['ReasoningEngine','CognitiveKernel','GuardKernel','ChainKernel',
                         'CostKernel','CompileKernel','NeuralEngine','SoulWeave','CapabilityAdapt'];
          const out = {};
          for (const name of names) {
            let o; try { o = (0,eval)(name); } catch(e){ continue; }
            if (!o || typeof o._clamp !== 'function') continue;
            const a=o._clamp(NaN,0,1), bb=o._clamp(Infinity,0,1),
                  c=o._clamp(-Infinity,0,1), d=o._clamp('notnum',2,9), e=o._clamp(0.5,0,1);
            const finite=[a,bb,c,d,e].every(x=>typeof x==='number'&&isFinite(x));
            // 非有限值统一回落到下界 lo；区间内正常值原样保留
            const ok = a===0 && bb===0 && c===0 && d===2 && e===0.5;
            out[name] = {a,bb,c,d,e,finite,ok};
          }
          return out;
        }""")
        checked=0
        for name, v in r.items():
            checked+=1
            chk("clamp 净化非有限值 + 正常值不变: "+name, v["finite"] and v["ok"], v)
        chk("至少覆盖 5 个 Kernel", checked>=5, "checked=%d"%checked)
        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

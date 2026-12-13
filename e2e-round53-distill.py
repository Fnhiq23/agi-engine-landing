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

        # ── A. 模块存在且诚实标注 ──
        a = await pg.evaluate("""()=>window.techDistill?window.techDistill.stats():null""")
        chk("蒸馏算子模块已加载", a is not None, a)
        chk("明确非权重蒸馏", a and a["isWeightDistillation"] is False, a)
        chk("零网络依赖", a and a["needsNetwork"] is False, a)
        chk("含6个算子", a and len(a["operators"])>=6, a)

        # ── B. 可验证指令自检（IFEval 复刻）──
        b1 = await pg.evaluate("""()=>{
          const d=window.techDistill;
          const pass=d.verifyInstructions('注意力 注意力 注意力 测试文本ABC',[
            {type:'keyword',value:'注意力',atLeast:2},{type:'minChars',value:10},{type:'banned',value:'绝对'}]);
          const fail=d.verifyInstructions('短',[{type:'keyword',value:'注意力',atLeast:2},{type:'minChars',value:100}]);
          const jsonOK=d.verifyInstructions('{\"a\":1}',[{type:'format',value:'json'}]);
          const jsonBad=d.verifyInstructions('not json',[{type:'format',value:'json'}]);
          return {pass,fail,jsonOK,jsonBad};
        }""")
        chk("满足谓词时 pass=true", b1["pass"]["pass"] is True, b1["pass"])
        chk("违反谓词时 pass=false", b1["fail"]["pass"] is False, b1["fail"])
        chk("JSON格式谓词正确(正例)", b1["jsonOK"]["pass"] is True, b1["jsonOK"])
        chk("JSON格式谓词正确(反例)", b1["jsonBad"]["pass"] is False, b1["jsonBad"])
        chk("无谓词时不误判通过", (await pg.evaluate("""()=>window.techDistill.verifyInstructions('x',[]).pass""")) is False, "")

        # ── C. 校准分级（ECE 思想）──
        c = await pg.evaluate("""()=>{
          const d=window.techDistill;
          return {hi:d.calibrateLevel(0.92).level, mid:d.calibrateLevel(0.6).level,
                  low:d.calibrateLevel(0.3).level, abstain:d.calibrateLevel(0.05).level,
                  note:d.calibrateLevel(0.9).note};
        }""")
        chk("高置信→high", c["hi"]=="high", c)
        chk("中置信→medium", c["mid"]=="medium", c)
        chk("低置信→low", c["low"]=="low", c)
        chk("极低→abstain", c["abstain"]=="abstain", c)
        chk("标注非真理概率", "非真理概率" in c["note"], c["note"])

        # ── D. 幻觉启发式信号 ──
        d = await pg.evaluate("""()=>{
          const x=window.techDistill;
          const high=x.hallucinationSignal('准确率99%','本机测试准确率约95%');
          const low=x.hallucinationSignal('准确率是95%','经本机测试，准确率约为95%，样本充足。');
          const empty=x.hallucinationSignal('','证据');
          return {high,low,empty};
        }""")
        chk("幻觉信号返回0-1", 0<=d["high"]["risk"]<=1 and 0<=d["low"]["risk"]<=1, d)
        chk("无匹配数值时风险更高", d["high"]["risk"] > d["low"]["risk"], {"high":d["high"]["risk"],"low":d["low"]["risk"]})
        chk("缺输入时返回null不编造", d["empty"]["risk"] is None, d["empty"])
        chk("标注非判定", "非判定" in d["high"]["note"], d["high"]["note"])

        # ── E. 分歧复核（benchmark illusion）──
        e = await pg.evaluate("""()=>{
          const x=window.techDistill;
          const agree=x.consensusSignal(['A','A','A','A']);
          const disagree=x.consensusSignal(['A','B','C','A']);
          const one=x.consensusSignal(['只有一条']);
          return {agree,disagree,one};
        }""")
        chk("完全一致 agreement=1 不需复核", e["agree"]["agreement"]==1 and e["agree"]["needReview"] is False, e["agree"])
        chk("分歧大时触发复核", e["disagree"]["needReview"] is True, e["disagree"])
        chk("单来源时不臆断", e["one"]["agreement"] is None and e["one"]["needReview"] is False, e["one"])

        # ── F. 与 ModelEvalModel 共存（passAtK/ece 未被破坏）──
        f = await pg.evaluate("""()=>({pk:window.modelEval.passAtK(10,1,1), ece:window.modelEval.ece([[1,1],[0,0]])})""")
        chk("原有passAtK仍正确", abs(f["pk"]-0.1)<1e-6, f)
        chk("原有ece仍正确", abs(f["ece"])<1e-9, f)

        # ── G. 宪法：新增代码无端点泄露 ──
        g = await pg.evaluate("""()=>{
          const html=document.documentElement.outerHTML;
          const start=html.indexOf('TechDistill 技术蒸馏');
          const seg=start>=0?html.slice(start,start+12000):'';
          const banned=['api.groq.com','openrouter.ai/api','AUTH_TOKEN','pollinations','sk-'];
          return {has:start>=0, found:banned.filter(k=>seg.indexOf(k)>=0)};
        }""")
        chk("蒸馏模块存在且无端点泄露", g["has"] and len(g["found"])==0, g)

        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

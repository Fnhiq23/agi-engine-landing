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
        await pg.wait_for_timeout(350)

        # 1) 模块与 Chain API 齐全
        r = await pg.evaluate("""() => ({
            ne: typeof NeuralEngine,
            api: ['chain','_topo','_runOp','runPreset','presets','_chainClaim','weldChain','uiRunChain','uiChainDemo']
                 .filter(k=>typeof NeuralEngine[k] !== 'function'),
            ops: NeuralEngine.OPS.length
        })""")
        chk("Chain API 齐全", r["ne"] == "object" and len(r["api"]) == 0 and r["ops"] >= 12, r)

        # 2) ensure 含 chains
        r = await pg.evaluate("""() => {
            GAME.neural=null; const n=NeuralEngine.ensure();
            return {chains:Array.isArray(n.chains), chainStat:n.stats.chains===0};
        }""")
        chk("ensure 含 chains 持久化字段", r["chains"] and r["chainStat"], r)

        # 3) presets 三条链结构
        r = await pg.evaluate("""() => {
            const ps=NeuralEngine.presets();
            return {keys:Object.keys(ps), unary:ps.unary.steps.map(s=>s.op), multi:ps.multi.steps.map(s=>s.op), fork:ps.fork.steps.map(s=>s.op)};
        }""")
        chk("预设链三条齐全", set(r["keys"]) >= {"unary","multi","fork"} and r["unary"] == ["fit","inverse","verify"], r)

        # 4) unary 链：数据流——inverse 用上一步 fit 的公式，verify 也用
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            const run=NeuralEngine.runPreset('unary',{data:'1,3\\n2,5\\n3,7\\n4,9\\n5,11', y:11});
            const by={}; run.steps.forEach(s=>by[s.id]=s);
            const formula=by.fit.out.model;
            const expectInv = formula ? NeuralEngine.ensure() && CognitionBase.math.inverse(formula,11) : NaN;
            return {ok:run.ok, order:run.order, fitOk:by.fit.ok, expr:by.fit.out.expr, r2:by.fit.out.r2,
                    invOk:by.inverse.ok, invVal:by.inverse.out.value, invDetail:by.inverse.detail,
                    verOk:by.verify.ok, verR2:by.verify.out.r2, expectInv:expectInv,
                    claim:run.consensus.claim.slice(0,40)};
        }""")
        chk("unary 链成功且拓扑序正确", r["ok"] and r["order"] == ["fit","inverse","verify"], r["order"])
        chk("fit 真拟合 y=2x+1", r["fitOk"] and abs(r["r2"]-1) < 1e-6 and "2" in r["expr"], r["expr"])
        chk("inverse 用上一步公式反解 y=11 得 x≈5", r["invOk"] and abs(r["invVal"]-5) < 1e-3, r["invDetail"])
        chk("verify 用上一步公式验证 R²=1", r["verOk"] and abs(r["verR2"]-1) < 1e-6, r["verR2"])

        # 5) inverse 确实用了 fit 的 model（若换成别的公式，结果应不同）——验证数据依赖真实存在
        r = await pg.evaluate("""() => {
            const pts=CognitionBase.math.parsePoints('1,3\\n2,5\\n3,7\\n4,9');
            const m=CognitionBase.math.discover(pts).best;
            const viaRef = NeuralEngine._runOp({op:'inverse'},{formula:m,y:11});
            const noRef  = NeuralEngine._runOp({op:'inverse'},{y:11}); // 无公式输入
            return {viaOk:viaRef.ok, viaVal:viaRef.out.value, noOk:noRef.ok, noDetail:noRef.detail};
        }""")
        chk("inverse 无公式输入时不虚构", r["viaOk"] and abs(r["viaVal"]-5) < 1e-3 and not r["noOk"], r)

        # 6) topo 环检测：A 依赖 B，B 依赖 A → 拒绝
        r = await pg.evaluate("""() => {
            const run=NeuralEngine.chain([
              {id:'A',op:'fit',deps:['B'],args:{data:'1,3\\n2,5\\n3,7'}},
              {id:'B',op:'verify',deps:['A'],args:{data:'1,3\\n2,5\\n3,7'}}
            ],{});
            return {ok:run.ok, error:run.error, claim:run.consensus.claim};
        }""")
        chk("环检测拒绝执行", not r["ok"] and r["error"] == "cycle", r)

        # 7) 拓扑排序：乱序步骤也能按依赖重排（verify 依赖 fit，但写在前面）
        r = await pg.evaluate("""() => {
            const run=NeuralEngine.chain([
              {id:'verify',op:'verify',deps:['fit'],map:{formula:'model'},args:{data:'1,3\\n2,5\\n3,7\\n4,9'}},
              {id:'fit',op:'fit',args:{data:'1,3\\n2,5\\n3,7\\n4,9'}}
            ],{});
            return {ok:run.ok, order:run.order};
        }""")
        chk("拓扑排序重排乱序步骤", r["ok"] and r["order"] == ["fit","verify"], r["order"])

        # 8) 失败传播：fit 数据不足 → inverse 跳过不虚构
        r = await pg.evaluate("""() => {
            const run=NeuralEngine.chain([
              {id:'fit',op:'fit',args:{data:'1,3'}},
              {id:'inverse',op:'inverse',deps:['fit'],map:{formula:'model'},args:{y:11}}
            ],{});
            const by={}; run.steps.forEach(s=>by[s.id]=s);
            return {ok:run.ok, fitOk:by.fit.ok, invSkip:by.inverse.skipped, invVal:by.inverse.out.value,
                    detail:by.inverse.detail};
        }""")
        chk("失败传播：上游失败下游跳过不虚构", (not r["fitOk"]) and r["invSkip"] and r["invVal"] is None and "不虚构" in r["detail"], r)

        # 9) multi 链：多元拟合成公式，inverseMulti 用上一步 model 反解
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            const data='1,0,5\\n0,1,1\\n1,1,4\\n2,1,7\\n1,2,3\\n2,2,6'; // y = 2 + 3*x1 - x2
            const run=NeuralEngine.runPreset('multi',{data:data, idx:0, xs:[1,2], y:12});
            const by={}; run.steps.forEach(s=>by[s.id]=s);
            const m=by.fitMulti.out.model;
            const expect = m ? CognitionBase.math.inverseMulti(m,0,[1,2],12) : NaN;
            return {ok:run.ok, order:run.order, fitOk:by.fitMulti.ok, r2:by.fitMulti.out.r2,
                    invOk:by.inverseMulti.ok, invVal:by.inverseMulti.out.value, expect:expect,
                    verOk:by.verifyMulti.ok};
        }""")
        chk("multi 链成功", r["ok"] and r["order"] == ["fitMulti","inverseMulti","verifyMulti"], r["order"])
        chk("多元拟合 R²=1", r["fitOk"] and abs(r["r2"]-1) < 1e-6, r["r2"])
        chk("inverseMulti 用上一步 model 反解", r["invOk"] and abs(r["invVal"]-r["expect"]) < 1e-3 and r["verOk"], str(r)[:120])

        # 10) fork 汇聚链：fit 分歧出 inverse 与 dim，join 汇聚两者真实结论
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            const run=NeuralEngine.runPreset('fork',{data:'1,3\\n2,5\\n3,7\\n4,9', y:11, lawId:'newton2'});
            const by={}; run.steps.forEach(s=>by[s.id]=s);
            // join 的 map: {a:'value'(from inverse), b:'ok'(from dim)}；dimCheck 的 out.ok=true 表示校验执行成功
            return {ok:run.ok, order:run.order, invOk:by.inverse.ok, dimOk:by.dim.ok,
                    joinOk:by.join.ok, joinOut:by.join.out, joinDetail:by.join.detail};
        }""")
        chk("fork 链拓扑序（fit 先、join 最后）", r["order"][0] == "fit" and r["order"][-1] == "join", r["order"])
        chk("fork 汇聚用到 inverse 的 value 与 dim 的 ok", r["invOk"] and r["dimOk"] and r["joinOk"] and r["joinOut"]["b"] == True, r["joinOut"])

        # 11) dimCheck op：自定义量纲一致/不齐
        r = await pg.evaluate("""() => {
            const good=NeuralEngine._runOp({op:'dimCheck'},{lhs:'M·L·T⁻²',rhs:'M·L/T²'});
            const bad=NeuralEngine._runOp({op:'dimCheck'},{lhs:'M·L·T⁻²',rhs:'M'});
            return {goodExec:good.ok, goodOk:good.out.ok, badExec:bad.ok, badOk:bad.out.ok};
        }""")
        chk("dimCheck op 真量纲校验", r["goodExec"] and r["goodOk"] == True and r["badExec"] and r["badOk"] == False, r)

        # 12) recall op / propagate op
        r = await pg.evaluate("""() => {
            const rec=NeuralEngine._runOp({op:'recall'},{query:'知识',kind:'knowledge'});
            const pr=NeuralEngine._runOp({op:'propagate'},{query:'拟合 公式 验证'});
            return {recOk:rec.ok, recCount:rec.out.count, prOk:pr.ok, prCount:pr.out.count};
        }""")
        chk("recall/propagate op 可执行", r["recOk"] and r["prOk"] and isinstance(r["prCount"], int), r)

        # 13) weldChain 织入超图 + recallForChat 可召回
        r = await pg.evaluate("""() => {
            NeuralEngine.ensure();
            const run=NeuralEngine.runPreset('unary',{data:'1,3\\n2,5\\n3,7\\n4,9', y:11});
            const hits=NeuralEngine.recallForChat('任务链 fit inverse verify', 4);
            return {welded:NeuralEngine.ensure().chains.length>0,
                    hitCount:hits.length, kinds:hits.map(h=>h.kind)};
        }""")
        chk("chain 织入超图且可被对话召回", r["welded"] and r["hitCount"] >= 1 and all(k == "neural" for k in r["kinds"]), r)

        # 14) 持久化刷新
        await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            NeuralEngine.runPreset('unary',{data:'1,3\\n2,5\\n3,7\\n4,9', y:11});
        }""")
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(300)
        r = await pg.evaluate("""() => {
            const n=NeuralEngine.ensure();
            return {chains:n.chains.length, stat:n.stats.chains, hasSummary:(n.chains[0]||{}).summary};
        }""")
        chk("刷新后 chains 恢复", r["chains"] >= 1 and r["stat"] >= 1 and bool(r["hasSummary"]), r)

        # 15) 导出结构含 chains（导出 extras 整体带 neural，含 chains）
        with open("app.html", encoding="utf-8") as _f:
            _src = _f.read()
        r = await pg.evaluate("""() => {
            const n=NeuralEngine.ensure();
            // 模拟 exportMemories 的 extras.neural 构造
            const extrasNeural = (typeof NeuralEngine!=='undefined'&&NeuralEngine.ensure)?NeuralEngine.ensure():(GAME.neural||null);
            return {hasChains:Array.isArray(extrasNeural.chains), count:extrasNeural.chains.length};
        }""")
        src_has_witelist = ("cleanChains" in _src) and ("chains: cleanChains" in _src) and ("chain: chains" not in _src)
        chk("导出 extras 含 chains + 导入白名单存在清洗", r["hasChains"] and r["count"] >= 1 and src_has_witelist, str(r) + " | whitelist=" + str(src_has_witelist))

        # 16) UI 元素齐全
        r = await pg.evaluate("""() => {
            const ids=['neChainPreset','neChainData','neChainY','neChainResult'];
            return ids.filter(id=>!document.getElementById(id));
        }""")
        chk("任务链 UI 元素齐全", len(r) == 0, r)

        # 17) UI：装载示例 + 执行任务链
        await pg.evaluate("""() => { if(typeof switchTab==='function')switchTab('knowledge'); if(typeof kbSwitch==='function')kbSwitch('graph'); }""")
        await pg.wait_for_timeout(120)
        await pg.evaluate("NeuralEngine.uiChainDemo()")
        await pg.evaluate("NeuralEngine.uiRunChain()")
        await pg.wait_for_timeout(120)
        r = await pg.evaluate("""() => ({
            result:document.getElementById('neChainResult').textContent||'',
            stats:document.getElementById('neStats').textContent||''
        })""")
        chk("UI 执行任务链展示每步与拓扑序", ("拟合" in r["result"] or "Fit" in r["result"]) and ("拓扑序" in r["result"] or "order" in r["result"]) and ("任务链" in r["stats"] or "Chains" in r["stats"]), r["result"][:140])

        # 18) 环检测 UI 安全（直接 chain 环，不崩）
        r = await pg.evaluate("""() => {
            const run=NeuralEngine.chain([
              {id:'X',op:'fit',deps:['Y'],args:{data:'1,3\\n2,5\\n3,7'}},
              {id:'Y',op:'fit',deps:['X'],args:{data:'1,3\\n2,5\\n3,7'}}
            ],{});
            return {error:run.error, claim:run.consensus.claim.slice(0,30)};
        }""")
        chk("UI 层环检测安全", r["error"] == "cycle", r)

        # 19) 零脚本错误
        chk("零 pageerror", len(errs) == 0, errs[:3])

        await b.close()

    ok = sum(1 for _, c, _ in results if c)
    print("\n==== %d/%d passed ====" % (ok, len(results)))
    if not (ok == len(results)): raise SystemExit(1)

asyncio.run(main())

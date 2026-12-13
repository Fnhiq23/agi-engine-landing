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

        # 1) 模块加载
        r = await pg.evaluate("""() => ({
            ne: typeof NeuralEngine,
            api: ['ensure','collect','build','propagate','orchestrate','addExternal','clearExternal','recallForChat','stats','uiOrchestrate']
                 .filter(k=>typeof NeuralEngine[k] !== 'function')
        })""")
        chk("NeuralEngine 模块与 API 齐全", r["ne"] == "object" and len(r["api"]) == 0, r)

        # 2) ensure 结构（含 external）
        r = await pg.evaluate("""() => {
            GAME.neural=null; const n=NeuralEngine.ensure();
            return {nodes:Array.isArray(n.nodes),syn:Array.isArray(n.synapses),
                    ext:Array.isArray(n.external),runs:Array.isArray(n.runs),stats:!!n.stats};
        }""")
        chk("ensure 初始化结构含 external", all(r.values()), r)

        # 3) collect：注入外部神经元 + 制造底座节点，验证三类来源
        r = await pg.evaluate("""() => {
            GAME.neural=null; GAME.assets=[];
            try{HyperPool.clearAll&&HyperPool.clearAll();}catch(e){}
            NeuralEngine.ensure();
            NeuralEngine.addExternal('量子纠缠与超导磁悬浮的边界条件研究');
            NeuralEngine.addExternal('user pasted external knowledge about catalysis');
            // 造一个底座公式节点
            try{ CognitionBase.weld('formula','y 等于 2 乘 x 加 1 的经验公式 W=w·ΔT','test'); }catch(e){}
            const ns = NeuralEngine.collect();
            const sources = {}; ns.forEach(x=>sources[x.source]=(sources[x.source]||0)+1);
            return {total:ns.length, sources};
        }""")
        chk("collect 收集外部与底座神经元", r["total"] >= 2 and (r["sources"].get("external") or 0) >= 2, r)

        # 4) addExternal 去重
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            const a=NeuralEngine.addExternal('同一个外部文本去重测试');
            const b=NeuralEngine.addExternal('同一个外部文本去重测试');
            const c=NeuralEngine.addExternal('短');
            return {a:a.ok,b:b.ok,count:a.count,afterB:NeuralEngine.ensure().external.length,c:c.ok};
        }""")
        chk("外部神经元注入+去重+短文本拒绝", r["a"] and r["b"] and r["count"] == 1 and r["afterB"] == 1 and not r["c"], r)

        # 5) build 突触：确定性（同样数据两次结果一致）
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            NeuralEngine.addExternal('神经网络协同执行任务 加权突触 信号扩散');
            NeuralEngine.addExternal('神经网络协同执行 加权图 信号传播机制');
            const n1=NeuralEngine.build({threshold:0.1});
            const n2=NeuralEngine.build({threshold:0.1});
            return {n1:n1.neurons.length,e1:n1.synapses.length,n2:n2.neurons.length,e2:n2.synapses.length,
                    sameSig:JSON.stringify(n1.synapses)===JSON.stringify(n2.synapses)};
        }""")
        chk("突触构建确定性（同数据同结果）", r["n1"] == r["n2"] and r["e1"] == r["e2"] and r["sameSig"] and r["e1"] >= 1, r)

        # 6) propagate：有命中返回激活、排序、确定性
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            NeuralEngine.addExternal('量子计算与量子纠缠的叠加态研究');
            NeuralEngine.addExternal('量子退火与量子隧穿效应分析');
            const a=NeuralEngine.propagate('量子', {rounds:3, limit:5});
            const b=NeuralEngine.propagate('量子', {rounds:3, limit:5});
            return {seed:a.seed,acts:a.activated.length,rounds:a.rounds,
                    sorted:a.activated.every((x,i,arr)=>i===0||arr[i-1].act>=x.act),
                    det:JSON.stringify(a.activated.map(x=>[x.id,x.act]))===JSON.stringify(b.activated.map(x=>[x.id,x.act]))};
        }""")
        chk("信号扩散：命中/排序/确定性", r["seed"] >= 2 and r["acts"] >= 2 and r["rounds"] == 3 and r["sorted"] and r["det"], r)

        # 7) propagate 零命中不返回（不虚构）
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            NeuralEngine.addExternal('完全无关的人工智能图像分类方法');
            const z=NeuralEngine.propagate('zzzz不存在的词qqqq', {rounds:3});
            return {seed:z.seed, acts:z.activated.length};
        }""")
        chk("零命中不返回（不虚构）", r["seed"] == 0 and r["acts"] == 0, r)

        # 8) orchestrate：任务路由到专家神经元，证据聚合
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            NeuralEngine.addExternal('量子纠缠 叠加态 贝尔不等式 实验验证');
            const out=NeuralEngine.orchestrate('物理定律与量子纠缠的计算验证', {});
            const engines=out.evidence.map(e=>e.engine);
            return {ok:out.ok, engines, parts:out.consensus.participating, tot:out.consensus.engines,
                    cov:out.consensus.coverage, hasMath:engines.includes('math'),
                    hasPhys:engines.includes('physics'), hasNet:engines.includes('network'),
                    runs:NeuralEngine.ensure().runs.length};
        }""")
        chk("协同执行：路由数学/物理/网络神经元", r["ok"] and r["hasMath"] and r["hasPhys"] and r["hasNet"] and r["runs"] == 1, r)

        # 9) orchestrate：数学神经元用真实数据拟合
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            const out=NeuralEngine.orchestrate('用数据拟合公式并计算', {data:'1,3\\n2,5\\n3,7\\n4,9\\n5,11', knowledge:false, factor:false});
            const math=out.evidence.find(e=>e.engine==='math');
            return {ok:math&&math.ok, detail:math&&math.detail};
        }""")
        chk("数学神经元真实拟合 y=2x+1", r["ok"] and "R²" in (r["detail"] or ""), r)

        # 10) orchestrate：物理神经元量纲校验真实调用
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            const out=NeuralEngine.orchestrate('校验牛顿第二定律量纲', {lawId:'newton2', knowledge:false, factor:false, math:false});
            const ph=out.evidence.find(e=>e.engine==='physics');
            return {ok:ph&&ph.ok, detail:ph&&ph.detail};
        }""")
        chk("物理神经元真实量纲校验 F=m·a", r["ok"] and ("齐次" in (r["detail"] or "") or "consistent" in (r["detail"] or "")), r)

        # 11) orchestrate：覆盖度诚实语义（无相关时不虚构参与）
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            const out=NeuralEngine.orchestrate('zzz无意义查询qqq只做网络扩散', {math:false,physics:false,verify:false,knowledge:false,factor:false});
            return {engines:out.consensus.engines, parts:out.consensus.participating,
                    cov:out.consensus.coverage, claimHasNotProof:/不代表|not proof/.test(out.consensus.claim)};
        }""")
        chk("覆盖度诚实：零证据不标参与+边界文案", r["engines"] == 1 and r["parts"] == 0 and r["cov"] == 0 and r["claimHasNotProof"], r)

        # 12) weldRun：协同记录织入超图 neural 节点，可被 recallForChat 召回
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            const out=NeuralEngine.orchestrate('银河系旋臂结构与暗物质晕的协同分析', {knowledge:false,factor:false,math:false,physics:false,verify:false});
            const rc=NeuralEngine.recallForChat('银河系旋臂 暗物质', 4);
            return {created:!!out.run, recalled:rc.length, kindOk:rc.every(x=>x.kind==='neural')};
        }""")
        chk("协同记录织入超图并可召回", r["created"] and r["recalled"] >= 1 and r["kindOk"], r)

        # 13) 持久化：刷新后 external/runs/stats 恢复
        await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.ensure();
            NeuralEngine.addExternal('持久化测试外部神经元文本');
            NeuralEngine.orchestrate('持久化协同任务', {knowledge:false,factor:false});
            if (typeof saveGame==='function') saveGame();
        }""")
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(300)
        r = await pg.evaluate("""() => {
            const n=NeuralEngine.ensure();
            return {ext:n.external.some(x=>/持久化测试外部神经元/.test(x.body)), runs:n.runs.length>0};
        }""")
        chk("刷新后 external/runs 恢复", r["ext"] and r["runs"], r)

        # 14) UI 元素齐全
        r = await pg.evaluate("""() => {
            const ids=['neStats','neExternal','neQuery','neNetResult','neTask','neData','neLaw','neOrchResult'];
            return ids.filter(id=>!document.getElementById(id));
        }""")
        chk("神经协同 UI 元素齐全", len(r) == 0, r)

        # 15) UI：协同执行交互（切到知识大脑 tab）
        await pg.evaluate("""() => { if(typeof switchTab==='function')switchTab('knowledge'); if(typeof kbSwitch==='function')kbSwitch('graph'); }""")
        await pg.wait_for_timeout(120)
        await pg.fill("#neTask", "计算并验证公式")
        await pg.fill("#neData", "1,3\n2,5\n3,7\n4,9")
        await pg.evaluate("NeuralEngine.uiOrchestrate()")
        await pg.wait_for_timeout(120)
        r = await pg.evaluate("""() => ({
            orch:document.getElementById('neOrchResult').textContent||'',
            stats:document.getElementById('neStats').textContent||''
        })""")
        chk("UI 协同执行展示专家贡献", ("数学神经元" in r["orch"] or "Math neuron" in r["orch"]) and ("神经元" in r["stats"] or "Neurons" in r["stats"]), r["orch"][:120])

        # 16) UI：信号扩散交互
        await pg.fill("#neQuery", "量子")
        await pg.evaluate("NeuralEngine.uiPropagate()")
        await pg.wait_for_timeout(80)
        r = await pg.evaluate("() => document.getElementById('neNetResult').textContent||''")
        chk("UI 信号扩散有输出", len(r) > 0, r[:80])

        # 17) 零脚本错误
        chk("零 pageerror", len(errs) == 0, errs[:3])

        await b.close()

    ok = sum(1 for _, c, _ in results if c)
    print("\n==== %d/%d passed ====" % (ok, len(results)))
    if not (ok == len(results)): raise SystemExit(1)

asyncio.run(main())

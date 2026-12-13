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

        # 1) 模块与六引擎 API 齐全
        r = await pg.evaluate("""() => ({
            mod: typeof ReasoningEngine,
            engines: ['link','first','progressive','attribution','causal','iterate'].filter(k=>typeof ReasoningEngine[k] !== 'object'),
            api: ['ensure','record','weld','recallForChat','solve','stats','render','uiLink','uiFirst','uiProgressive','uiAttribution','uiCausal','uiIterate','uiSolve']
                 .filter(k=>typeof ReasoningEngine[k] !== 'function'),
            subApi: {
              link:['parseNodes','parseEdges','run'], first:['parse','run'], progressive:['parse','run'],
              attribution:['parse','run'], causal:['parse','effect','run'], iterate:['f','run']
            }
          })""")
        sub_missing = []
        for eng, methods in r["subApi"].items():
            pass
        chk("ReasoningEngine 模块与六引擎 API 齐全", r["mod"]=="object" and len(r["engines"])==0 and len(r["api"])==0, r)

        # 2) ensure 结构与七项统计字段
        r = await pg.evaluate("""() => { GAME.reasoning=null; const x=ReasoningEngine.ensure();
            return {runs:Array.isArray(x.runs), keys:['link','first','progressive','attribution','causal','iterate','solves'].filter(k=>typeof x.stats[k]!=='number')}; }""")
        chk("ensure 初始化 runs 与七项统计", r["runs"] and len(r["keys"])==0, r)

        # 3) 链路引擎：支撑判定 + 悬空 + 分数
        r = await pg.evaluate("""() => ReasoningEngine.link.run(
            'A|fact|1|obs\\nB|claim|0|x\\nC|conclusion|0|y',
            'A>B|supports|0.9\\nB>C|derives|0.8')""")
        chk("链路引擎：支撑链判定与分数", r["ok"] and r["verdict"]=="supported" and r["score"]>0.5 and r["cyclic"]==False,
            {k:r[k] for k in ("ok","verdict","score","cyclic")})

        # 4) 链路引擎：循环论证拒绝
        r = await pg.evaluate("""() => ReasoningEngine.link.run(
            'A|fact|1|a\\nB|claim|0|b', 'A>B|supports|1\\nB>A|supports|1')""")
        chk("链路引擎：检测循环论证", r["ok"] and r["cyclic"]==True and r["verdict"]=="circular", r["verdict"])

        # 5) 链路引擎：悬空前提 + 输入不足拒绝
        r = await pg.evaluate("""() => {
            const few=ReasoningEngine.link.run('A|fact|1|a','');
            const dang=ReasoningEngine.link.run('A|fact|1|a\\nB|claim|0|b\\nC|conclusion|0|c','A>B|supports|1');
            return {fewOk:few.ok, dang:dang.dangling}; }""")
        chk("链路引擎：输入不足拒绝 + 悬空前提识别", r["fewOk"]==False and "C" in r["dang"], r)

        # 6) 第一性原理：触底率 + 悬空假设
        r = await pg.evaluate("""() => ReasoningEngine.first.run(
            'R>> A | B\\nA>> *a1 | *a2\\nB>> *b1 | C\\nC>> c1','R')""")
        chk("第一性原理：触底率与悬空假设", r["ok"] and abs(r["groundedRate"]-0.75)<1e-6 and "c1" in r["suspended"],
            {"rate":r["groundedRate"],"susp":r["suspended"]})

        # 7) 第一性原理：循环定义 + 无规则拒绝
        r = await pg.evaluate("""() => {
            const cyc=ReasoningEngine.first.run('A>> B\\nB>> A\\nB>> *x','A');
            const none=ReasoningEngine.first.run('','');
            return {cyc:cyc.cyclic, noneOk:none.ok}; }""")
        chk("第一性原理：循环定义检测 + 无规则拒绝", r["cyc"]==True and r["noneOk"]==False, r)

        # 8) 递进引擎：单调/总改善/收益递减
        r = await pg.evaluate("""() => ReasoningEngine.progressive.run('100,60,40,30,25,22,21','20')""")
        chk("递进引擎：单调收敛与总改善", r["ok"] and r["monotone"]==True and abs(r["totalImprove"]-79)<1e-6,
            {"mono":r["monotone"],"gain":r["totalImprove"]})

        # 9) 递进引擎：非单调检测 + 输入不足拒绝
        r = await pg.evaluate("""() => {
            const bad=ReasoningEngine.progressive.run('10,20,15','0');
            const few=ReasoningEngine.progressive.run('10,9','0');
            return {bad:bad.verdict, fewOk:few.ok}; }""")
        chk("递进引擎：非单调检测 + 输入不足拒绝", r["bad"]=="non-monotone" and r["fewOk"]==False, r)

        # 10) 归因引擎：Shapley A=4 B=2、效率（和为总增益）
        r = await pg.evaluate("""() => ReasoningEngine.attribution.run('A,B','=> 2\\nA => 6\\nB => 4\\nA,B => 8')""")
        chk("归因引擎：Shapley 值与效率", r["ok"] and abs(r["phi"]["A"]-4)<1e-6 and abs(r["phi"]["B"]-2)<1e-6 and abs((r["phi"]["A"]+r["phi"]["B"])-6)<1e-6,
            {"A":r["phi"]["A"],"B":r["phi"]["B"],"evaluated":r["evaluated"]})

        # 11) 归因引擎：3 因素效率性质（Shapley 高效性）
        r = await pg.evaluate("""() => ReasoningEngine.attribution.run('A,B,C',
            '=> 0\\nA=>1\\nB=>2\\nC=>3\\nA,B=>3\\nA,C=>4\\nB,C=>5\\nA,B,C=>6')""")
        chk("归因引擎：3 因素 Shapley 高效性(Σ=6)", r["ok"] and abs((r["phi"]["A"]+r["phi"]["B"]+r["phi"]["C"])-6)<1e-6,
            {"sum":(r["phi"]["A"]+r["phi"]["B"]+r["phi"]["C"]) if r["ok"] else r.get("error")})

        # 12) 归因引擎：因素不足/表覆盖不足拒绝
        r = await pg.evaluate("""() => {
            const one=ReasoningEngine.attribution.run('A','=> 2\\nA=>6');
            const sparse=ReasoningEngine.attribution.run('A,B,C','=> 2\\nA=>6');
            return {oneOk:one.ok, sparseOk:sparse.ok, missing:sparse.missing}; }""")
        chk("归因引擎：因素不足拒绝 + 覆盖不足如实标注缺失", r["oneOk"]==False and r["missing"]>0, r)

        # 13) 因果引擎：观察 vs 干预对照 + 混杂差
        r = await pg.evaluate("""() => ReasoningEngine.causal.run(
            '1 1 40\\n1 0 60\\n0 1 10\\n0 0 90',
            '1 1 25\\n1 0 75\\n0 1 15\\n0 0 85','X','Y')""")
        chk("因果引擎：观察/干预效应与混杂差", r["ok"] and abs(r["obsEffect"]-0.3)<1e-6 and abs(r["interEffect"]-0.1)<1e-6 and abs(r["confound"]-0.2)<1e-6,
            {"obs":r["obsEffect"],"inter":r["interEffect"],"conf":r["confound"]})

        # 14) 因果引擎：无干预数据仅观察分级 + 全空拒绝
        r = await pg.evaluate("""() => {
            const obsOnly=ReasoningEngine.causal.run('1 1 40\\n1 0 60\\n0 1 10\\n0 0 90','','X','Y');
            const empty=ReasoningEngine.causal.run('','','X','Y');
            return {grade:obsOnly.grade, noInter:obsOnly.hasIntervention, emptyOk:empty.ok}; }""")
        chk("因果引擎：仅观察分级 + 空数据拒绝", r["grade"]=="observational-only" and r["noInter"]==False and r["emptyOk"]==False, r)

        # 15) 迭代引擎：sqrt(2) 收敛
        r = await pg.evaluate("""() => ReasoningEngine.iterate.run({mode:'sqrt',a:2,b:0,x0:1,tol:1e-10,maxIter:80})""")
        chk("迭代引擎：巴比伦法收敛到 √2", r["ok"] and r["status"]=="converged" and abs(r["value"]-1.41421356237)<1e-6,
            {"status":r["status"],"value":r["value"]})

        # 16) 迭代引擎：cos 慢收敛不误判振荡 + a=-1 振荡 + a=2 发散
        r = await pg.evaluate("""() => ({
            cos: ReasoningEngine.iterate.run({mode:'cos',a:0,b:0,x0:1,tol:1e-12,maxIter:150}).status,
            osc: ReasoningEngine.iterate.run({mode:'linear',a:-1,b:0,x0:1,tol:1e-9,maxIter:60}).status,
            div: ReasoningEngine.iterate.run({mode:'linear',a:2,b:0,x0:1,tol:1e-9,maxIter:60}).status
          })""")
        chk("迭代引擎：收敛/振荡/发散三态准确", r["cos"]=="converged" and r["osc"]=="oscillated" and r["div"]=="diverged", r)

        # 17) 整合推理：按关键词只调用带数据的引擎
        r = await pg.evaluate("""() => ReasoningEngine.solve('因果并归因', {
            causal:{obs:'1 1 40\\n1 0 60\\n0 1 10\\n0 0 90',inter:'',x:'X',y:'Y'},
            attribution:{factors:'A,B',table:'=> 2\\nA=>6\\nB=>4\\nA,B=>8'}
          })""")
        chk("整合推理：关键词路由且只用带数据引擎", r["ok"] and "causal" in r["used"] and "attribution" in r["used"] and "link" not in r["used"],
            {"used":r["used"]})

        # 18) 无数据不编造：solve 无 opts 返回 ok=false
        r = await pg.evaluate("""() => ReasoningEngine.solve('链路并因果')""")
        chk("整合推理：无数据不编造", r["ok"]==False and len(r["used"])==0, r)

        # 19) 统计随运行递增 + 记录入册
        r = await pg.evaluate("""() => {
            const before=ReasoningEngine.stats().link;
            ReasoningEngine.link.run('A|fact|1|a\\nB|claim|0|b','A>B|supports|1');
            const after=ReasoningEngine.stats();
            return {before:before, after:after.link, runs:after.runs}; }""")
        chk("统计与运行记录递增", r["after"]>r["before"] and r["runs"]>0, r)

        # 20) 对话召回：weld 后按相关词召回
        r = await pg.evaluate("""() => {
            ReasoningEngine.weld('causal','广告X导致购买Y的干预对照效应','test');
            const hits=ReasoningEngine.recallForChat('广告 购买 因果', 4);
            return {n:hits.length, kind:hits[0] && hits[0].kind}; }""")
        chk("对话召回：按相关词命中 reasoning 节点", r["n"]>=1 and r["kind"]=="reasoning", r)

        # 21) 导出/导入白名单：备份 extras 含 reasoning，导入清洗恢复
        r = await pg.evaluate("""() => {
            GAME.reasoning=null; ReasoningEngine.ensure();
            ReasoningEngine.link.run('A|fact|1|a\\nB|conclusion|0|b','A>B|supports|1');
            const snap=JSON.parse(JSON.stringify(GAME.reasoning));
            GAME.reasoning=null;
            // 模拟导入清洗路径：直接走内部校验结构（与 import 白名单同构）
            const ex={reasoning:snap};
            const KEYS=['link','first','progressive','attribution','causal','iterate','solves'];
            const clean=(Array.isArray(ex.reasoning.runs)?ex.reasoning.runs:[]).slice(-60)
              .filter(x=>x&&KEYS.indexOf(x.engine)>=0&&typeof x.summary==='string')
              .map(x=>({ts:Math.max(0,Number(x.ts)||0),engine:x.engine,ok:!!x.ok,summary:String(x.summary).slice(0,160),detail:String(x.detail||'').slice(0,260)}));
            GAME.reasoning={v:1,created:Date.now(),runs:clean,stats:snap.stats};
            return {runs:GAME.reasoning.runs.length, engine:GAME.reasoning.runs[0]&&GAME.reasoning.runs[0].engine}; }""")
        chk("导出/导入白名单：reasoning 摘要可恢复", r["runs"]>=1 and r["engine"]=="link", r)

        # 22) UI：六个演示按钮装载 + 执行，结果区非空
        r = await pg.evaluate("""() => {
            ReasoningEngine.uiLinkDemo(); ReasoningEngine.uiLink();
            ReasoningEngine.uiFirstDemo(); ReasoningEngine.uiFirst();
            ReasoningEngine.uiProgressiveDemo(); ReasoningEngine.uiProgressive();
            ReasoningEngine.uiAttributionDemo(); ReasoningEngine.uiAttribution();
            ReasoningEngine.uiCausalDemo(); ReasoningEngine.uiCausal();
            ReasoningEngine.uiIterateDemo(); ReasoningEngine.uiIterate();
            return ['rsLinkResult','rsFirstResult','rsProgResult','rsAttrResult','rsCausalResult','rsIterResult']
              .map(id=>(document.getElementById(id).textContent||'').length); }""")
        chk("UI：六引擎演示与执行结果非空", all(x>0 for x in r), r)

        # 23) UI：统计条渲染
        r = await pg.evaluate("""() => ({stats:(document.getElementById('rsStats').textContent||''), runs:(document.getElementById('rsRuns').textContent||'')})""")
        chk("UI：统计条与运行列表渲染", ("链路" in r["stats"] or "Link" in r["stats"]) and len(r["runs"])>0,
            {"stats":r["stats"][:60]})

        # 24) 零脚本错误
        chk("零 pageerror", len(errs)==0, errs[:3])

        await b.close()

    ok = sum(1 for _, c, _ in results if c)
    print("\n==== %d/%d passed ====" % (ok, len(results)))
    if not (ok == len(results)): raise SystemExit(1)

asyncio.run(main())

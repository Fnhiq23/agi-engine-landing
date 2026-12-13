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

        # 1) 模块与 API
        r = await pg.evaluate("""() => ({
            dag: typeof NeuralEngine.Dag,
            spec: Object.keys(NeuralEngine.OP_SPEC).length,
            api: ['addNode','removeNode','setArg','addEdge','removeEdge','clear','compile','execute','saveTemplate','loadTemplate','deleteTemplate','layout']
                 .filter(k=>typeof NeuralEngine.Dag[k] !== 'function')
        })""")
        chk("DagEditor 模块与 API 齐全", r["dag"] == "object" and r["spec"] >= 12 and len(r["api"]) == 0, r)

        # 2) ensure 含 dag/templates
        r = await pg.evaluate("""() => {
            GAME.neural=null; const n=NeuralEngine.Dag.ensure();
            return {nodes:Array.isArray(n.dag.nodes),edges:Array.isArray(n.dag.edges),tpls:Array.isArray(n.templates)};
        }""")
        chk("ensure 含 dag/templates", all(r.values()), r)

        # 3) OP_SPEC 声明一致（每个算子的 args/outs 齐全）
        r = await pg.evaluate("""() => {
            const bad=[];
            NeuralEngine.OPS.forEach(op=>{
              const s=NeuralEngine.OP_SPEC[op];
              if(!s||!s.args||!s.outs||!s.outs.length) bad.push(op);
            });
            return {bad:bad, ops:NeuralEngine.OPS.length};
        }""")
        chk("每个算子都有 OP_SPEC", len(r["bad"]) == 0, r)

        # 4) addNode + setArg + 上限
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.Dag.ensure();
            const a=NeuralEngine.Dag.addNode('fit');
            NeuralEngine.Dag.setArg(a.id,'data','1,3\\n2,5\\n3,7\\n4,9');
            const node=NeuralEngine.Dag.ensure().dag.nodes[0];
            const badOp=NeuralEngine.Dag.addNode('nope');
            const badArg=NeuralEngine.Dag.setArg(a.id,'nonexist',5);
            return {id:a.id, data:node.args.data, badOp:badOp.ok, badArg:badArg.ok};
        }""")
        chk("addNode/setArg 与非法算子/参数拒绝", r["id"] == "n1" and "2,5" in r["data"] and not r["badOp"] and not r["badArg"], r)

        # 5) addEdge 校验：bad field / bad arg / self edge / duplicate
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.Dag.ensure();
            const a=NeuralEngine.Dag.addNode('fit').id, b=NeuralEngine.Dag.addNode('inverse').id;
            const ok=NeuralEngine.Dag.addEdge(a,b,'model','formula');
            const dup=NeuralEngine.Dag.addEdge(a,b,'model','formula');
            const selfE=NeuralEngine.Dag.addEdge(a,a,'model','formula');
            const badField=NeuralEngine.Dag.addEdge(a,b,'NOPE','formula');
            const badArg=NeuralEngine.Dag.addEdge(a,b,'model','NOPE');
            return {ok:ok.ok, dup:!!dup.dup, self:selfE.ok, badField:badField.ok, badArg:badArg.ok,
                    count:NeuralEngine.Dag.ensure().dag.edges.length};
        }""")
        chk("addEdge 校验（自环/坏字段/坏参数拒绝，去重）", r["ok"] and r["dup"] and not r["self"] and not r["badField"] and not r["badArg"] and r["count"] == 1, r)

        # 6) compile：deps + map 正确
        r = await pg.evaluate("""() => {
            const steps=NeuralEngine.Dag.compile();
            return {n:steps.length, s0:steps[0], s1:steps[1]};
        }""")
        chk("compile 生成 deps/map", r["n"] == 2 and r["s1"]["deps"] == ["n1"] and r["s1"]["map"]["formula"] == "model", r)

        # 7) execute：自定义链数据流（fit→inverse）
        r = await pg.evaluate("""() => {
            NeuralEngine.Dag.setArg('n1','data','1,3\\n2,5\\n3,7\\n4,9');
            NeuralEngine.Dag.setArg('n2','y',11);
            const run=NeuralEngine.Dag.execute();
            const inv=run.steps.find(s=>s.id==='n2');
            return {ok:run.ok, order:run.order, succ:run.consensus.succeeded, invVal:inv.out.value, detail:inv.detail};
        }""")
        chk("execute 自定义链数据流反解 x=5", r["ok"] and r["order"] == ["n1","n2"] and abs(r["invVal"]-5) < 1e-3, r)

        # 8) 环检测：A→B→A 编译后 execute 被 chain 拒绝
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.Dag.ensure();
            const a=NeuralEngine.Dag.addNode('fit').id, b=NeuralEngine.Dag.addNode('verify').id;
            NeuralEngine.Dag.addEdge(a,b,'model','formula');
            NeuralEngine.Dag.addEdge(b,a,'r2','data'); // b->a 造环（data 是 fit 的合法参数，拓扑只看 deps）
            const run=NeuralEngine.Dag.execute();
            return {ok:run.ok, error:run.error, claim:run.consensus.claim};
        }""")
        chk("自定义 DAG 环检测拒绝", not r["ok"] and r["error"] == "cycle", r)

        # 9) 失败传播：fit 数据不足 → inverse 跳过
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.Dag.ensure();
            const a=NeuralEngine.Dag.addNode('fit').id, b=NeuralEngine.Dag.addNode('inverse').id;
            NeuralEngine.Dag.setArg(a,'data','1,3');
            NeuralEngine.Dag.setArg(b,'y',11);
            NeuralEngine.Dag.addEdge(a,b,'model','formula');
            const run=NeuralEngine.Dag.execute();
            const inv=run.steps.find(s=>s.id==='n2');
            return {fitOk:run.steps[0].ok, invSkip:inv.skipped, invVal:inv.out.value};
        }""")
        chk("失败传播不虚构", (not r["fitOk"]) and r["invSkip"] and r["invVal"] is None, r)

        # 10) 模板：保存/列表/加载/删除
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.Dag.ensure();
            const a=NeuralEngine.Dag.addNode('fit').id, b=NeuralEngine.Dag.addNode('inverse').id;
            NeuralEngine.Dag.addEdge(a,b,'model','formula');
            NeuralEngine.Dag.saveTemplate('模板A');
            const list1=NeuralEngine.Dag.ensure().templates.length;
            NeuralEngine.Dag.clear();
            const empty=NeuralEngine.Dag.ensure().dag.nodes.length;
            const tid=NeuralEngine.Dag.ensure().templates[0].id;
            const load=NeuralEngine.Dag.loadTemplate(tid);
            const afterLoad=NeuralEngine.Dag.ensure().dag.nodes.length;
            const del=NeuralEngine.Dag.deleteTemplate(tid);
            const list2=NeuralEngine.Dag.ensure().templates.length;
            return {list1, empty, loadOk:load.ok, afterLoad, delOk:del.ok, list2};
        }""")
        chk("模板保存/清空/加载/删除", r["list1"] == 1 and r["empty"] == 0 and r["loadOk"] and r["afterLoad"] == 2 and r["delOk"] and r["list2"] == 0, r)

        # 11) layout：分层坐标 + 环标记
        r = await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.Dag.ensure();
            const a=NeuralEngine.Dag.addNode('fit').id, b=NeuralEngine.Dag.addNode('inverse').id;
            NeuralEngine.Dag.addEdge(a,b,'model','formula');
            const L=NeuralEngine.Dag.layout();
            const dep={}; L.nodes.forEach(n=>dep[n.id]=n.depth);
            return {n:L.nodes.length, aDepth:dep[a], bDepth:dep[b], cycle:L.cycle, svgReady:L.edges.length};
        }""")
        chk("layout 分层布局（下游 depth 更大）", r["n"] == 2 and r["bDepth"] > r["aDepth"] and not r["cycle"] and r["svgReady"] == 1, r)

        # 12) 导出的 neural 整体含 dag/templates + 导入白名单源码存在
        with open("app.html", encoding="utf-8") as f:
            src = f.read()
        r = await pg.evaluate("""() => {
            const n=NeuralEngine.Dag.ensure();
            return {dag:Array.isArray(n.dag.nodes), tpls:Array.isArray(n.templates)};
        }""")
        wl = "cleanDag" in src and "cleanTemplates" in src and "dag: cleanDag(nt.dag)" in src
        chk("导出含 dag/templates + 导入白名单清洗存在", r["dag"] and r["tpls"] and wl, "whitelist=" + str(wl))

        # 13) 刷新持久化
        await pg.evaluate("""() => {
            GAME.neural=null; NeuralEngine.Dag.ensure();
            const a=NeuralEngine.Dag.addNode('fit').id, b=NeuralEngine.Dag.addNode('inverse').id;
            NeuralEngine.Dag.setArg(a,'data','1,3\\n2,5\\n3,7\\n4,9');
            NeuralEngine.Dag.setArg(b,'y',11);
            NeuralEngine.Dag.addEdge(a,b,'model','formula');
            NeuralEngine.Dag.saveTemplate('持久化模板');
        }""")
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(300)
        r = await pg.evaluate("""() => {
            const n=NeuralEngine.Dag.ensure();
            return {nodes:n.dag.nodes.length, edges:n.dag.edges.length, tpls:n.templates.length,
                    data:(n.dag.nodes[0]||{}).args?.data};
        }""")
        chk("刷新后 dag/templates 恢复", r["nodes"] == 2 and r["edges"] == 1 and r["tpls"] >= 1 and "2,5" in str(r["data"]), r)

        # 14) UI 元素齐全
        r = await pg.evaluate("""() => {
            const ids=['dagOp','dagFrom','dagField','dagTo','dagAs','dagNodes','dagGraph','dagResult','dagTplName','dagTplList'];
            return ids.filter(id=>!document.getElementById(id));
        }""")
        chk("DAG 编辑器 UI 元素齐全", len(r) == 0, r)

        # 15) UI：添加节点 / 连线 / 执行（切到知识大脑 tab）
        await pg.evaluate("""() => { GAME.neural=null; NeuralEngine.Dag.ensure();
            if(typeof switchTab==='function')switchTab('knowledge'); if(typeof kbSwitch==='function')kbSwitch('graph'); }""")
        await pg.wait_for_timeout(120)
        await pg.evaluate("""() => { document.getElementById('dagOp').value='fit'; NeuralEngine.uiDagAddNode(); }""")
        await pg.evaluate("""() => { document.getElementById('dagOp').value='inverse'; NeuralEngine.uiDagAddNode(); }""")
        r = await pg.evaluate("""() => document.getElementById('dagNodes').textContent||'' """)
        chk("UI 添加节点展示", "n1" in r and "n2" in r, r[:80])
        # 用 API 设参数+连线（UI 表单依赖下拉联动，直接调底层保证稳定）
        await pg.evaluate("""() => {
            NeuralEngine.Dag.setArg('n1','data','1,3\\n2,5\\n3,7\\n4,9');
            NeuralEngine.Dag.setArg('n2','y',11);
            NeuralEngine.Dag.addEdge('n1','n2','model','formula');
            NeuralEngine.uiDagExecute();
        }""")
        await pg.wait_for_timeout(100)
        r = await pg.evaluate("""() => ({res:document.getElementById('dagResult').textContent||'', graph:document.getElementById('dagGraph').innerHTML||''})""")
        chk("UI 执行展示每步 + SVG 拓扑图", ("拓扑序" in r["res"] or "Topological order" in r["res"]) and "<svg" in r["graph"], r["res"][:100] + " | svg=" + str("<svg" in r["graph"]))

        # 16) UI：模板存取
        await pg.evaluate("""() => { document.getElementById('dagTplName').value='UI模板'; NeuralEngine.uiDagSave(); }""")
        await pg.evaluate("NeuralEngine._dagRefreshTemplates()")
        r = await pg.evaluate("""() => ({opts:document.getElementById('dagTplList').options.length, res:document.getElementById('dagResult').textContent})""")
        chk("UI 模板保存并列入下拉", r["opts"] >= 1 and "UI模板" in r["res"], r)

        # 17) 零脚本错误
        chk("零 pageerror", len(errs) == 0, errs[:3])

        await b.close()

    ok = sum(1 for _, c, _ in results if c)
    print("\n==== %d/%d passed ====" % (ok, len(results)))
    if not (ok == len(results)): raise SystemExit(1)

asyncio.run(main())

import asyncio, os, json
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
        await pg.wait_for_timeout(300)

        # 0) 模块存在
        r0 = await pg.evaluate("""() => ({
            cog: typeof CognitionBase,
            math: !!(CognitionBase && CognitionBase.math && CognitionBase.math.discover),
            phys: !!(CognitionBase && CognitionBase.physics && CognitionBase.physics.laws && CognitionBase.physics.laws.length),
            ver: !!(CognitionBase && CognitionBase.verify && CognitionBase.verify.cross),
            laws: CognitionBase.physics.laws.length
        })""")
        chk("三引擎模块已加载", r0["cog"] == "object" and r0["math"] and r0["phys"] and r0["ver"], r0)
        chk("物理定律库非空(≥10)", r0["laws"] >= 10, r0["laws"])

        # 1) parsePoints 支持三种格式
        r1 = await pg.evaluate("""() => ({
            lines: CognitionBase.math.parsePoints('1,2\\n2,4\\n3,6').length,
            json: CognitionBase.math.parsePoints('[[1,2],[2,4],[3,6]]').length,
            objs: CognitionBase.math.parsePoints('[{"x":1,"y":2},{"x":2,"y":4},{"x":3,"y":6}]').length,
            junk: CognitionBase.math.parsePoints('hello\\nworld').length
        })""")
        chk("数值点解析：行/JSON数组/JSON对象", r1["lines"] == 3 and r1["json"] == 3 and r1["objs"] == 3 and r1["junk"] == 0, r1)

        # 2) 线性拟合正确 y=2x+1
        r2 = await pg.evaluate("""() => {
            const pts=[[1,3],[2,5],[3,7],[4,9],[5,11]];
            const d=CognitionBase.math.discover(pts);
            const lin=d.candidates.find(x=>x.model==='linear');
            return { best:d.best.model, a:lin.a, b:lin.b, r2:lin.r2 };
        }""")
        chk("线性拟合选出 linear 且 a≈2,b≈1,R²≈1", r2["best"] == "linear" and abs(r2["a"] - 2) < 0.01 and abs(r2["b"] - 1) < 0.01 and r2["r2"] > 0.999, r2)

        # 3) 幂律拟合 y=3x^2
        r3 = await pg.evaluate("""() => {
            const pts=[[1,3],[2,12],[3,27],[4,48],[5,75]];
            const f=CognitionBase.math.fit(pts,'power');
            return { n:f.n, a:f.a, r2:f.r2 };
        }""")
        chk("幂律拟合 n≈2,a≈3,R²≈1", abs(r3["n"] - 2) < 0.01 and abs(r3["a"] - 3) < 0.05 and r3["r2"] > 0.999, r3)

        # 4) 正反互逆：f⁻¹(f(x))≈x（线性/幂律/指数/对数）
        r4 = await pg.evaluate("""() => {
            const M=CognitionBase.math;
            const cases=[
              {model:'linear',a:2,b:1,x:4},
              {model:'power',a:3,n:2,x:4},
              {model:'exp',a:2,k:0.5,x:3},
              {model:'log',a:2,b:1,x:5}
            ];
            return cases.map(c=>{
              const f={model:c.model,a:c.a,b:c.b,n:c.n,k:c.k};
              const y=M.forward(f,c.x); const back=M.inverse(f,y);
              return {model:c.model,x:c.x,y:+y.toFixed(4),back:+back.toFixed(4),ok:Math.abs(back-c.x)<1e-6};
            });
        }""")
        chk("四种公式正反互逆 f⁻¹(f(x))≈x", all(x["ok"] for x in r4), r4)

        # 5) 验证：好数据 ok，离群数据 R² 下降
        r5 = await pg.evaluate("""() => {
            const M=CognitionBase.math;
            const f={model:'linear',a:2,b:1};
            const good=[[1,3],[2,5],[3,7],[4,9]];
            const bad=[[1,3],[2,5],[3,20],[4,9]];
            const rg=M.verify(f,good), rb=M.verify(f,bad);
            return {goodOk:rg.ok, goodR2:rg.r2, badR2:rb.r2, lower:rb.r2<rg.r2};
        }""")
        chk("验证：拟合好 ok=true，离群 R² 下降", r5["goodOk"] and r5["lower"], r5)

        # 6) 物理定律检验：F=m·a，m=2,a=3 → F=6
        r6 = await pg.evaluate("""() => {
            const r=CognitionBase.physics.check('newton2',{"m":2,"a":3},6);
            const rbad=CognitionBase.physics.check('newton2',{"m":2,"a":3},10);
            return {ok:r.ok, predict:r.predict, relErr:r.relErr, badOk:rbad.ok};
        }""")
        chk("定律检验 F=2×3=6 且吻合", r6["ok"] and abs(r6["predict"] - 6) < 1e-9, r6)
        chk("定律检验错误观测值判为偏离", r6["badOk"] is False, r6["badOk"])

        # 7) 质能方程用常量 c：E=m·c²，m=1 → ~9e16
        r7 = await pg.evaluate("""() => {
            const r=CognitionBase.physics.check('massEnergy',{"m":1},null);
            return {predict:r.predict, approx: Math.abs(r.predict-8.98755e16)<1e12};
        }""")
        chk("质能方程自动使用光速常量", r7["approx"], r7["predict"])

        # 8) 候选归纳：t² 数据 → 指数≈2，匹配自由落体
        r8 = await pg.evaluate("""() => {
            const pts=[[1,4.9],[2,19.6],[3,44.1],[4,78.4]];
            const r=CognitionBase.physics.induce(pts);
            return {ok:r.ok, exp:+r.exponent.toFixed(3), matched:r.matched, law:r.law&&r.law.id};
        }""")
        chk("幂律归纳 n≈2 匹配自由落体", r8["ok"] and abs(r8["exp"] - 2) < 0.05 and r8["matched"], r8)

        # 9) 双交叉验证：一致 / 冲突 / 数据不足
        r9 = await pg.evaluate("""() => {
            const M=CognitionBase.math, V=CognitionBase.verify;
            const f={model:'linear',a:2,b:1,expr:'y = 2·x + 1'};
            const good=[[1,3],[2,5],[3,7],[4,9]];
            const conflict=[[1,3],[2,5],[3,30],[4,50]];
            const rc=V.cross(f,good,good);
            const rf=V.cross(f,good,conflict);
            const ri=V.cross(f,good,[[1,3]]);
            return {consistent:rc.verdict, conflict:rf.verdict, insufficient:ri.verdict};
        }""")
        chk("双源一致判 consistent", r9["consistent"] == "consistent", r9["consistent"])
        chk("双源冲突判 conflict", r9["conflict"] == "conflict", r9["conflict"])
        chk("外部数据不足判 insufficient", r9["insufficient"] == "insufficient", r9["insufficient"])

        # 10) 织入超图：公式/定律/验证作为 base 节点可从 recallForChat 召回
        r10 = await pg.evaluate("""() => {
            try { localStorage.removeItem('agi_hyperpool_v1'); } catch(e){}
            HyperPool.pool=null;
            const id1=CognitionBase.weldFormula({expr:'y = 2·x + 1',axiom:'线性公理'});
            const id2=CognitionBase.weldLaw({zh:'牛顿第二定律',expr:'F = m·a',domain:'经典力学',id:'newton2'});
            const p=HyperPool.load();
            const baseNodes=Object.keys(p.functions).filter(k=>p.functions[k].base);
            const rec=CognitionBase.recallForChat('线性公式 牛顿第二定律',4);
            // 普通 recall 不应返回 base 节点（避免重复）
            const general=HyperPool.recall('线性 牛顿',8);
            const generalHasBase=general.some(g=>{
              const ids=Object.keys(p.functions).filter(k=>p.functions[k].base && p.functions[k].body.indexOf(g.body.slice(0,10))>=0);
              return ids.length>0;
            });
            return {welded:baseNodes.length, recalled:rec.length, kinds:[...new Set(rec.map(r=>r.kind))], generalHasBase};
        }""")
        chk("公式/定律织入超图(≥2 base 节点)", r10["welded"] >= 2, r10)
        chk("底座召回命中 formula/law", r10["recalled"] >= 1 and any(k in r10["kinds"] for k in ["formula", "law"]), r10)
        chk("普通知识召回不重复返回底座节点", r10["generalHasBase"] is False, r10["generalHasBase"])

        # 11) 持久化：GAME.cognition 随 saveGame 落 localStorage，刷新后恢复
        r11 = await pg.evaluate("""() => {
            const c=CognitionBase.ensure();
            c.formulas=[{model:'linear',a:2,b:1,r2:1,expr:'y = 2·x + 1',axiom:'线性',axiomEn:'linear',points:5,t:Date.now()}];
            c.lastFormula=c.formulas[0];
            saveGame();
            return {saved: (JSON.parse(localStorage.getItem('agi_game_v3')||'{}').cognition||{}).formulas?.length||0};
        }""")
        chk("三引擎数据随 saveGame 持久化", r11["saved"] >= 1, r11)
        await pg.reload(wait_until="load"); await pg.wait_for_timeout(250)
        r11b = await pg.evaluate("""() => ({
            formulas:(GAME.cognition&&GAME.cognition.formulas||[]).length,
            expr:(GAME.cognition&&GAME.cognition.lastFormula||{}).expr||''
        })""")
        chk("刷新后恢复公式", r11b["formulas"] >= 1 and "2" in r11b["expr"], r11b)

        # 12) UI 存在并可交互
        r12 = await pg.evaluate("""() => {
            const ids=['cbStats','cbData','cbResult','cbLaw','cbLawResult','cbExternal','cbVerifyResult'];
            return ids.filter(id=>!document.getElementById(id));
        }""")
        chk("三引擎 UI 元素齐全", len(r12) == 0, r12)

        # 切到知识库 → graph 子段，使 UI 可见
        await pg.evaluate("""() => { try { switchTab('knowledge'); kbSwitch('graph'); } catch(e){} }""")
        await pg.wait_for_timeout(150)

        # UI：填入数据 + 调用 UI 函数（按钮文本被 i18n 替换，直接调函数验证交互逻辑）
        await pg.fill("#cbData", "1,3\n2,5\n3,7\n4,9")
        await pg.evaluate("CognitionBase.uiDiscover()")
        await pg.wait_for_timeout(120)
        r13 = await pg.evaluate("""() => ({
            result:document.getElementById('cbResult').textContent||'',
            stats:document.getElementById('cbStats').textContent||''
        })""")
        chk("UI 拟合展示公式与 R²", "y =" in r13["result"] and "R²" in r13["result"], r13["result"][:80])
        chk("UI 统计渲染", "公式" in r13["stats"] or "Formula" in r13["stats"], r13["stats"][:80])

        # UI：正向/反解
        await pg.fill("#cbScalar", "4")
        await pg.evaluate("CognitionBase.uiForward()")
        r13b = await pg.evaluate("""() => document.getElementById('cbResult').textContent||'' """)
        chk("UI 正向 f(x) 展示", "9" in r13b or "Forward" in r13b or "正向" in r13b, r13b[:80])
        await pg.evaluate("CognitionBase.uiInverse()")
        r13c = await pg.evaluate("""() => document.getElementById('cbResult').textContent||'' """)
        chk("UI 反解 f⁻¹(y) 展示", "4" in r13c or "Inverse" in r13c or "反解" in r13c, r13c[:80])

        # UI：物理检验
        await pg.fill("#cbScalarVars", '{"m":2,"a":3}')
        await pg.fill("#cbObserved", "6")
        await pg.evaluate("CognitionBase.uiCheckLaw()")
        await pg.wait_for_timeout(120)
        r14 = await pg.evaluate("""() => document.getElementById('cbLawResult').textContent||'' """)
        chk("UI 定律检验展示算得值", "6" in r14, r14[:80])

        # UI：归纳幂律
        await pg.evaluate("CognitionBase.uiInduce()")
        r14b = await pg.evaluate("""() => document.getElementById('cbLawResult').textContent||'' """)
        chk("UI 幂律归纳展示指数", "n" in r14b or "指数" in r14b, r14b[:80])

        # UI：双交叉验证
        await pg.fill("#cbExternal", "1,3\n2,5\n3,7\n4,9")
        await pg.evaluate("CognitionBase.uiCross()")
        await pg.wait_for_timeout(120)
        r15 = await pg.evaluate("""() => document.getElementById('cbVerifyResult').textContent||'' """)
        chk("UI 双交叉验证展示判定", "一致" in r15 or "consistent" in r15 or "R²" in r15, r15[:100])

        # 16) 零脚本错误
        chk("零 pageerror", len(errs) == 0, errs[:3])

        await b.close()

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n=== {passed}/{total} passed ===")
    if passed != total:
        raise SystemExit(1)

asyncio.run(main())

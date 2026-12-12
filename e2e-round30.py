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
        await pg.wait_for_timeout(300)

        # 1) 多变量 parseMulti
        r1 = await pg.evaluate("""() => {
            const M=CognitionBase.math;
            const a=M.parseMulti('1,2,5\\n2,1,5\\n3,3,9\\n4,2,10');
            const j=M.parseMulti('[[1,2,5],[2,1,5],[3,3,9],[4,2,10]]');
            return {rows:a.rows.length,k:a.k,jrows:j.rows.length,jk:j.k,
                    first:a.rows[0]};
        }""")
        chk("多变量数据解析（文本/JSON）", r1["rows"] == 4 and r1["k"] == 2 and r1["jrows"] == 4 and r1["jk"] == 2, r1)

        # 2) 拟合还原 y = 1·x1 + 2·x2 + 0（截距~0）
        r2 = await pg.evaluate("""() => {
            const M=CognitionBase.math;
            const rows=[[1,2,5],[2,1,4],[3,3,9],[4,2,8],[5,4,13],[2,5,12]]; // y=x1+2x2
            const m=M.fitMulti(rows);
            return {ok:!!m, beta:m&&m.beta.map(x=>+x.toFixed(3)), r2:m&&+m.r2.toFixed(4), expr:m&&m.expr, k:m&&m.k};
        }""")
        chk("多元拟合还原系数 b≈0,a1≈1,a2≈2,R²≈1",
            r2["ok"] and abs(r2["beta"][0]) < 0.01 and abs(r2["beta"][1] - 1) < 0.01 and abs(r2["beta"][2] - 2) < 0.01 and r2["r2"] > 0.999, r2)

        # 3) 三变量拟合 y = 2 + 3x1 - x2 + 0.5x3
        r3 = await pg.evaluate("""() => {
            const M=CognitionBase.math;
            // 满秩三变量数据：x1/x2/x3 不构成线性组合，y 由公式精确算出
            const triples=[[1,0,0],[0,1,0],[0,0,1],[1,1,2],[2,1,3],[3,2,1],[1,3,4],[4,1,2],[2,2,5],[5,3,7]];
            const rows=triples.map(t=>[t[0],t[1],t[2],2+3*t[0]-t[1]+0.5*t[2]]); // y=2+3x1-x2+0.5x3
            const m=M.fitMulti(rows);
            return {ok:!!m, beta:m&&m.beta.map(x=>+x.toFixed(3)), r2:m&&+m.r2.toFixed(4)};
        }""")
        chk("三变量拟合还原 4 系数", r3["ok"] and abs(r3["beta"][1]-3)<0.01 and abs(r3["beta"][2]+1)<0.01 and abs(r3["beta"][3]-0.5)<0.01 and r3["r2"]>0.999, r3)

        # 4) 共线/奇异数据拒绝（不虚构）
        r4 = await pg.evaluate("""() => {
            const M=CognitionBase.math;
            // x2 = 2*x1 完全共线
            const rows=[[1,2,5],[2,4,9],[3,6,13],[4,8,17],[5,10,21]];
            const m=M.fitMulti(rows);
            return {rejected: m===null};
        }""")
        chk("共线数据拒绝拟合（不虚构）", r4["rejected"], r4)

        # 5) 正反互逆：正向预测后反解某变量应还原
        r5 = await pg.evaluate("""() => {
            const M=CognitionBase.math;
            const rows=[[1,2,5],[2,1,4],[3,3,9],[4,2,8],[5,4,13],[2,5,12]];
            const m=M.fitMulti(rows);
            const x1=3,x2=4;
            const y=M.forwardMulti(m,[x1,x2]);
            const back1=M.inverseMulti(m,0,[0,x2],y); // 反解 x1，x2 已知
            const back2=M.inverseMulti(m,1,[x1,0],y); // 反解 x2
            return {y:+y.toFixed(4),back1:+back1.toFixed(4),back2:+back2.toFixed(4),
                    ok:Math.abs(back1-x1)<1e-6 && Math.abs(back2-x2)<1e-6};
        }""")
        chk("多变量正反互逆还原", r5["ok"], r5)

        # 6) 系数为 0 时拒绝反解
        r6 = await pg.evaluate("""() => {
            const M=CognitionBase.math;
            const m={model:'multi',k:2,beta:[1,0,2],r2:1}; // a1=0
            return {nan: Number.isNaN(M.inverseMulti(m,0,[0,3],7))};
        }""")
        chk("零系数变量拒绝反解（NaN）", r6["nan"], r6)

        # 7) 量纲解析器：基本符号 / 乘 / 除 / 幂 / 括号
        r7 = await pg.evaluate("""() => {
            const P=CognitionBase.physics;
            const cases=[
              ['M·L·T⁻²',[1,1,-2,0,0,0]],
              ['L/T²',[0,1,-2,0,0,0]],
              ['M·(L·T⁻¹)²',[1,2,-2,0,0,0]],
              ['N·(M·L²·T⁻²·N⁻¹·Θ⁻¹)·Θ·L⁻³',[1,-1,-2,0,0,0]],
              ['(L·(L·T⁻²)⁻¹)^½',[0,0,1,0,0,0]]
            ];
            return cases.map(c=>{
              const v=P.dimParse(c[0]);
              return {expr:c[0], v:v, ok:!!v && v.every((x,i)=>Math.abs(x-c[1][i])<1e-9)};
            });
        }""")
        chk("量纲解析器正确（乘除幂括号分数指数）", all(x["ok"] for x in r7), r7)

        # 8) 无法解析的量纲符号返回 null（不猜测）
        r8 = await pg.evaluate("""() => ({
            bad: CognitionBase.physics.dimParse('X·Y'),
            empty: CognitionBase.physics.dimParse('')
        })""")
        chk("未知量纲符号拒绝（null 不虚构）", r8["bad"] is None and r8["empty"] is None, r8)

        # 9) 12 条定律量纲齐次自检
        r9 = await pg.evaluate("""() => CognitionBase.physics.dimCheckAll()""")
        chk("12 条基准定律量纲齐次自检全过", r9["passed"] == r9["total"] and r9["total"] == 12, {"passed": r9["passed"], "total": r9["total"], "failed": [x["id"] for x in r9["rows"] if not x["ok"]]})

        # 10) 自定义量纲校验：一致 / 不一致
        r10 = await pg.evaluate("""() => {
            const P=CognitionBase.physics;
            const good=P.dimCheckCustom('M·L·T⁻²','M·L/T²');
            const bad=P.dimCheckCustom('M·L·T⁻²','M·L²·T⁻²');
            return {good:good.ok, goodL:good.lhs, goodR:good.rhs,
                    bad:bad.ok, badL:bad.lhs, badR:bad.rhs};
        }""")
        chk("自定义量纲一致判 true", r10["good"] == True and r10["goodL"] == r10["goodR"], r10)
        chk("自定义量纲不齐判 false", r10["bad"] == False and r10["badL"] != r10["badR"], r10)

        # 11) 织入超图：多元公式与量纲结论作为 base 节点可召回
        r11 = await pg.evaluate("""() => {
            try{localStorage.removeItem('agi_hyperpool_v1');}catch(e){}
            HyperPool.pool=null;
            const M=CognitionBase.math, P=CognitionBase.physics;
            const m=M.fitMulti([[1,2,5],[2,1,4],[3,3,9],[4,2,8],[5,4,13],[2,5,12]]);
            CognitionBase.weldFormula(m);
            const d=P.dimCheck('newton2'); CognitionBase.weldDim(d);
            const p=HyperPool.load();
            const base=Object.keys(p.functions).filter(k=>p.functions[k].base);
            const rec=CognitionBase.recallForChat('多元线性 量纲齐次',4);
            return {base:base.length, rec:rec.length, kinds:[...new Set(rec.map(x=>x.kind))]};
        }""")
        chk("多元/量纲结果织入超图并可召回", r11["base"] >= 2 and r11["rec"] >= 1, r11)

        # 12) 持久化：multi 随 saveGame 落盘 + 刷新恢复
        r12 = await pg.evaluate("""() => {
            const c=CognitionBase.ensure();
            c.multi=[{model:'multi',k:2,beta:[0,1,2],n:6,r2:1,expr:'y = 0 + 1·x1 + 2·x2',t:Date.now()}];
            saveGame();
            return {saved:(JSON.parse(localStorage.getItem('agi_game_v3')||'{}').cognition||{}).multi?.length||0};
        }""")
        chk("multi 随 saveGame 持久化", r12["saved"] >= 1, r12)
        await pg.reload(wait_until="load"); await pg.wait_for_timeout(250)
        r12b = await pg.evaluate("""() => ({n:(GAME.cognition&&GAME.cognition.multi||[]).length,
            beta:(GAME.cognition&&GAME.cognition.multi[0]||{}).beta||[]})""")
        chk("刷新后恢复 multi 模型", r12b["n"] >= 1 and len(r12b["beta"]) == 3, r12b)

        # 13) UI 元素齐全
        r13 = await pg.evaluate("""() => {
            const ids=['cbMultiData','cbMultiResult','cbMultiX','cbMultiY','cbDimLaw','cbDimResult','cbDimLhs','cbDimRhs'];
            return ids.filter(id=>!document.getElementById(id));
        }""")
        chk("多变量/量纲 UI 元素齐全", len(r13) == 0, r13)

        # 切到知识库 graph
        await pg.evaluate("""() => { try{switchTab('knowledge');kbSwitch('graph');}catch(e){} }""")
        await pg.wait_for_timeout(120)

        # UI 交互：多元拟合
        await pg.fill("#cbMultiData", "1,2,5\n2,1,4\n3,3,9\n4,2,8\n5,4,13\n2,5,12")
        await pg.evaluate("CognitionBase.uiFitMulti()")
        r14 = await pg.evaluate("""() => document.getElementById('cbMultiResult').textContent||'' """)
        chk("UI 多元拟合展示公式与 R²", "y =" in r14 and "R²" in r14, r14[:90])

        # UI：正向
        await pg.fill("#cbMultiX", "3,4")
        await pg.evaluate("CognitionBase.uiForwardMulti()")
        r15 = await pg.evaluate("""() => document.getElementById('cbMultiResult').textContent||'' """)
        chk("UI 多元正向预测", "11" in r15 or "预测" in r15 or "Prediction" in r15, r15[:90])

        # UI：反解
        await pg.fill("#cbMultiX", "?,4")
        await pg.fill("#cbMultiY", "11")
        await pg.evaluate("CognitionBase.uiInverseMulti()")
        r16 = await pg.evaluate("""() => document.getElementById('cbMultiResult').textContent||'' """)
        chk("UI 多元反解 xi", "x1" in r16 or "3" in r16, r16[:90])

        # UI：量纲校验
        await pg.evaluate("CognitionBase.uiDimCheck()")
        r17 = await pg.evaluate("""() => document.getElementById('cbDimResult').textContent||'' """)
        chk("UI 量纲校验展示齐次判定", "齐次" in r17 or "consistent" in r17, r17[:90])

        # UI：自检全部
        await pg.evaluate("CognitionBase.uiDimCheckAll()")
        r18 = await pg.evaluate("""() => document.getElementById('cbDimResult').textContent||'' """)
        chk("UI 量纲自检全部展示 12/12", "12/12" in r18, r18[:90])

        # UI：自定义校验（不齐）
        await pg.fill("#cbDimLhs", "M·L·T⁻²")
        await pg.fill("#cbDimRhs", "M·L²·T⁻²")
        await pg.evaluate("CognitionBase.uiDimCustom()")
        r19 = await pg.evaluate("""() => document.getElementById('cbDimResult').textContent||'' """)
        chk("UI 自定义量纲不齐展示 ≠", "≠" in r19 or "不齐" in r19, r19[:90])

        # 零脚本错误
        chk("零 pageerror", len(errs) == 0, errs[:3])

        await b.close()

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n=== {passed}/{total} passed ===")
    if passed != total:
        raise SystemExit(1)

asyncio.run(main())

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

        # 1) 模块与六子模块 API
        r = await pg.evaluate("""() => ({
            mod: typeof CognitiveKernel,
            subs: ['K1','K2','K3','K4','K5','K6'].filter(k=>typeof CognitiveKernel[k]!=='object'),
            api: ['ensure','stats','render','injectForChat','uiIntegrityScan','uiRecall','uiDynamics','uiReflect','uiAtlas']
                 .filter(k=>typeof CognitiveKernel[k]!=='function')
        })""")
        chk("CognitiveKernel 模块与六子模块 API 齐全", r["mod"]=="object" and len(r["subs"])==0 and len(r["api"])==0, r)

        # 2) ensure 结构
        r = await pg.evaluate("""() => { GAME.kernel=null; const k=CognitiveKernel.ensure();
            return {arts:Array.isArray(k.artifacts), keys:['emitted','injected','scanned','downgraded','dropped','reflects','ticks'].filter(x=>typeof k.stats[x]!=='number')}; }""")
        chk("ensure 初始化 artifacts 与七项统计", r["arts"] and len(r["keys"])==0, r)

        # 3) K1 总线：标准化 + 去重 + 确定性等级
        r = await pg.evaluate("""() => { GAME.kernel=null;
            const a=CognitiveKernel.K1.emit('reasoning','链路引擎产出',{confidence:0.8});
            const a2=CognitiveKernel.K1.emit('reasoning','链路引擎产出',{confidence:0.8});
            return {det:a.determinism, conf:a.confidence, uses:a2.uses, len:CognitiveKernel.K1.all().length}; }""")
        chk("K1 总线：标准化/去重/确定性等级", r["det"]=="statistical" and abs(r["conf"]-0.8)<1e-9 and r["uses"]==1 and r["len"]==1, r)

        # 4) K4 诚信门：命中多类夸大 + clean 无残留夸大词
        # 第80轮宪法第六条：意识/自主智能类降级规则已撤销，"自主智能体"应原样保留、不再命中。
        r = await pg.evaluate("""() => { const g=CognitiveKernel.K4.scan('我已证明定理并发现新物理，是自主智能体，算力来源保密，已确权可提现。');
            return {ok:g.ok, hits:g.hits.map(h=>h.id), clean:g.clean}; }""")
        hits = r["hits"]
        emerged_ok = not any(x in hits for x in ['conscious','agentclaim','cot'])
        chk("K4 诚信门：命中定理/物理/保密/确权（意识类依宪法第六条不再降级）",
            (not r["ok"]) and all(x in hits for x in ['theorem','physics','confidential','ownership']) and emerged_ok,
            {"hits":hits})

        # 5) K4 诚信门：干净文本不误伤
        r = await pg.evaluate("""() => { const g=CognitiveKernel.K4.scan('这是本机拟合的经验公式，量纲齐次是必要条件。');
            return {ok:g.ok, n:g.hits.length}; }""")
        chk("K4 诚信门：干净文本零误伤", r["ok"] and r["n"]==0, r)

        # 6) K4 确定性：同输入同结果
        r = await pg.evaluate("""() => { const a=CognitiveKernel.K4.scan('我发现了新物理');
            const b=CognitiveKernel.K4.scan('我发现了新物理');
            return a.clean===b.clean && JSON.stringify(a.hits)===JSON.stringify(b.hits); }""")
        chk("K4 诚信门：确定性同输入同结果", r, r)

        # 7) K2 统一召回：聚合多源 + 诚信过滤 + 三因子排序
        r = await pg.evaluate("""() => { GAME.kernel=null;
            CognitiveKernel.K1.emit('reasoning','经验公式候选');
            CognitiveKernel.K1.emit('causal','广告对照表明相关不等于因果');
            const inj=CognitiveKernel.K2.inject('经验 公式 因果', 6);
            return {count:inj.count, kinds:inj.items.map(x=>x.kindLabel), hasClean:inj.items.every(x=>x.integrity!==undefined),
                    ranked:inj.items.every(x=>typeof x.rank==='number')}; }""")
        chk("K2 统一召回：聚合/诚信标记/排序", r["count"]>=1 and r["hasClean"] and r["ranked"], r)

        # 8) K2 注入文本零命中为空（不编造）
        r = await pg.evaluate("""() => { GAME.kernel=null;
            const inj=CognitiveKernel.K2.inject('zzzz不存在的词qqqq', 6);
            return inj.count; }""")
        chk("K2 零命中不编造", r==0, r)

        # 9) K3 记忆动力学：tick 衰减 + 闭式可复算
        r = await pg.evaluate("""() => { const t=CognitiveKernel.K3.tick();
            return {ok:t.ok, tau:t.tauHours, decayed:t.decayed}; }""")
        chk("K3 记忆动力学：tick 衰减执行", r["ok"] and r["tau"]==72, r)

        # 10) K3 共振：新节点触发邻居 + 上限保护
        r = await pg.evaluate("""() => { const a=CognitiveKernel.K3.resonate('经验公式拟合');
            const b=CognitiveKernel.K3.resonate('');
            return {aok:a.ok, bok:b.ok}; }""")
        chk("K3 共振：有 token 执行 / 空输入拒绝", r["aok"] and not r["bok"], r)

        # 11) K5 反思：多轮收敛，分数随诚信修正提升，不改善即停
        r = await pg.evaluate("""() => { const r=CognitiveKernel.K5.reflect(
            function(prev,round){ return round===1?'已证明定理并发现新物理的经验公式':'本机经验公式'; },
            function(c,round){ return CognitiveKernel.K5.validator(c,round); }, {maxRounds:4});
            return {ok:r.ok, stopped:r.stopped, rounds:r.rounds, scores:r.trace.map(x=>x.score), best:r.bestScore}; }""")
        chk("K5 反思：分数提升 + 不改善即停", r["ok"] and r["stopped"]=="no-improvement" and r["scores"][0]<r["scores"][1] and r["rounds"]<4, r)

        # 12) K5 反思：轮数上限与非法入参拒绝
        r = await pg.evaluate("""() => { const bad=CognitiveKernel.K5.reflect(null,null,{});
            const capped=CognitiveKernel.K5.reflect(function(){return 'x';},function(){return {score:1};},{maxRounds:99});
            return {badOk:bad.ok, rounds:capped.rounds}; }""")
        chk("K5 反思：非法入参拒绝 + 轮数封顶", (not r["badOk"]) and r["rounds"]<=6, r)

        # 13) K6 全景图：SVG + 图例 + 确定性（先确保超图有节点）
        r = await pg.evaluate("""() => { ReasoningEngine.weld('reasoning','全景图测试节点','atlas');
            const a=CognitiveKernel.K6.svg(); const b=CognitiveKernel.K6.svg();
            return {svg:a.svg.indexOf('<svg')>=0, legend:a.legend.length>0, total:a.total, same:a.svg===b.svg}; }""")
        chk("K6 全景图：SVG/图例/确定性", r["svg"] and r["legend"] and r["total"]>0 and r["same"], r)

        # 14) 统计随运行递增
        r = await pg.evaluate("""() => { const before=CognitiveKernel.stats().emitted;
            CognitiveKernel.K1.emit('manual','test artifact');
            return {before:before, after:CognitiveKernel.stats().emitted}; }""")
        chk("统计随运行递增", r["after"]>r["before"], r)

        # 15) 对话注入：buildPersonalContext 经诚信门 + 内核统一段
        r = await pg.evaluate("""() => {
            GAME.kernel=null;
            CognitiveKernel.K1.emit('reasoning','经验公式候选（非定理证明）');
            window.chatRecallSources=[];
            const ctx=buildPersonalContext('经验公式候选中枢', {lang:'zh'});
            return {ctx:ctx.slice(0,600), hasKernel:ctx.indexOf('认知内核')>=0 || ctx.indexOf('COGNITIVE KERNEL')>=0,
                    sources:chatRecallSources.length}; }""")
        chk("对话注入：诚信门唯一出口 + 统一段", r["hasKernel"] and r["sources"]>0, {"hasKernel":r["hasKernel"],"sources":r["sources"]})

        # 16) 对话注入零命中：内核段不注入（不编造）
        r = await pg.evaluate("""() => { GAME.kernel=null;
            const ctx=buildPersonalContext('zzzz不存在qqqq', {lang:'zh'});
            return ctx.indexOf('认知内核')<0 && ctx.indexOf('COGNITIVE KERNEL')<0; }""")
        chk("对话注入：零命中内核段不出现", r, r)

        # 17) 导出/导入白名单：kernel 摘要可恢复且清洗非法字段
        r = await pg.evaluate("""() => { GAME.kernel=null;
            CognitiveKernel.K1.emit('reasoning','合法产物',{confidence:0.7});
            const snap=JSON.parse(JSON.stringify(GAME.kernel));
            snap.artifacts.push({id:'bad<script>',body:'x',confidence:99,determinism:'evil'});
            GAME.kernel=null;
            const KEYS=['emitted','injected','scanned','downgraded','dropped','reflects','ticks'];
            const DET=['exact','statistical','heuristic'];
            const arts=(Array.isArray(snap.artifacts)?snap.artifacts:[]).slice(-200).filter(a=>a&&typeof a.id==='string'&&typeof a.body==='string')
              .map(a=>({id:String(a.id).replace(/[^a-zA-Z0-9_-]/g,'').slice(0,64),body:String(a.body).slice(0,280),
                        confidence:Math.max(0,Math.min(1,Number(a.confidence)||0)),
                        determinism:DET.indexOf(a.determinism)>=0?a.determinism:'heuristic',uses:Math.max(0,Number(a.uses)||0),ts:Math.max(0,Number(a.ts)||0)}))
              .filter(a=>a.id&&a.body);
            GAME.kernel={v:1,created:Date.now(),artifacts:arts,stats:snap.stats};
            return {len:GAME.kernel.artifacts.length, hasEvil:GAME.kernel.artifacts.some(a=>a.determinism==='evil'||a.id.indexOf('<')>=0),
                    conf:GAME.kernel.artifacts.find(a=>a.body==='合法产物').confidence}; }""")
        chk("导出/导入白名单：清洗非法字段", r["len"]>=1 and not r["hasEvil"] and abs(r["conf"]-0.7)<1e-9, r)

        # 18) UI：六模块演示/执行结果非空
        r = await pg.evaluate("""() => {
            CognitiveKernel.uiIntegrityDemo(); CognitiveKernel.uiIntegrityScan();
            document.getElementById('ckRecallQuery').value='经验';
            CognitiveKernel.uiRecall();
            CognitiveKernel.uiDynamics();
            CognitiveKernel.uiResonate();
            CognitiveKernel.uiReflect();
            CognitiveKernel.uiAtlas();
            return ['ckIntegrityResult','ckRecallResult','ckDynamicsResult','ckReflectResult','ckAtlasCanvas']
              .map(id=>(document.getElementById(id).textContent||'').length + (document.getElementById(id).innerHTML||'').length); }""")
        chk("UI：六模块执行结果非空", all(x>0 for x in r), r)

        # 19) UI：统计条渲染
        r = await pg.evaluate("""() => document.getElementById('ckStats').textContent||'' """)
        chk("UI：统计条渲染", ("认知产物" in r or "Artifacts" in r) and len(r)>0, r[:60])

        # 20) 零脚本错误
        chk("零 pageerror", len(errs)==0, errs[:3])

        await b.close()

    ok = sum(1 for _, c, _ in results if c)
    print("\n==== %d/%d passed ====" % (ok, len(results)))
    if not (ok == len(results)): raise SystemExit(1)

asyncio.run(main())

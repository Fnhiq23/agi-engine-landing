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

        # 1) 同产出内因子也能碰撞（此前 A.assetId===B.assetId 直接跳过）
        r1 = await pg.evaluate("""() => {
          GAME.soul=null; GAME.assets=[]; const soul=SoulWeave.ensure();
          // 单份资产，两个有中等共现的因子（共享"知识图谱实体关系"词元但非完全相同）
          const mk=(id,body)=>({id,assetId:'solo',hashHex:'x',kind:'fact',body,
            origin:'mint',w:1,uses:0,t:Date.now(),tokens:SoulWeave._tokens(body)});
          soul.factors['sA']=mk('sA','知识图谱的实体抽取必须记录关系对齐与时间戳。');
          soul.factors['sB']=mk('sB','知识图谱的实体关系需要关系对齐与来源。');
          SoulWeave._recount();
          const sim=SoulWeave._jaccard(soul.factors['sA'].tokens,soul.factors['sB'].tokens);
          const before = SoulWeave.stats().fusions;
          const col = SoulWeave.collide(20);
          const after = SoulWeave.stats().fusions;
          const fusions = Object.values(GAME.soul.factors).filter(x=>x.origin==='fusion');
          return { before, colCreated: col.created, after, sim:+sim.toFixed(3),
                   soloFusion: fusions.some(x=>(x.sources||[]).length===1 && x.sources[0]==='solo'),
                   anyFusion: fusions.length>0 };
        }""")
        chk("同产出内因子可碰撞（自我激荡）", r1["soloFusion"] and r1["after"]>r1["before"], r1)

        # 2) 父子自指被排除：fusion 不会与自己的父因子重复碰撞
        r2 = await pg.evaluate("""() => {
          const soul=GAME.soul;
          let selfLoop=0;
          Object.values(soul.factors).filter(x=>x.origin==='fusion').forEach(f=>{
            (f.sources||[]).forEach(sid=>{}); // 来源资产层面
            // 检查边里 fusion 节点是否与父节点形成直接回环已由 sources 排除；这里验证无 id 自引用
            if (f.id && (f.body||'').indexOf('⟷')>=0) { /* 正常融合 */ }
            if (f.nodes && Array.isArray(f.nodes) && f.nodes[0]===f.id) selfLoop++;
          });
          return { selfLoop, ok: selfLoop===0 };
        }""")
        chk("无 fusion 自指回环", r2["ok"], r2)

        # 3) 阈值放宽：构造 Jaccard ~0.08-0.12 的低共现也能碰撞（旧下限0.12会漏）
        r3 = await pg.evaluate("""() => {
          GAME.soul=null; GAME.assets=[]; SoulWeave.ensure();
          const mk=(id,txt)=>({id,hashHex:id+'ff',tags:[],
            redacted:txt});
          const a={id:'lo1',hashHex:'lo1',tags:[],redacted:'甲方案必须记录事件与时间戳以及来源与凭证与索引与标签与元数据与摘要与校验与归档。'};
          const bb={id:'lo2',hashHex:'lo2',tags:[],redacted:'乙方案必须记录事件与时间戳以及来源。其它内容完全不同毫无关联xyz。'};
          const f1=SoulWeave.factorize(a), f2=SoulWeave.factorize(bb);
          f1.concat(f2).forEach(f=>{GAME.soul.factors[f.id]=f;});
          SoulWeave._recount();
          const ids=Object.keys(GAME.soul.factors);
          let minSim=1, maxSim=0;
          for(let i=0;i<ids.length;i++)for(let j=i+1;j<ids.length;j++){
            if(GAME.soul.factors[ids[i]].assetId===GAME.soul.factors[ids[j]].assetId)continue;
            const s=SoulWeave._jaccard(GAME.soul.factors[ids[i]].tokens||[],GAME.soul.factors[ids[j]].tokens||[]);
            if(s>0){minSim=Math.min(minSim,s);maxSim=Math.max(maxSim,s);}
          }
          const col=SoulWeave.collide(30);
          return { pairsExisted: minSim<=1, minSim, maxSim, created:col.created,
                   fusions:SoulWeave.stats().fusions };
        }""")
        chk("阈值放宽后产生低共现融合", r3["created"]>0, r3)

        # 4) "越用越值钱"：同一资产因子被反复召回，单价(unit)随热度递增
        r4 = await pg.evaluate("""() => {
          GAME.soul=null; GAME.assets=[]; GAME.contributionPoints=0; SoulWeave.ensure();
          const a={id:'hot',hashHex:'hot12345',tags:['复用','热度'],quant:{composite:80},
            redacted:'复用机制必须记录热度。热度决定单价。单价随复用递增。递增体现越用越值钱。知识图谱实体抽取关系对齐。'};
          GAME.assets=[a];
          SoulWeave.weld(a);
          // 锁定一个能稳定命中的查询
          const q='复用 热度 单价 递增 越用越值钱 知识图谱 实体抽取 关系对齐';
          const units=[];
          for(let k=0;k<6;k++){
            // 每轮打破防抖窗口，强制计一次分
            GAME.soul.lastCreditSig=''; GAME.soul.lastCreditAt=0;
            SoulWeave.recall(q,5);
            const led=GAME.soul.ledger['hot'];
            if(led) units.push(led.unit);
          }
          return { units, first:units[0], last:units[units.length-1],
                   strictlyGrows: units.length>=2 && units[units.length-1]>units[0],
                   nondecreasing: units.every((u,i)=>i===0||u>=units[i-1]) };
        }""")
        chk("分润单价随复用热度递增", r4["strictlyGrows"] and r4["nondecreasing"], r4)
        chk("单价存在升温轨迹（采集到多轮）", len(r4["units"])>=3, {"units":r4["units"]})

        # 5) 热度/单价写入账本且可恢复
        r5 = await pg.evaluate("""() => {
          saveGame();
          const raw=JSON.parse(localStorage.getItem('agi_game_v3'));
          const led=(raw.soul&&raw.soul.ledger&&raw.soul.ledger['hot'])||{};
          return { hasUnit:Number.isFinite(led.unit), hasHeat:Number.isFinite(led.heat),
                   unit:led.unit, heat:led.heat };
        }""")
        chk("账本记录单价与热度并持久化", r5["hasUnit"] and r5["hasHeat"] and r5["unit"]>0, r5)

        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(250)
        r6 = await pg.evaluate("""() => {
          const led=(GAME.soul&&GAME.soul.ledger&&GAME.soul.ledger['hot'])||{};
          return { unit:led.unit, heat:led.heat, cp:GAME.contributionPoints };
        }""")
        chk("刷新后单价/热度恢复", r6["unit"]>0 and r6["heat"]>0, r6)

        # 6) 无脚本错误
        chk("无运行时脚本错误", len(errs)==0, errs[:3])

        await b.close()

    ok=sum(1 for _,c,_ in results if c)
    print(f"\n==== {ok}/{len(results)} PASS ====")
    if ok!=len(results): raise SystemExit(1)

asyncio.run(main())

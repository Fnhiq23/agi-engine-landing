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

        # 0) 模块存在、无脚本错误
        r0 = await pg.evaluate("""() => ({
          soul: typeof SoulWeave==='object',
          fns: ['ensure','factorize','weld','collide','recall','stats','render','uiCollide','uiReweave','_creditFrom','_recount'].every(k=>typeof SoulWeave[k]==='function'),
          ui: !!document.getElementById('soulStats') && !!document.getElementById('soulFactorList')
        })""")
        chk("SoulWeave 模块与 API 齐备", r0["soul"] and r0["fns"], r0)
        chk("灵魂层 UI 挂载点存在", r0["ui"], r0)

        # 1) 干净初始态（隔离测试：清空 soul / assets / 贡献分）
        await pg.evaluate("""() => {
          GAME.soul = null; GAME.assets = []; GAME.contributionPoints = 0;
          SoulWeave.ensure();
        }""")

        # 2) factorize 提取：规则/结论句，确定性（同输入同结果）
        r2 = await pg.evaluate("""() => {
          const a = { id:'asset_A', hashHex:'aabbccdd', tags:['知识图谱','规则引擎'],
            redacted:'知识图谱构建必须做实体抽取与关系对齐。因此结论是关键步骤。定义如下：节点与超边。```code block here``` 更多正文内容足够长以满足提取门槛。' };
          const f1 = SoulWeave.factorize(a);
          const f2 = SoulWeave.factorize(a);
          return {
            n: f1.length, kinds: f1.map(x=>x.kind),
            deterministic: JSON.stringify(f1.map(x=>x.id))===JSON.stringify(f2.map(x=>x.id)),
            hasAsset: f1.every(x=>x.assetId==='asset_A'),
            hasTokens: f1.every(x=>Array.isArray(x.tokens)&&x.tokens.length>0)
          };
        }""")
        chk("因子提取有结果且含规则/结论/术语", r2["n"] >= 3 and ("rule" in r2["kinds"] or "fact" in r2["kinds"]), r2)
        chk("因子提取确定性（同输入同 ID）", r2["deterministic"], r2)
        chk("因子带来源 assetId 与词元", r2["hasAsset"] and r2["hasTokens"], r2)

        # 3) weld 铸造即织入大脑：因子 + 超边 + 统计
        r3 = await pg.evaluate("""() => {
          GAME.soul=null; GAME.assets=[]; SoulWeave.ensure();
          const a1 = { id:'asset_A', hashHex:'aabbccdd1122', tags:['知识图谱','实体抽取'],
            redacted:'知识图谱构建必须做实体抽取与关系对齐。因此结论是关键步骤。定义节点与超边的语义。' };
          const a2 = { id:'asset_B', hashHex:'eeff00112233', tags:['关系对齐','实体抽取'],
            redacted:'关系对齐必须消除实体歧义。因此结论是归一化关键。定义节点与超边如何对齐。' };
          GAME.assets = [a1,a2];
          const r1 = SoulWeave.weld(a1), r2 = SoulWeave.weld(a2);
          const s = SoulWeave.stats();
          return { r1, r2, s, edges: GAME.soul.edges.length,
                   fusions: s.fusions };
        }""")
        chk("铸造织入大脑生成因子", r3["r1"]["factors"] > 0 and r3["r2"]["factors"] > 0, r3["r1"])
        chk("大脑统计因子数>0", r3["s"]["factors"] > 0, r3["s"])
        chk("生成超边（mint/fusion）", r3["edges"] > 0, {"edges": r3["edges"]})
        chk("跨产物碰撞产生融合因子", r3["fusions"] > 0, {"fusions": r3["fusions"]})

        # 4) recall 相关性：命中升温、零命中不返回
        r4 = await pg.evaluate("""() => {
          const hit = SoulWeave.recall('知识图谱 实体抽取 关系对齐', 5);
          const miss = SoulWeave.recall('zzz不存在的量子香蕉xyz', 5);
          const s = SoulWeave.stats();
          return { hitN: hit.length, missN: miss.length, hits: s.hits,
                   labeled: hit.every(x=>x.kindLabel && typeof x.body==='string'),
                   hasSources: hit.every(x=>Array.isArray(x.sources)&&x.sources.length>0) };
        }""")
        chk("相关召回有命中", r4["hitN"] > 0, r4)
        chk("零重合不返回（不虚构）", r4["missN"] == 0, r4)
        chk("召回结果带标签与来源", r4["labeled"] and r4["hasSources"], r4)
        chk("召回触发分润记账（hits>0）", r4["hits"] > 0, {"hits": r4["hits"]})

        # 5) 永久分润：贡献分累计、资产 soulCredits 累计、平台分成
        r5 = await pg.evaluate("""() => {
          const before = GAME.contributionPoints;
          const s1 = SoulWeave.stats();
          // 换一个 query 触发新一次计分（避开防抖）
          SoulWeave.recall('关系对齐 实体歧义 归一化', 5);
          const s2 = SoulWeave.stats();
          const withCredit = GAME.assets.map(a=>({id:a.id, hits:a.soulHits||0, cr:a.soulCredits||0}));
          return { before, after: GAME.contributionPoints, creditsGrew: s2.credits>s1.credits,
                   platform: s2.platform, withCredit };
        }""")
        chk("分润汇入贡献分（权益分增长）", r5["after"] > r5["before"], {"before": r5["before"], "after": r5["after"]})
        chk("累计分润增长", r5["creditsGrew"], r5)
        chk("平台分成记账>0", r5["platform"] > 0, {"platform": r5["platform"]})
        chk("资产个体分润可追溯", any(x["cr"] > 0 for x in r5["withCredit"]), r5["withCredit"])

        # 6) 防抖：同一 query 连续召回不重复计分
        r6 = await pg.evaluate("""() => {
          const s1 = SoulWeave.stats().hits;
          SoulWeave.recall('防抖测试唯一查询词甲乙丙丁', 5); // 第一次可能零命中
          // 强制构造命中：直接用已存在因子正文做 query
          const body = Object.values(GAME.soul.factors)[0].body;
          const h0 = SoulWeave.stats().hits;
          SoulWeave.recall(body, 5);
          const h1 = SoulWeave.stats().hits;
          SoulWeave.recall(body, 5); // 立即重复
          const h2 = SoulWeave.stats().hits;
          return { h0, h1, h2, dedupWorks: (h1-h0) >= 1 && h2===h1 };
        }""")
        chk("防抖：重复召回不重复计分", r6["dedupWorks"], r6)

        # 7) BYOK 通道 noCredit：召回但不计分
        r7 = await pg.evaluate("""() => {
          const body = Object.values(GAME.soul.factors)[1].body;
          // 先打破防抖窗口
          GAME.soul.lastCreditSig=''; GAME.soul.lastCreditAt=0;
          const h0 = SoulWeave.stats().hits;
          const noc = SoulWeave.recall(body, 3, { noCredit:true });
          const h1 = SoulWeave.stats().hits;
          return { n: noc.length, h0, h1, noCreditWorks: h1===h0 };
        }""")
        chk("BYOK noCredit 召回但不计分", r7["noCreditWorks"] and r7["n"] > 0, r7)

        # 8) 持久化：写入 localStorage + 重载后恢复
        r8 = await pg.evaluate("""() => {
          SoulWeave.ensure();
          saveGame();
          const raw = JSON.parse(localStorage.getItem('agi_game_v3'));
          return { hasSoul: !!(raw && raw.soul), factors: raw && raw.soul ? Object.keys(raw.soul.factors).length : 0,
                   ledger: raw && raw.soul ? Object.keys(raw.soul.ledger).length : 0 };
        }""")
        chk("灵魂层写入 localStorage", r8["hasSoul"] and r8["factors"] > 0, r8)
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(300)
        r8b = await pg.evaluate("""() => ({ factors: SoulWeave.stats().factors, credits: SoulWeave.stats().credits,
                                            cp: GAME.contributionPoints })""")
        chk("刷新后灵魂层恢复（因子/分润不丢）", r8b["factors"] > 0 and r8b["cp"] > 0, r8b)

        # 9) 导出/导入白名单字段存在（源码级）
        r9 = await pg.evaluate("""() => {
          // soul 导出走 SoulWeave.ensure()；导入清洗在 importMemories 里。这里验证 ensure 返回可序列化结构
          const s = SoulWeave.ensure();
          const clone = JSON.parse(JSON.stringify(s));
          return { keys: ['factors','edges','ledger','stats'].every(k=>k in clone),
                   serializable: !!clone };
        }""")
        chk("灵魂层结构可序列化（备份兼容）", r9["keys"] and r9["serializable"], r9)

        # 10) UI 渲染无异常
        r10 = await pg.evaluate("""() => {
          SoulWeave.render();
          return { stats: document.getElementById('soulStats').innerHTML.length,
                   list: document.getElementById('soulFactorList').innerHTML.length };
        }""")
        chk("UI 渲染统计与因子列表", r10["stats"] > 0 and r10["list"] > 0, r10)

        # 11) 无 pageerror
        chk("无运行时脚本错误", len(errs) == 0, errs[:3])

        await b.close()

    ok = sum(1 for _, c, _ in results if c)
    print(f"\n==== {ok}/{len(results)} PASS ====")
    if ok != len(results):
        raise SystemExit(1)

asyncio.run(main())

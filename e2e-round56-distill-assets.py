#!/usr/bin/env python3
# 第56轮：全网技能蒸馏资产池 E2E
import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await b.new_context()
        pg = await ctx.new_page(); errs = []; reqs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: reqs.append(r.url))
        await pg.goto(APP, wait_until="load", timeout=60000)
        await pg.wait_for_timeout(800)

        # ── A. 模块存在 + 诚实标注 + provenance 完整 ──
        a = await pg.evaluate("""()=>({
          has: typeof skillDistill!=='undefined',
          stats: typeof skillDistill!=='undefined'?skillDistill.stats():null,
          cards: typeof skillDistill!=='undefined'?skillDistill.cards().length:0
        })""")
        s = a["stats"] or {}
        chk("SkillDistill 已加载", a["has"])
        chk("蒸馏卡≥20张", a["cards"] >= 20, a["cards"])
        chk("provenance 完整率100%", s.get("allHaveProvenance") is True)
        chk("全部待核", s.get("pendingCount") == s.get("total"), (s.get("pendingCount"), s.get("total")))
        chk("零网络", s.get("localOnly") is True and s.get("network") == 0)
        chk("非权重蒸馏", s.get("isWeightDistillation") is False and s.get("needsNetwork") is False)
        chk("诚实:非接入", "未验证、非接入、非执行" in s.get("honest", ""))
        chk("诚实:全网不可穷尽", "不可穷尽" in s.get("honest", ""))
        chk("诚实:目标≠现状", "目标≠现状" in s.get("note", ""))
        chk("多来源", len(s.get("sources", {})) >= 5, len(s.get("sources", {})))

        # ── B. 每张卡 provenance 字段 + 无大段原文/端点 ──
        b1 = await pg.evaluate("""()=>{
          const cs=skillDistill.cards();
          const okProv=cs.every(c=>c.id&&c.name&&c.capability&&c.source&&c.sourceLicense&&c.asOf&&c.unverified===true);
          const sdPrefix=cs.every(c=>c.id.indexOf('sd_')===0);
          const noBody=cs.every(c=>!/(```|def |function |import |<script)/.test(c.capability));
          const noEndpoint=cs.every(c=>!/(https?:\\/\\/|workers\\.dev|groq|pollinations|openrouter)/i.test(JSON.stringify(c)));
          return {okProv,sdPrefix,noBody,noEndpoint};
        }""")
        chk("每卡 provenance 字段齐全", b1["okProv"] is True)
        chk("id 用 sd_ 前缀(与sm_隔离)", b1["sdPrefix"] is True)
        chk("不复制技能正文/代码", b1["noBody"] is True)
        chk("卡内零端点", b1["noEndpoint"] is True)

        # ── C. provenance 强制 fail-closed ──
        c = await pg.evaluate("""()=>{
          const noSrc=skillDistill.distill({name:'x',intent:'能力',license:'MIT'});
          const noLic=skillDistill.distill({name:'y',intent:'能力',repo:'some/repo'});
          const good=skillDistill.distill({name:'全新独特能力XYZ',intent:'做一件独一无二的事QWERTY',repo:'test/repo',license:'MIT'});
          return {noSrc:noSrc.ok===false&&noSrc.error==='no-provenance',
                  noLic:noLic.ok===false, good:good.ok===true&&!!good.card,
                  goodProv:good.card?!!(good.card.source&&good.card.sourceLicense&&good.card.asOf&&good.card.unverified):false};
        }""")
        chk("缺来源 fail-closed", c["noSrc"] is True)
        chk("缺许可 fail-closed", c["noLic"] is True)
        chk("合规投喂成功", c["good"] is True)
        chk("新卡 provenance 完整", c["goodProv"] is True)

        # ── D. 三层去重 ──
        d = await pg.evaluate("""()=>{
          // 重复投喂已存在的种子 → dup
          const seed=skillDistill.cards()[0];
          const dup=skillDistill.distill({name:seed.name,intent:seed.capability,repo:seed.source,license:seed.sourceLicense});
          const before=skillDistill.cards().length;
          return {dup:dup.ok===true&&dup.dup===true, unchanged:skillDistill.cards().length===before};
        }""")
        chk("重复卡被去重", d["dup"] is True)
        chk("去重不新增卡", d["unchanged"] is True)

        # ── E. 召回 O(命中) + 零命中 ──
        e = await pg.evaluate("""()=>{
          const hit=skillDistill.recall('pdf 文档 表格',4);
          const none=skillDistill.recall('zzzz不存在的词qqqq',4);
          const excl=skillDistill.recall('pdf 文档 表格',4,[hit[0]&&hit[0].card.id]);
          return {hit:hit.length,score:hit[0]?hit[0].score:0,none:none.length,
                  excluded:!(excl.some(x=>x.card.id===(hit[0]&&hit[0].card.id)))};
        }""")
        chk("相关查询有命中", e["hit"] > 0, e["hit"])
        chk("分数为正", e["score"] > 0, e["score"])
        chk("零命中不硬凑", e["none"] == 0)
        chk("exclude 生效", e["excluded"] is True)

        # ── F. 对话注入（诚实话术 + 预算封顶 + 来源卡）──
        f = await pg.evaluate("""()=>{
          chatRecallCards=[];
          const inj=skillDistill.inject('pdf 文档 表格',[],300);
          const cards=chatRecallCards.filter(c=>c.source==='distill');
          const hasHeader=inj.indexOf('蒸馏能力卡')>=0;
          const honest=inj.indexOf('非语义理解')>=0||inj.indexOf('未执行')>=0;
          const noExecute=inj.indexOf('已执行')<0&&inj.indexOf('已接入')<0;
          const capOk=inj.length<=430; // 300正文 + 头尾标记缓冲
          const none=skillDistill.inject('zzzz不存在qqq',[],300);
          const cardOk=cards.length>0&&cards.every(c=>!!c.credibility&&c.meta&&c.meta.asOf&&c.meta.source);
          return {hasHeader,honest,noExecute,capOk,len:inj.length,noneEmpty:none==='',cardOk,cardN:cards.length};
        }""")
        chk("注入含蒸馏段", f["hasHeader"] is True)
        chk("注入含诚实边界", f["honest"] is True)
        chk("注入无已执行/已接入", f["noExecute"] is True)
        chk("注入预算封顶", f["capOk"] is True, f["len"])
        chk("零命中整段不出现", f["noneEmpty"] is True)
        chk("来源卡 credibility/来源完整", f["cardOk"] is True, f["cardN"])

        # ── G. buildSkillContext 叠加蒸馏卡（两条路径共用 ctxPrefix）──
        g = await pg.evaluate("""()=>{
          const ctx=buildSkillContext('帮我处理 pdf 文档表格');
          const hasDistill=ctx.indexOf('蒸馏能力卡')>=0;
          const noLeak=ctx.indexOf('五视角')<0;
          return {hasDistill,noLeak,len:ctx.length};
        }""")
        chk("技能上下文叠加蒸馏卡", g["hasDistill"] is True)
        chk("不泄露内部指令", g["noLeak"] is True)

        # ── H. 来源卡 SRC 映射 distill 类型 ──
        h = await pg.evaluate("""()=>{
          const html=chatSourceCardsHtml([{source:'distill',type:'intent',kindLabel:'蒸馏能力卡',
            summary:'pdf处理',credibility:'公开元数据复刻',detail:'测试',meta:{asOf:'2026-12-13',source:'anthropics/skills'}}]);
          return {has:html.indexOf('蒸馏技能')>=0||html.indexOf('Distilled skill')>=0,
                  cred:html.indexOf('公开元数据复刻')>=0, esc:html.indexOf('<script')<0};
        }""")
        chk("distill 来源卡可渲染", h["has"] is True)
        chk("来源卡显示标注", h["cred"] is True)
        chk("来源卡 HTML 转义", h["esc"] is True)

        # ── I. K4 新增红线规则 + 否定豁免 ──
        i = await pg.evaluate("""()=>{
          const K=CognitiveKernel.K4;
          const rules=K.RULES.map(r=>r.id);
          const hasNew=rules.indexOf('skillaccess')>=0&&rules.indexOf('weightdistill')>=0&&rules.indexOf('skilllicensed')>=0;
          const bad=K.scan('已接入10万技能，权重蒸馏了全网');
          const good=K.scan('非权重蒸馏，未接入外部技能，公开元数据复刻');
          return {hasNew,badOk:bad&&(bad.ok===false||bad.downgraded||bad.hits>0),
                  goodOk:good&&good.ok!==false, rulesN:rules.length};
        }""")
        chk("K4 新增3条红线规则", i["hasNew"] is True, i["rulesN"])
        chk("K4 拦截夸大话术", i["badOk"] is True, i["badOk"])
        chk("K4 不误伤诚实标注", i["goodOk"] is True, i["goodOk"])

        # ── J. 蒸馏操作零主动网络请求 ──
        # 页面加载本身有项目既有的支付/模型探测请求，这里只断言"蒸馏 API 调用不新增请求"
        before = len(reqs)
        await pg.evaluate("""()=>{
          skillDistill.stats(); skillDistill.cards();
          skillDistill.recall('pdf 文档',3);
          skillDistill.inject('pdf 文档',[],300);
          skillDistill.distill({name:'网络测试ZZZ',intent:'独立能力UUU',repo:'test/net',license:'MIT'});
        }""")
        await pg.wait_for_timeout(300)
        added = reqs[before:]
        chk("蒸馏零主动网络请求", len(added) == 0, added[:3])

        # ── K. 宪法：新增代码零端点泄露 ──
        k = await pg.evaluate("""()=>{
          const html=document.documentElement.outerHTML;
          const start=html.indexOf('第90轮 · SkillDistill');
          const seg=start>=0?html.slice(start,start+30000):'';
          const banned=['api.groq.com','openrouter.ai/api','pollinations.ai','sk-','AUTH_TOKEN','workers.dev'];
          return {has:start>=0,found:banned.filter(x=>seg.indexOf(x)>=0)};
        }""")
        chk("蒸馏模块存在且无端点泄露", k["has"] and len(k["found"]) == 0, k)

        # ── L. 核心模块不覆盖旧对象 ──
        l = await pg.evaluate("""()=>({
          know: typeof knowCards!=='undefined'&&knowCards.stats().total===28,
          mesh: typeof skillMesh!=='undefined'&&skillMesh.size()>=100000,
          tech: typeof techDistill!=='undefined'&&techDistill.stats().isWeightDistillation===false,
          base: typeof BUILTIN_SKILLS!=='undefined'&&BUILTIN_SKILLS.length>=50
        })""")
        chk("knowCards 未被覆盖", l["know"] is True)
        chk("skillMesh 未被覆盖", l["mesh"] is True)
        chk("techDistill 未被覆盖", l["tech"] is True)
        chk("BUILTIN_SKILLS 未变", l["base"] is True)

        chk("全程零 pageerror", len(errs) == 0, errs[:3])
        await b.close()
    ok = sum(1 for _, c in res if c); total = len(res)
    print("\n=== %d/%d passed ===" % (ok, total))
    if ok != total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

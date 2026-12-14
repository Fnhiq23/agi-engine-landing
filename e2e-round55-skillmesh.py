#!/usr/bin/env python3
# 第55轮：技能总池规模化 SkillMesh + 多模态产物工厂 E2E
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
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000)
        await pg.wait_for_timeout(800)

        # ── A. 模块存在 + 诚实标注 ──
        a = await pg.evaluate("""()=>({
          mesh: typeof skillMesh!=='undefined'?skillMesh.stats():null,
          multi: typeof multiModal!=='undefined'?multiModal.stats():null,
          base: typeof BUILTIN_SKILLS!=='undefined'?BUILTIN_SKILLS.length:0
        })""")
        m, f = a["mesh"] or {}, a["multi"] or {}
        chk("SkillMesh 已加载", a["mesh"] is not None)
        chk("MultiModal 已加载", a["multi"] is not None)
        chk("变体规模≥10万", m.get("variants", 0) >= 100000, m.get("variants"))
        chk("BUILTIN_SKILLS 保持不变", 50 <= a["base"] <= 60, a["base"])
        chk("纯本机零网络(mesh)", m.get("localOnly") is True and m.get("network") == 0)
        chk("诚实标注:非10万独立能力", "非10万独立已验证能力" in m.get("honest", ""), m.get("honest", "")[:40])
        chk("诚实标注:非语义理解", "非语义理解" in m.get("honest", ""))
        chk("诚实标注:目标≠现状", "目标≠现状" in m.get("note", ""))
        chk("产物算子≥12", f.get("operators", 0) >= 12, f.get("operators"))
        chk("诚实标注:非文生视频", "文生视频大模型" in f.get("honest", ""))
        chk("诚实标注:话术限定", "产物算子零网络" in f.get("note", ""))

        # ── B. 变体 id 稳定唯一 / 物化 ──
        b1 = await pg.evaluate("""()=>{
          const ids=[]; for(let i=0;i<2000;i++) ids.push(skillMesh.idOf(i));
          const uniq=new Set(ids).size;
          const roundTrip=skillMesh.idxOf(skillMesh.idOf(12345))===12345;
          const badId=skillMesh.idxOf('notmesh')<0;
          const mat=skillMesh.materialize('smprc');
          return {uniq,roundTrip,badId,matOk:!!mat&&!!mat.id&&!!mat.category,kind:mat&&mat.kind};
        }""")
        chk("2000变体id唯一", b1["uniq"] == 2000, b1["uniq"])
        chk("id往返一致", b1["roundTrip"] is True)
        chk("非法id拒绝", b1["badId"] is True)
        chk("变体可物化为技能包", b1["matOk"] is True, b1["kind"])

        # ── C. 倒排召回 O(命中) + 去重 ──
        c = await pg.evaluate("""()=>{
          const hits=skillMesh.recall('代码 审查 安全',5);
          const none=skillMesh.recall('zzzz不存在的词qqqq',5);
          const excl=skillMesh.recall('代码 审查 安全',5,[hits[0]&&hits[0].id]);
          const noFirst=!excl.some(h=>h.id===(hits[0]&&hits[0].id));
          return {hits:hits.length,scores:hits.map(h=>h.score),none:none.length,
                  hasSlots:!!(hits[0]&&hits[0].slots&&hits[0].slots.domain),noFirst};
        }""")
        chk("相关查询有命中", c["hits"] > 0, c["hits"])
        chk("分数为正", all(s > 0 for s in c["scores"]), c["scores"])
        chk("零命中不硬凑", c["none"] == 0, c["none"])
        chk("命中含槽位信息", c["hasSlots"] is True)
        chk("exclude 生效", c["noFirst"] is True)

        # ── D. 产物算子：SVG 类 ──
        d = await pg.evaluate("""()=>{
          const run=(id,inp)=>multiModal.run(id,inp);
          return Promise.all([
            run('svgShape',{shape:'circle',color:'#58a6ff',size:200,label:'测试'}),
            run('svgChart',{type:'bar',rows:JSON.stringify([['A',3],['B',7],['C',5]]),title:'统计'}),
            run('frames',{frames:5,size:120,color:'#3fb950'}),
            run('hypergraphSVG',{nodes:JSON.stringify([{id:'a',w:2},{id:'b',w:3}])})
          ]).then(rs=>({
            shapeOk:rs[0].ok&&rs[0].text.indexOf('<svg')===0&&rs[0].mime==='image/svg+xml',
            chartOk:rs[1].ok&&rs[1].text.indexOf('<svg')===0&&rs[1].text.indexOf('<rect')>0,
            framesOk:rs[2].ok&&rs[2].text.indexOf('<animate')>0,
            hgOk:rs[3].ok&&rs[3].text.indexOf('<circle')>0,
            provOk:!!(rs[0].provenance&&rs[0].provenance.contentId&&rs[0].provenance.modality==='graphic')
          }));
        }""")
        chk("svgShape 产出合法SVG", d["shapeOk"] is True)
        chk("svgChart 产出柱状图", d["chartOk"] is True)
        chk("frames 产出动画帧(≠文生视频)", d["framesOk"] is True)
        chk("hypergraphSVG 产出节点图", d["hgOk"] is True)
        chk("产物带 AI 生成标识", d["provOk"] is True)

        # ── E. 产物算子：文件/代码类 ──
        e = await pg.evaluate("""()=>{
          const run=(id,inp)=>multiModal.run(id,inp);
          return Promise.all([
            run('csv',{rows:JSON.stringify([['a',1],['b',2]])}),
            run('json',{obj:{x:1,y:[1,2]}}),
            run('markdown',{md:'## 标题\\n正文',title:'报告'}),
            run('html',{body:'<p>hi</p>',title:'页'}),
            run('codeTemplate',{lang:'python',name:'add',params:'a,b'}),
            run('dataReport',{rows:JSON.stringify([['x',3],['y',5]]),title:'统计'}),
            run('textReport',{text:'第一条\\n第二条\\n第一条',title:'摘要'})
          ]).then(rs=>({
            csvOk:rs[0].ok&&rs[0].text.indexOf('a,1')>=0,
            jsonOk:rs[1].ok&&rs[1].text.indexOf('"x"')>=0,
            mdOk:rs[2].ok&&rs[2].text.indexOf('# 报告')===0,
            htmlOk:rs[3].ok&&rs[3].text.indexOf('<!DOCTYPE html>')===0,
            codeOk:rs[4].ok&&rs[4].text.indexOf('def add(')>=0&&rs[4].ext==='py',
            reportOk:rs[5].ok&&rs[5].text.indexOf('合计')>=0,
            textOk:rs[6].ok&&rs[6].text.indexOf('去重后')>=0,
            allProv:rs.every(r=>r.ok&&r.provenance&&r.provenance.contentId)
          }));
        }""")
        chk("CSV 正确", e["csvOk"] is True)
        chk("JSON 正确", e["jsonOk"] is True)
        chk("Markdown 正确", e["mdOk"] is True)
        chk("HTML 正确", e["htmlOk"] is True)
        chk("代码模板(python) 正确", e["codeOk"] is True)
        chk("数据报告 正确", e["reportOk"] is True)
        chk("抽取式文本报告 正确", e["textOk"] is True)
        chk("所有产物带标识", e["allProv"] is True)

        # ── F. 字段白名单 + 大小闸 + 未知算子 ──
        f1 = await pg.evaluate("""()=>{
          return Promise.all([
            multiModal.run('svgShape',{shape:'circle',evil:'<script>alert(1)</script>',color:'red'}),
            multiModal.run('no-such-op',{}),
            multiModal.run('json',{obj:{big:'x'.repeat(3000000)}})
          ]).then(rs=>({
            whitelist:rs[0].ok&&rs[0].text.indexOf('script')<0&&rs[0].text.indexOf('<svg')===0,
            unknown:rs[1].ok===false&&rs[1].error==='unknown-op',
            sizeGate:rs[2].ok===false&&/too-large/.test(rs[2].error||'')
          }));
        }""")
        chk("字段白名单过滤注入", f1["whitelist"] is True)
        chk("未知算子拒绝", f1["unknown"] is True)
        chk("大小闸生效", f1["sizeGate"] is True)

        # ── G. gated 产物经人授权（fail-closed）──
        g = await pg.evaluate("""async ()=>{
          // poster 是 gated；无授权环境下 openAuthGate 会 deny/超时，产物不应静默生成
          const orig=window.openAuthGate;
          window.openAuthGate=function(){ return Promise.resolve({decision:'deny'}); };
          const r=await multiModal.run('poster',{title:'测试'});
          window.openAuthGate=orig;
          return {needAuth:r.needAuth===true, ok:r.ok===false};
        }""")
        chk("gated产物授权拒绝不生成", g["needAuth"] is True and g["ok"] is True, g)

        # ── H. 对话注入：buildSkillContext 叠加扩展建议 + 不破坏原逻辑 ──
        h = await pg.evaluate("""()=>{
          const ctx=buildSkillContext('帮我做代码审查和安全检查');
          const empty=buildSkillContext('');
          return {hasHeader:ctx.indexOf('技能编排')>=0||ctx.indexOf('Skill orchestration')>=0,
                  hasMesh:ctx.indexOf('技能智能路由')>=0||ctx.indexOf('Skill intelligent routing')>=0||ctx.indexOf('可扩展技能建议')>=0||ctx.indexOf('Extendable skill')>=0,
                  honestInCtx:ctx.indexOf('非10万独立')>=0||ctx.indexOf('not 100k')>=0,
                  emptySafe:typeof empty==='string', noLeak:ctx.indexOf('五视角')<0};
        }""")
        chk("技能上下文仍生成", h["hasHeader"] is True)
        chk("叠加扩展技能建议", h["hasMesh"] is True, h["hasMesh"])
        chk("注入含诚实边界", h["honestInCtx"] is True)
        chk("零输入不抛错", h["emptySafe"] is True)
        chk("不泄露内部指令(五视角)", h["noLeak"] is True)

        # ── I. 来源卡 skill 类型 ──
        i = await pg.evaluate("""()=>{
          const html=chatSourceCardsHtml([{source:'skill',type:'intent',kindLabel:'模板技能',
            summary:'代码/审查',credibility:'本机确定性',detail:'测试',meta:{score:1.2}}]);
          return {has:html.indexOf('本机技能')>=0||html.indexOf('Local skill')>=0,
                  hasCred:html.indexOf('本机确定性')>=0, esc:html.indexOf('<script')<0};
        }""")
        chk("skill 来源卡可渲染", i["has"] is True)
        chk("来源卡显示可信度标注", i["hasCred"] is True)
        chk("来源卡 HTML 转义", i["esc"] is True)

        # ── J. 宪法：新增代码零端点泄露 ──
        j = await pg.evaluate("""()=>{
          const html=document.documentElement.outerHTML;
          const start=html.indexOf('第89轮·技能总池规模化');
          const seg=start>=0?html.slice(start,start+40000):'';
          const banned=['api.groq.com','openrouter.ai/api','pollinations.ai','sk-','AUTH_TOKEN','workers.dev'];
          return {has:start>=0,found:banned.filter(k=>seg.indexOf(k)>=0)};
        }""")
        chk("技能模块存在且无端点泄露", j["has"] and len(j["found"]) == 0, j)

        chk("全程零 pageerror", len(errs) == 0, errs[:3])
        await b.close()
    ok = sum(1 for _, c in res if c); total = len(res)
    print("\n=== %d/%d passed ===" % (ok, total))
    if ok != total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

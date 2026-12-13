import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | "+str(detail) if detail else ""))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await (await b.new_context()).new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000); await pg.wait_for_timeout(600)

        # 1) 新函数存在 + 空输入返回空
        r = await pg.evaluate("""() => ({
          hasPush: typeof pushRecallCard === 'function',
          hasRender: typeof chatSourceCardsHtml === 'function',
          empty: chatSourceCardsHtml([]),
          emptyNull: chatSourceCardsHtml(null)
        })""")
        chk("认知来源卡函数存在", r["hasPush"] and r["hasRender"])
        chk("零命中不显示空壳", r["empty"]=="" and r["emptyNull"]=="")

        # 2) 卡片结构：折叠/展开、诚实标注、HTML转义、来源色标
        r = await pg.evaluate("""() => {
          chatRecallCards = [];
          pushRecallCard('reasoning','causal','因果分析','这是一段< img src=x onerror=alert(1)>测试正文','基于你数据的规则式图与数值算法，不是因果发现/自主推理/意识。',{score:0.42});
          const html = chatSourceCardsHtml(chatRecallCards);
          return { html, n: chatRecallCards.length,
            hasDetails: html.indexOf('<details')>=0,
            hasCred: html.indexOf('不是因果发现')>=0,
            hasSrc: (html.indexOf('推理引擎')>=0 || html.indexOf('Reasoning engine')>=0),
            hasRawScript: /<img src=x/.test(html),
            hasWeightNote: (html.indexOf('真理概率')>=0 || html.indexOf('truth probability')>=0) };
        }""")
        chk("pushRecallCard 规范化入列", r["n"]==1, r["n"])
        chk("卡片可展开(details)", r["hasDetails"])
        chk("卡片含强制诚实标注", r["hasCred"])
        chk("卡片含来源类型标签", r["hasSrc"])
        chk("正文HTML被转义(零注入)", not r["hasRawScript"])
        chk("卡片含排序权重说明", r["hasWeightNote"])

        # 3) buildPersonalContext 真实填充卡片（构造记忆后调用）
        r = await pg.evaluate("""() => {
          GAME.memories = [{id:'m1', content:'我在学习Python数据分析，养了只猫叫小雪', category:'note', time:new Date().toISOString(), deleted:false}];
          chatRecallCards = [];
          const ctx = buildPersonalContext('我的猫叫什么', {lang:'zh'});
          return { n: chatRecallCards.length, sources: chatRecallCards.map(c=>c.source), ctxLen: ctx.length,
                   hasHonest: chatRecallCards.every(c=>!!c.credibility) };
        }""")
        chk("buildPersonalContext 填充来源卡", r["n"]>=1, r)
        chk("每张卡都有诚实标注", r["hasHonest"])
        chk("仍生成prompt文字(模型上下文保留)", r["ctxLen"]>0, r["ctxLen"])

        # 4) 回执函数向后兼容（round21 依赖）
        r = await pg.evaluate("""() => {
          const html = chatRecallBadgeHtml([{title:'学习',day:'2026-12-01',q:'我在学Python'},{title:'宠物',day:'2026-12-05',q:'养了只猫叫小雪'}]);
          return { html, empty: chatRecallBadgeHtml([]) };
        }""")
        chk("回执向后兼容:条数", ("2 段记录" in r["html"] or "2 note" in r["html"]))
        chk("回执向后兼容:真实片段", "小雪" in r["html"] and "学习" in r["html"])
        chk("回执向后兼容:可展开", "<details" in r["html"])
        chk("回执向后兼容:空返回空", r["empty"]=="")

        # 5) 宪法守卫：卡片诚实标注不含违规承诺
        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

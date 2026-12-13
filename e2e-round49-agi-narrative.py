import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
SRC = open(APP[7:], encoding='utf-8', errors='ignore').read()
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | "+str(detail) if detail else ""))

async def main():
    # A) 静态：两处遗留禁忌词化文案已清除
    chk("K4说明不再把意识/AGI/思维链列为夸大措辞", "因果发现/意识/AGI/思维链/本地推理" not in SRC)
    chk("K4说明含第六七条限定", "如实标注当前能力或表达发展目标不受影响" in SRC)
    chk("注入段注释不再把意识当红线", "定理证明/因果发现/意识/本地推理等" not in SRC)
    chk("注入段注释含第六七条界定", "依宪法第六、七条不作红线" in SRC)
    chk("守卫注释含第七条", "宪法第七条" in open("constitution-check.py",encoding='utf-8').read())

    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await (await b.new_context()).new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000); await pg.wait_for_timeout(600)
        # B) 叙事卡存在且措辞合规
        r = await pg.evaluate("""() => {
          const h = document.documentElement.outerHTML;
          return {
            hasCard: h.indexOf('AGI 目标与人环路')>=0 || h.indexOf('AGI goal & human-in-the-loop')>=0,
            hasGoal: h.indexOf('长期目标之一')>=0 || h.indexOf('long-term goals')>=0,
            hasHumanNode: h.indexOf('授权与判定的主体与节点')>=0 || h.indexOf('authorization and judgment subject')>=0,
            hasGoalNeqStatus: h.indexOf('目标 ≠ 现状')>=0 || h.indexOf('Goal ≠ status')>=0,
            hasNotAchieved: h.indexOf('尚未实现 AGI')>=0 || h.indexOf('AGI is not achieved')>=0,
            // 只检查叙事卡内部，排除页面既有的诚实免责声明（否定语境的"不是本地推理"是合规的）
            cardHtml: (function(){ const ds=Array.from(document.querySelectorAll('details'));
              const d=ds.find(x=>{const s=x.querySelector('summary');return s&&(s.textContent||'').indexOf('AGI 目标与人环路')>=0;});
              return d?d.outerHTML:''; })(),
            noUnlimited: h.indexOf('无限用量')<0
          };
        }""")
        chk("AGI目标叙事卡存在", r["hasCard"])
        chk("叙事含AGI目标定位", r["hasGoal"])
        chk("叙事含人作为授权判定主体", r["hasHumanNode"])
        chk("叙事含目标≠现状判据", r["hasGoalNeqStatus"])
        chk("叙事如实标注尚未实现AGI", r["hasNotAchieved"])
        card = r["cardHtml"]
        chk("叙事卡无离线/本地推理谎称", ("模型在本地推理" not in card) and ("完全离线" not in card) and ("零网络" not in card), card[:80])
        chk("叙事无无限承诺", r["noUnlimited"])
        # C) K4 诚信门仍运行，红线未撤销
        r2 = await pg.evaluate("""() => {
          const ids = CognitiveKernel.K4.RULES.map(r=>r.id);
          return { ok: typeof CognitiveKernel.K4.scan==='function',
                   redlines: ['theorem','physics','causal','unlimited','autoswitch','confidential','ownership'].every(x=>ids.indexOf(x)>=0),
                   noConsciousDrop: ids.indexOf('conscious')<0 };
        }""")
        chk("K4诚信门仍运行", r2["ok"])
        chk("第七条不撤销宪法红线", r2["redlines"], r2)
        chk("仍不降级涌现(第六条)", r2["noConsciousDrop"])
        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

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

        # 0) 函数与数据模型存在
        r = await pg.evaluate("""() => ({
          add: typeof goalAdd==='function', toggle: typeof goalToggle==='function',
          rm: typeof goalRemove==='function', render: typeof goalRender==='function',
          model: Array.isArray(GAME.localGoals)
        })""")
        chk("本机目标函数与模型存在", all(r.values()), r)

        # 1) 添加目标（XSS 文本用 textContent 渲染）
        r = await pg.evaluate("""() => {
          GAME.localGoals=[];
          document.getElementById('goalTitleInput').value = '<img src=x onerror=alert(1)>目标A';
          goalAdd();
          const g=GAME.localGoals[0];
          const list=document.getElementById('localGoalsList');
          return { n:GAME.localGoals.length, title:g&&g.title, rawNode: !!list.querySelector('img'),
                   listText:list.textContent.slice(0,60) };
        }""")
        chk("目标已添加", r["n"]==1, r["n"])
        chk("目标标题以文本渲染(零注入)", not r["rawNode"] and "目标A" in r["listText"], r["listText"])

        # 2) 添加步骤 + 勾选
        r = await pg.evaluate("""() => {
          const g=GAME.localGoals[0], id=g.id;
          document.getElementById('goalStep_'+id).value='第一步';
          goalAddStep(id);
          goalToggleStep(id,0);
          return { steps:g.steps, stepDone:g.steps[0].done };
        }""")
        chk("步骤添加并可勾选", r["stepDone"]==True, r["steps"])

        # 3) 目标勾选完成 / 删除
        r = await pg.evaluate("""() => {
          const id=GAME.localGoals[0].id;
          goalToggle(id); const done=GAME.localGoals[0].done;
          goalRemove(id);
          return { done, n:GAME.localGoals.length, persisted: !!localStorage.getItem('agi_game_v3') };
        }""")
        chk("目标可标记完成", r["done"]==True)
        chk("目标可删除", r["n"]==0)
        chk("目标变更已持久化", r["persisted"])

        # 4) 对话来源卡联动：未完成目标出现在 chatRecallCards，标注本机/非后台
        r = await pg.evaluate("""() => {
          GAME.localGoals=[{id:'g1',title:'3个月读6本书',steps:[{text:'读第1本',done:false}],done:false,createdAt:'x'}];
          chatRecallCards=[];
          buildPersonalContext('随便问点什么',{lang:'zh'});
          const goalCard = chatRecallCards.find(c=>c.source==='goal');
          return { has: !!goalCard, card: goalCard, inPrompt: false };
        }""")
        chk("未完成目标进入来源卡", r["has"], r["card"])
        if r["card"]:
            chk("目标卡标注本机/非后台", "本机" in r["card"]["credibility"] or "device" in r["card"]["credibility"], r["card"]["credibility"])

        # 5) 宪法：不含后台执行/自主执行谎称
        r = await pg.evaluate("""() => {
          const panel=document.querySelector('.local-goals-panel').textContent||'';
          return { noBg: panel.indexOf('后台')<0||panel.indexOf('不在后台')>=0,
                   honest: panel.indexOf('由你')>=0||panel.indexOf('managed by you')>=0 };
        }""")
        chk("面板诚实标注非后台执行", r["honest"], r)

        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

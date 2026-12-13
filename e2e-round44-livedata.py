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

        # 0) 活记忆函数存在
        r = await pg.evaluate("""() => ({
          toggle: typeof echoToggleEdit==='function',
          save: typeof echoSaveEdit==='function',
          del: typeof echoDelete==='function',
          editBox: !!document.getElementById('memoryEchoEditBox'),
          correctBtn: document.body.innerHTML.indexOf('核对 / 修正')>=0
        })""")
        chk("活记忆函数与UI存在", all(r.values()), r)

        # 1) 展开编辑区：用 value 填真实原文（非 innerHTML），内容正确
        r = await pg.evaluate("""() => {
          GAME.echoDismissed = false;
          GAME.memories = [{id:'live1', content:'原始记忆 <img src=x onerror=alert(1)>', category:'note', time:'2026-12-01T10:00:00Z', deleted:false}];
          renderMemoryEcho();
          const before = document.getElementById('memoryEchoCard').style.display;
          echoToggleEdit();
          const ta = document.getElementById('memoryEchoEditBox');
          return { id: echoMemoryId, before, shown: document.getElementById('memoryEchoEdit').style.display,
                   val: ta.value, hasRawNode: !!ta.querySelector('img') };
        }""")
        chk("回声卡片显示", r["before"]!="none", r["before"])
        chk("编辑区展开并填原文", r["shown"]!="none" and "原始记忆" in r["val"], r["val"][:40])
        chk("原文以value填充非DOM节点(零注入)", not r["hasRawNode"])

        # 2) 保存修正：真实写回 GAME + saveGame
        r = await pg.evaluate("""() => {
          document.getElementById('memoryEchoEditBox').value = '修正后的记忆内容';
          echoSaveEdit();
          const m = GAME.memories.find(x=>x.id==='live1');
          return { content: m && m.content, hidden: document.getElementById('memoryEchoEdit').style.display==='none',
                   persisted: !!localStorage.getItem('agi_game_v3') };
        }""")
        chk("修正写回GAME.memories", r["content"]=="修正后的记忆内容", r["content"])
        chk("修正后编辑区收起", r["hidden"])
        chk("修正已持久化到本地", r["persisted"])

        # 3) 空内容不落盘
        r = await pg.evaluate("""() => {
          echoToggleEdit();
          document.getElementById('memoryEchoEditBox').value = '   ';
          const before = GAME.memories.find(x=>x.id==='live1').content;
          echoSaveEdit();
          return { before, after: GAME.memories.find(x=>x.id==='live1').content };
        }""")
        chk("空内容不覆盖记忆", r["before"]==r["after"] and r["after"]=="修正后的记忆内容", r)

        # 4) 删除：真实移除 + saveGame
        r = await pg.evaluate("""() => {
          echoMemoryId='live1';
          echoDelete();
          return { gone: !GAME.memories.some(x=>x.id==='live1'), n: GAME.memories.length };
        }""")
        chk("删除真实移除记忆", r["gone"], r)

        # 5) 宪法：仅本机话术存在、无云端同步谎称
        r = await pg.evaluate("""() => {
          const t = (document.getElementById('memoryEchoEdit')||{}).textContent||'';
          return { local: (t.indexOf('这台设备')>=0||t.indexOf('only here')>=0||t.indexOf('your device')>=0),
                   noCloud: t.indexOf('云端')<0 && t.indexOf('cloud')<0 };
        }""")
        chk("标注仅本机生效", r["local"], r)
        chk("无云端同步谎称", r["noCloud"], r)

        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

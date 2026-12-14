#!/usr/bin/env python3
# 第77轮：恢复"内容选项"常驻可见 + 修复会话抽屉竖排。
# 用户反馈"没见：私密对话的内容选项了"——第73轮把回答下方的 7 个操作按钮
# （复制/重生成/赞踩/朗读/分享/铸造）改成"点气泡才展开"，真机上过于隐蔽=不存在。
# 另截图显示会话抽屉"我的对话"被挤成竖排：display:flex 未设 flex-direction（默认 row）。
import asyncio, os
from playwright.async_api import async_playwright
URL = "file://" + os.path.abspath("app.html")

async def main():
    res=[]
    def chk(n,c,d=""):
        res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))
    async with async_playwright() as p:
        b=await p.chromium.launch(headless=True,args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':390,'height':844})
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL,wait_until='load',timeout=60000);await pg.wait_for_timeout(400)

        # --- A. 内容选项（AI 消息操作按钮）常驻可见 ---
        await pg.evaluate("""()=>{
          showApp(); switchTab('chat');
          document.getElementById('chatEmpty').style.display='none';
          appendChatMsg('user','<p>你来自哪里</p>',new Date().toISOString(),'q','q1');
          appendChatMsg('ai','<p>我是由 AGI Engine 提供的助手。</p>',new Date().toISOString(),'a','a1');
        }""")
        await pg.wait_for_timeout(250)
        a=await pg.evaluate("""()=>{
          const m=document.querySelector('.chat-msg-ai');
          const bar=m.querySelector('.chat-msg-actions');
          const btns=[...bar.querySelectorAll('button')];
          const cs=getComputedStyle(bar);
          return {disp:cs.display, n:btns.length,
            labels:btns.map(x=>(x.textContent||'').trim()),
            allClick:btns.every(x=>!!x.getAttribute('onclick')),
            visible:btns.filter(x=>x.getBoundingClientRect().height>0).length,
            h:Math.round(btns[0].getBoundingClientRect().height)};
        }""")
        chk('A1 操作条无点击即常驻可见', a['disp']=='flex' and a['visible']==a['n'], a)
        chk('A2 七个内容操作选项齐全', a['n']>=7, a['labels'])
        chk('A3 选项按钮均可点击', a['allClick'], a['allClick'])
        chk('A4 选项保留触控尺寸>=28px', a['h']>=28, a['h'])
        # 无 ::after ⋯ 残留提示（恢复常驻后不应再有）
        aft=await pg.evaluate("()=>getComputedStyle(document.querySelector('.chat-msg-ai .demo-msg'),'::after').content")
        chk('A5 无⋯残留提示', (not aft) or aft=='none', aft)

        # --- B. 会话抽屉不竖排 ---
        await pg.evaluate("""()=>{
          if(!Array.isArray(GAME.chatSessions)||!GAME.chatSessions.length){
            GAME.chatSessions=[{id:'s1',title:'新对话',updatedAt:Date.now(),messages:[]}];
          }
          sessToggleList();
        }""")
        await pg.wait_for_timeout(150)
        d=await pg.evaluate("""()=>{
          const box=document.getElementById('sessDrawer');
          const head=box.querySelector('.sess-drawer-head');
          const strong=head.querySelector('strong');
          const hr=head.getBoundingClientRect(), sr=strong.getBoundingClientRect();
          return {disp:getComputedStyle(box).display, dir:getComputedStyle(box).flexDirection,
            strongW:Math.round(sr.width), strongH:Math.round(sr.height),
            headW:Math.round(hr.width)};
        }""")
        chk('B1 抽屉纵向排列', d['dir']=='column', d)
        # 横排时"我的对话"被压成竖条：宽<<高；修复后 宽>高
        chk('B2 我的对话标题横向正常', d['strongW']>d['strongH'], d)
        chk('B3 标题未被挤成竖排', d['strongH']<30, d)

        chk('零 pageerror', len(errs)==0, errs[:2])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n===== 第77轮: {ok}/{total} =====")
    if ok!=total: raise SystemExit(1)
asyncio.run(main())

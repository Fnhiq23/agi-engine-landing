#!/usr/bin/env python3
# 第73轮：对话区去噪 + 手机适配。
# 用户截图反馈"对话框很乱，不适配"——根因三层噪音：
#   (1) 每条 AI 消息常驻 7 个小按钮（复制/重生成/赞踩/朗读/分享/铸造），刷屏；
#   (2) 顶部 free-hint(去设置) + 本机目标面板挤占对话首屏；
#   (3) 消息头像+时间戳碎片感强。
# 方案：操作条默认收起、点气泡展开（微信/iMessage 范式）；手机端隐藏 free-hint、
#   本机目标 summary 压成一行小字；操作按钮不删（合规/导出/E2E 依赖保留）。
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
        await pg.evaluate("""()=>{
          showApp(); switchTab('chat');
          document.getElementById('chatEmpty').style.display='none';
          appendChatMsg('user','<p>你来自哪里</p>',new Date().toISOString(),'q','q1');
          appendChatMsg('ai','<p>我是由 AGI Engine 提供的助手。</p>',new Date().toISOString(),'a','a1');
        }""")
        await pg.wait_for_timeout(250)

        # 1) 操作条默认收起
        init=await pg.evaluate("""()=>{const m=document.querySelector('.chat-msg-ai');return {
          open:m.classList.contains('actions-open'),
          disp:getComputedStyle(m.querySelector('.chat-msg-actions')).display,
          btns:m.querySelectorAll('.chat-msg-actions button').length,
          hasAfter:getComputedStyle(m.querySelector('.demo-msg'),'::after').content
        }}""")
        chk('AI操作条默认隐藏', init['open'] is False and init['disp']=='none', init)
        chk('操作按钮保留在DOM(7个)', init['btns']>=7, init['btns'])
        chk('未展开有...提示', init['hasAfter'] and '⋯' in init['hasAfter'], init['hasAfter'])

        # 2) 用户消息无操作条
        um=await pg.evaluate("()=>document.querySelectorAll('.chat-msg-user .chat-msg-actions').length")
        chk('用户消息无操作条', um==0, um)

        # 3) 点按展开/收起
        await pg.evaluate("()=>document.querySelector('.chat-msg-ai .demo-msg').click()")
        await pg.wait_for_timeout(100)
        op=await pg.evaluate("()=>{const m=document.querySelector('.chat-msg-ai');return {open:m.classList.contains('actions-open'),disp:getComputedStyle(m.querySelector('.chat-msg-actions')).display}}")
        chk('点按展开操作条', op['open'] and op['disp']=='flex', op)
        await pg.evaluate("()=>document.querySelector('.chat-msg-ai .demo-msg').click()")
        await pg.wait_for_timeout(100)
        cl=await pg.evaluate("()=>{const m=document.querySelector('.chat-msg-ai');return {open:m.classList.contains('actions-open'),disp:getComputedStyle(m.querySelector('.chat-msg-actions')).display}}")
        chk('再点收起操作条', (not cl['open']) and cl['disp']=='none', cl)

        # 4) 手机端顶部收敛：free-hint 隐藏
        fh=await pg.evaluate("()=>getComputedStyle(document.querySelector('.chat-free-hint')).display")
        chk('手机端隐藏 free-hint', fh=='none', fh)

        # 5) 输入行在底部导航之上可见
        geo=await pg.evaluate("""()=>{const i=document.querySelector('.demo-chat-input-row').getBoundingClientRect();const n=document.querySelector('.bottom-nav').getBoundingClientRect();return {ib:Math.round(i.bottom),nt:Math.round(n.top)}}""")
        chk('输入行在导航之上', geo['ib']<=geo['nt'], geo)

        chk('零 pageerror', len(errs)==0, errs[:2])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n===== 第73轮: {ok}/{total} =====")
    if ok!=total: raise SystemExit(1)
asyncio.run(main())

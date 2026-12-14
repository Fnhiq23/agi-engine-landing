#!/usr/bin/env python3
# 第78轮：对话极简——(1)回答下方7按钮默认隐藏(点气泡展开)；
# (2)输入框下方工具行(工具箱/分享/技能)默认收起，点输入行 ⚙ 才展开。
# 用户反馈"隐藏7按钮，整个对话还是很乱，输入框下方那几个难看对乱"。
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
          appendChatMsg('user','<p>你好</p>',new Date().toISOString(),'q','q');
          appendChatMsg('ai','<p>这是回答内容，用于测试操作按钮默认隐藏。</p>',new Date().toISOString(),'a','a');
        }""")
        await pg.wait_for_timeout(250)

        # A. 7按钮默认隐藏 + 点气泡展开
        d0=await pg.evaluate("()=>getComputedStyle(document.querySelector('.chat-msg-ai .chat-msg-actions')).display")
        chk('A1 回答7按钮默认隐藏', d0=='none', d0)
        n=await pg.evaluate("()=>document.querySelectorAll('.chat-msg-ai .chat-msg-actions button').length")
        chk('A2 7按钮仍在DOM(功能不删)', n>=7, n)
        await pg.evaluate("()=>document.querySelector('.chat-msg-ai .demo-msg').click()")
        await pg.wait_for_timeout(120)
        d1=await pg.evaluate("()=>getComputedStyle(document.querySelector('.chat-msg-ai .chat-msg-actions')).display")
        chk('A3 点气泡展开7按钮', d1=='flex', d1)

        # B. 工具行默认收起
        t0=await pg.evaluate("""()=>({ext:getComputedStyle(document.querySelector('.chat-extras')).display,
          fab:!!document.getElementById('chatToolsFab'),
          fabDisp:document.getElementById('chatToolsFab')?getComputedStyle(document.getElementById('chatToolsFab')).display:null})""")
        chk('B1 输入下方工具行默认收起', t0['ext']=='none', t0['ext'])
        chk('B2 ⚙入口可见', t0['fab'] and t0['fabDisp']!='none', t0)
        await pg.evaluate("()=>document.getElementById('chatToolsFab').click()")
        await pg.wait_for_timeout(150)
        t1=await pg.evaluate("""()=>({ext:getComputedStyle(document.querySelector('.chat-extras')).display,
          shown:document.documentElement.classList.contains('tools-shown'),
          aria:document.getElementById('chatToolsFab').getAttribute('aria-expanded')})""")
        chk('B3 点⚙展开工具行', t1['ext']=='flex' and t1['shown'], t1)
        chk('B4 aria-expanded同步', t1['aria']=='true', t1['aria'])
        await pg.evaluate("()=>document.getElementById('chatToolsFab').click()")
        await pg.wait_for_timeout(120)
        t2=await pg.evaluate("()=>getComputedStyle(document.querySelector('.chat-extras')).display")
        chk('B5 再点⚙收起工具行', t2=='none', t2)

        # C. 布局：输入行仍在导航之上、整页不滚动
        g=await pg.evaluate("""()=>{const i=document.querySelector('.demo-chat-input-row').getBoundingClientRect();
          const n=document.querySelector('.bottom-nav').getBoundingClientRect();
          return {ib:Math.round(i.bottom),nt:Math.round(n.top),scrollH:document.documentElement.scrollHeight,vh:innerHeight}}""")
        chk('C1 输入行在导航之上', g['ib']<=g['nt']+1, g)
        chk('C2 整页不滚动', g['scrollH']<=g['vh']+2, g)

        chk('零 pageerror', len(errs)==0, errs[:2])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n===== 第78轮: {ok}/{total} =====")
    if ok!=total: raise SystemExit(1)
asyncio.run(main())

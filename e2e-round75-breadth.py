#!/usr/bin/env python3
# 第75轮：深度+广度优化。
# 深度：空状态建议 6 行竖排(309px)→2 列 grid(142px)，首屏完整可见；顶部 chrome 收敛。
# 广度：横屏矮视口(≤500px高)专项——旧版消息区被压到 16px、输入行被裁；
#       优化后隐藏空状态引导与冗余 chrome，保住消息流+输入行+工具栏全可见。
# 守卫：全部 html.chat-view + :not(.kb-open)，键盘与 tab 切换不受影响。
import asyncio, os
from playwright.async_api import async_playwright
URL = "file://" + os.path.abspath("app.html")

async def open_chat(b, w, h, with_msgs=0):
    pg=await b.new_page(viewport={'width':w,'height':h})
    errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.goto(URL,wait_until='load',timeout=60000);await pg.wait_for_timeout(400)
    await pg.evaluate("()=>{showApp();switchTab('chat');}")
    if with_msgs:
        await pg.evaluate("""(n)=>{document.getElementById('chatEmpty').style.display='none';
          for(let i=0;i<n;i++){
            appendChatMsg('user','<p>问题'+(i+1)+'</p>',new Date().toISOString(),'q'+i,'q'+i);
            appendChatMsg('ai','<p>回答内容'+(i+1)+'，用于验证消息区可滚动与输入行可见。</p>',new Date().toISOString(),'a'+i,'a'+i);
          }}""",with_msgs)
    await pg.wait_for_timeout(200)
    return pg,errs

async def main():
    res=[]
    def chk(n,c,d=""):
        res.append((n,bool(c)));print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))
    async with async_playwright() as p:
        b=await p.chromium.launch(headless=True,args=['--no-sandbox'])

        # ── 竖屏 iPhone 空状态 ──
        pg,errs=await open_chat(b,390,844)
        s=await pg.evaluate("""()=>{const g=getComputedStyle(document.querySelector('.chat-suggestions'));const r=document.querySelector('.chat-suggestions').getBoundingClientRect();const e=document.getElementById('chatEmpty').getBoundingClientRect();const row=document.querySelector('.demo-chat-input-row').getBoundingClientRect();return {disp:g.display,cols:g.gridTemplateColumns,h:Math.round(r.height),emptyB:Math.round(e.bottom),rowT:Math.round(row.top)}}""")
        chk('空状态建议为grid', s['disp']=='grid', s['disp'])
        chk('建议2列布局', len(s['cols'].split())==2, s['cols'])
        chk('建议高度大幅收缩(<200)', s['h']<200, s['h'])
        chk('空状态不压输入行', s['emptyB']<=s['rowT']+2, f"empty.b={s['emptyB']} row.t={s['rowT']}")
        chk('竖屏零报错', len(errs)==0, errs[:2])
        await pg.close()

        # ── 横屏 iPhone 空状态 ──
        pg,errs=await open_chat(b,844,390)
        s=await pg.evaluate("""()=>{const e=document.getElementById('chatEmpty'),row=document.querySelector('.demo-chat-input-row'),ext=document.querySelector('.chat-extras');return {emptyDisp:getComputedStyle(e).display,rowT:Math.round(row.getBoundingClientRect().top),rowB:Math.round(row.getBoundingClientRect().bottom),extB:Math.round(ext.getBoundingClientRect().bottom),vh:innerHeight,scrollH:document.documentElement.scrollHeight}}""")
        chk('横屏空状态引导隐藏', s['emptyDisp']=='none', s['emptyDisp'])
        chk('横屏输入行完整可见', s['rowB']<=s['vh'] and s['rowB']>s['rowT'], f"row={s['rowT']}-{s['rowB']} vh={s['vh']}")
        chk('横屏工具行不超视口', s['extB']<=s['vh'], f"ext.b={s['extB']} vh={s['vh']}")
        chk('横屏整页不滚动', s['scrollH']<=s['vh']+2, f"scrollH={s['scrollH']}")
        chk('横屏零报错', len(errs)==0, errs[:2])
        await pg.close()

        # ── 横屏有对话 ──
        pg,errs=await open_chat(b,844,390,with_msgs=4)
        s=await pg.evaluate("""()=>{const his=document.querySelector('.demo-chat'),row=document.querySelector('.demo-chat-input-row'),ext=document.querySelector('.chat-extras');return {histH:Math.round(his.getBoundingClientRect().height),histOv:getComputedStyle(his).overflowY,rowB:Math.round(row.getBoundingClientRect().bottom),extB:Math.round(ext.getBoundingClientRect().bottom),vh:innerHeight}}""")
        chk('横屏消息区>60px', s['histH']>60, s['histH'])
        chk('横屏消息区可滚动', s['histOv']=='auto', s['histOv'])
        chk('横屏对话输入行可见', s['rowB']<=s['vh'] and s['rowB']>0, f"row.b={s['rowB']}")
        chk('横屏对话工具行可见', s['extB']<=s['vh'], f"ext.b={s['extB']}")
        chk('横屏对话零报错', len(errs)==0, errs[:2])
        await pg.close()

        # ── 小屏 SE ──
        pg,errs=await open_chat(b,375,667,with_msgs=2)
        s=await pg.evaluate("""()=>{const his=document.querySelector('.demo-chat'),row=document.querySelector('.demo-chat-input-row'),nav=document.querySelector('.bottom-nav');return {histH:Math.round(his.getBoundingClientRect().height),rowB:Math.round(row.getBoundingClientRect().bottom),navT:Math.round(nav.getBoundingClientRect().top),scrollH:document.documentElement.scrollHeight,vh:innerHeight}}""")
        chk('SE消息区>200px', s['histH']>200, s['histH'])
        chk('SE输入行在导航之上', s['rowB']<=s['navT']+1, f"row.b={s['rowB']} nav.t={s['navT']}")
        chk('SE整页不滚动', s['scrollH']<=s['vh']+2, f"scrollH={s['scrollH']}")
        chk('SE零报错', len(errs)==0, errs[:2])
        await pg.close()

        # ── 键盘守卫 ──
        pg,errs=await open_chat(b,390,844,with_msgs=2)
        await pg.evaluate("""()=>{Object.defineProperty(window.visualViewport,'height',{configurable:true,get:()=>844});Object.defineProperty(window.visualViewport,'offsetTop',{configurable:true,get:()=>0});window.visualViewport.dispatchEvent(new Event('resize'));}""")
        await pg.wait_for_timeout(80)
        await pg.evaluate("""()=>{Object.defineProperty(window,'innerHeight',{configurable:true,get:()=>508});Object.defineProperty(window.visualViewport,'height',{configurable:true,get:()=>508});window.visualViewport.dispatchEvent(new Event('resize'));}""")
        await pg.wait_for_timeout(160)
        kb=await pg.evaluate("""()=>({kb:document.documentElement.classList.contains('kb-open'),nav:getComputedStyle(document.querySelector('.bottom-nav')).display,row:getComputedStyle(document.querySelector('.demo-chat-input-row')).position})""")
        chk('键盘守卫:kb-open生效', kb['kb'], kb)
        chk('键盘守卫:导航隐藏', kb['nav']=='none', kb['nav'])
        chk('键盘守卫:输入行fixed', kb['row']=='fixed', kb['row'])
        await pg.close()
        await b.close()
    ok=sum(1 for _,c in res if c);total=len(res)
    print(f"\n===== 第75轮: {ok}/{total} =====")
    if ok!=total:raise SystemExit(1)
asyncio.run(main())

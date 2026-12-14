#!/usr/bin/env python3
# 第74轮：对话页第一性原理重构——单一视口自洽（single-viewport app shell）。
# 根因：#screen-app 用 min-height:100dvh + 双层滚动容器，内容把页撑到 >视口，
#       工具行钻到固定导航下、整页可滚动；三段 CSS 反复 !important 覆盖不可预测。
# 方案：chat tab 激活挂 html.chat-view，锁 #screen-app=100dvh、flex 列，唯一滚动容器
#       是 .demo-chat；输入行+工具行 flex 吸底；全部带 :not(.kb-open) 守卫不干扰键盘。
#       工具行手机端单行化，把垂直空间还给消息区。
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
          for(let i=0;i<8;i++){
            appendChatMsg('user','<p>问题'+(i+1)+'：帮我总结工作</p>',new Date().toISOString(),'q'+i,'q'+i);
            appendChatMsg('ai','<p>回答'+(i+1)+'，一段足够长的文字用于占满气泡并验证消息区是唯一滚动容器。</p>',new Date().toISOString(),'a'+i,'a'+i);
          }
        }""")
        await pg.wait_for_timeout(300)

        g=await pg.evaluate("""()=>{
          const q=s=>document.querySelector(s);
          const R=s=>{const e=q(s);if(!e)return null;const r=e.getBoundingClientRect();return {t:Math.round(r.top),b:Math.round(r.bottom),h:Math.round(r.height),ov:getComputedStyle(e).overflowY}};
          return {
            vh:window.innerHeight, scrollH:document.documentElement.scrollHeight,
            chatView:document.documentElement.classList.contains('chat-view'),
            screen:R('#screen-app'), main:R('.main-content'), stage:R('.chat-stage'),
            history:R('.demo-chat'), input:R('.demo-chat-input-row'),
            extras:R('.chat-extras'), nav:R('.bottom-nav'),
            extKids:[...q('.chat-extras').children].map(e=>Math.round(e.getBoundingClientRect().top))
          };
        }""")

        chk('chat-view class 已挂载', g['chatView'])
        chk('页面锁定一屏(scrollH<=vh)', g['scrollH']<=g['vh']+2, f"scrollH={g['scrollH']} vh={g['vh']}")
        chk('#screen-app 锁满视口', abs(g['screen']['h']-g['vh'])<=2 and g['screen']['ov']=='hidden', g['screen'])
        chk('消息区是滚动容器', g['history']['ov']=='auto', g['history']['ov'])
        chk('输入行在导航之上', g['input']['b']<=g['nav']['t']+1, f"input.b={g['input']['b']} nav.t={g['nav']['t']}")
        chk('工具行在导航之上', g['extras']['b']<=g['nav']['t']+1, f"extras.b={g['extras']['b']} nav.t={g['nav']['t']}")
        chk('工具行单行化(高<=50)', g['extras']['h']<=50, g['extras']['h'])
        chk('工具行子元素同排', len(set(g['extKids']))==1, g['extKids'])
        chk('消息区获得充足高度(>=380)', g['history']['h']>=380, g['history']['h'])
        chk('零 pageerror', len(errs)==0, errs[:2])

        # 键盘场景守卫：kb-open 时 chat-view 的锁屏规则必须让位
        await pg.evaluate("""()=>{
          const vv=window.visualViewport;
          Object.defineProperty(window.visualViewport,'height',{configurable:true,get:()=>844});
          Object.defineProperty(window.visualViewport,'offsetTop',{configurable:true,get:()=>0});
          vv.dispatchEvent(new Event('resize'));
        }""")
        await pg.wait_for_timeout(100)
        await pg.evaluate("""()=>{
          Object.defineProperty(window,'innerHeight',{configurable:true,get:()=>508});
          Object.defineProperty(window.visualViewport,'height',{configurable:true,get:()=>508});
          window.visualViewport.dispatchEvent(new Event('resize'));
        }""")
        await pg.wait_for_timeout(180)
        kb=await pg.evaluate("""()=>({
          kbOpen:document.documentElement.classList.contains('kb-open'),
          nav:getComputedStyle(document.querySelector('.bottom-nav')).display,
          rowPos:getComputedStyle(document.querySelector('.demo-chat-input-row')).position
        })""")
        chk('键盘弹起 kb-open 生效', kb['kbOpen'], kb)
        chk('键盘时导航隐藏', kb['nav']=='none', kb['nav'])
        chk('键盘时输入行 fixed', kb['rowPos']=='fixed', kb['rowPos'])

        # 离开 chat tab：chat-view 应移除，其他 tab 不受影响
        await pg.evaluate("""()=>{
          document.documentElement.classList.remove('kb-open');
          switchTab('home');
        }""")
        await pg.wait_for_timeout(80)
        left=await pg.evaluate("""()=>({
          chatView:document.documentElement.classList.contains('chat-view'),
          appH:Math.round(document.getElementById('screen-app').getBoundingClientRect().height),
          homeOv:getComputedStyle(document.getElementById('tab-home')).overflowY
        })""")
        chk('离开chat移除chat-view', left['chatView'] is False, left)
        chk('离开chat后app高度不再锁死', left['appH']>g['vh'], f"appH={left['appH']}")

        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n===== 第74轮: {ok}/{total} =====")
    if ok!=total: raise SystemExit(1)
asyncio.run(main())

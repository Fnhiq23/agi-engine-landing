#!/usr/bin/env python3
# 第72轮：移动端软键盘弹起——输入框不消失、自动适配可见区（真机反复失效根因修复）。
# 第71轮用 innerHeight - vv.height - offsetTop 判定，真机上两处失效：
#   (a) iOS 把可视视口滚动补偿(offsetTop 增大)，差值被抵消成 0；
#   (b) 独立 PWA 键盘弹起时 innerHeight 同步缩小，差值≈0。
# 第72轮改为：键盘占位 = 无键盘可视高度基准(vvBaseH) - 当前 vv.height；
#   输入行 bottom = innerHeight - offsetTop - vv.height（fixed 相对 layout 视口），
#   三种场景输入行都落在可视区底（键盘正上方）。
import asyncio, os
from playwright.async_api import async_playwright

URL = "file://" + os.path.abspath("app.html")

async def enter_chat(pg):
    await pg.evaluate("""() => {
      document.querySelectorAll('.screen').forEach(s=>{s.classList.remove('active');s.style.display='none'});
      const app=document.getElementById('screen-app'); app.style.display='flex'; app.classList.add('active');
      document.querySelectorAll('.tab-panel').forEach(t=>{t.classList.remove('active');t.style.display='none'});
      const chat=document.getElementById('tab-chat'); chat.style.display='block'; chat.classList.add('active');
      for(let i=0;i<3;i++) appendChatMsg('ai','<p>测试消息'+i+'</p>',new Date().toISOString(),'测试'+i,'q');
    }""")
    await pg.wait_for_timeout(200)

async def set_vv(pg, vvh, innerh, off):
    await pg.evaluate("""([vvh,innerh,off])=>{
      Object.defineProperty(window,'innerHeight',{configurable:true,get:()=>innerh});
      Object.defineProperty(window.visualViewport,'height',{configurable:true,get:()=>vvh});
      Object.defineProperty(window.visualViewport,'offsetTop',{configurable:true,get:()=>off});
      window.visualViewport.dispatchEvent(new Event('resize'));
    }""", [vvh, innerh, off])
    await pg.wait_for_timeout(180)

async def main():
    res = []
    def chk(n, c, d=""):
        res.append((n, bool(c)))
        print(("PASS " if c else "FAIL ") + n + (" | " + str(d) if d else ""))
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=['--no-sandbox'])

        # ---------- 场景组：三种真机键盘弹起形态 ----------
        for name, vvh, innerh, off, exp_kbh in [
            ("Safari(vv收缩/innerH不变)", 508, 844, 0, 336),
            ("PWA(innerH同步缩小)",       508, 508, 0, 0),
            ("滚动补偿(offsetTop>0)",      508, 844, 336, 0),
        ]:
            pg = await b.new_page(viewport={'width':390,'height':844})
            errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.goto(URL, wait_until='load', timeout=60000)
            await pg.wait_for_timeout(300)
            await enter_chat(pg)
            # 基线：无键盘（vv.height=844）
            await set_vv(pg, 844, 844, 0)
            chk(name+' 基线无kb-open', await pg.evaluate("()=>!document.documentElement.classList.contains('kb-open')"))
            # 弹起
            await set_vv(pg, vvh, innerh, off)
            kb = await pg.evaluate("""()=>{
              const row=document.querySelector('#tab-chat .demo-chat-input-row');
              const rr=row.getBoundingClientRect();
              return {
                kb:document.documentElement.classList.contains('kb-open'),
                vvh:document.documentElement.style.getPropertyValue('--vvh'),
                kbh:document.documentElement.style.getPropertyValue('--kb-h'),
                nav:getComputedStyle(document.querySelector('.bottom-nav')).display,
                pos:getComputedStyle(row).position, bottom:Math.round(rr.bottom)
              };
            }""")
            chk(name+' 触发kb-open', kb['kb'] is True, kb['kb'])
            chk(name+' --vvh=可视高', kb['vvh']==f'{vvh}px', kb['vvh'])
            chk(name+' --kb-h正确', kb['kbh']==f'{exp_kbh}px', kb['kbh'])
            chk(name+' 隐藏底导', kb['nav']=='none', kb['nav'])
            chk(name+' 输入行fixed', kb['pos']=='fixed', kb['pos'])
            # 行底(相对layout)=innerHeight-kbh，应等于可视区底=off+vvh
            row_bottom_layout = innerh - int(kb['kbh'].replace('px',''))
            chk(name+' 输入行贴键盘上方', abs(row_bottom_layout-(off+vvh))<=2,
                f'行底={row_bottom_layout} 可视底={off+vvh}')
            chk(name+' 零pageerror', len(errs)==0, errs[:1])
            # 收起
            await set_vv(pg, 844, 844, 0)
            cl = await pg.evaluate("""()=>({
              kb:document.documentElement.classList.contains('kb-open'),
              vvh:document.documentElement.style.getPropertyValue('--vvh'),
              kbh:document.documentElement.style.getPropertyValue('--kb-h'),
              nav:getComputedStyle(document.querySelector('.bottom-nav')).display,
              pos:getComputedStyle(document.querySelector('#tab-chat .demo-chat-input-row')).position
            })""")
            chk(name+' 收起撤销', cl['kb'] is False and cl['nav']!='none' and cl['vvh']=='' and cl['kbh']=='',
                cl)
            await pg.close()

        # ---------- 结构完整性 ----------
        pg = await b.new_page(viewport={'width':390,'height':844})
        await pg.goto(URL, wait_until='load', timeout=60000)
        await pg.wait_for_timeout(300)
        chk('chatFitViewport 为函数', await pg.evaluate("()=>typeof chatFitViewport==='function'"))
        chk('vvBaseH 基准变量存在', await pg.evaluate("()=>typeof vvBaseH!=='undefined'"))
        chk('kb-open CSS 规则存在', await pg.evaluate("()=>[...document.styleSheets].some(s=>{try{return [...s.cssRules].some(r=>r.cssText&&r.cssText.includes('kb-open'))}catch(e){return false}})"))
        await pg.close()
        await b.close()

    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n===== 第72轮: {ok}/{total} =====")
    if ok!=total: raise SystemExit(1)
asyncio.run(main())

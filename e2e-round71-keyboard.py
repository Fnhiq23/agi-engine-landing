#!/usr/bin/env python3
# 第71轮：移动端软键盘弹起——输入框不消失、自动适配可见区。
# 背景：用户截图反馈——iPhone 上弹出键盘后，输入框不见、页面不适配，只剩对话区空白与底部导航。
# 根因：.screen 是 position:fixed + overflow-y:auto 容器（window.scrollBy 无效）；
#       .demo-chat 高度带 !important（inline style 无法覆盖）；.bottom-nav fixed 遮挡；
#       chatFitViewport 用错滚动方式且只在 resize 偶发触发。
# 方案：html.kb-open + CSS 变量（--vvh / --kb-h）统一驱动：收缩 screen、隐藏导航、
#       输入行 fixed 到 innerHeight - vv.height（键盘之上）。
import asyncio, os
from playwright.async_api import async_playwright

URL = "file://" + os.path.abspath("app.html")

async def main():
    res = []
    def chk(n, c, d=""):
        res.append((n, bool(c)))
        print(("PASS " if c else "FAIL ") + n + (" | " + str(d) if d else ""))
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 390, 'height': 844})
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='load', timeout=60000)
        await pg.wait_for_timeout(400)

        # 进入 app 主屏 + 对话 tab，构造消息
        await pg.evaluate("""() => {
          document.querySelectorAll('.screen').forEach(s=>{s.classList.remove('active');s.style.display='none'});
          const app=document.getElementById('screen-app'); app.style.display='flex'; app.classList.add('active');
          document.querySelectorAll('.tab-panel').forEach(t=>{t.classList.remove('active');t.style.display='none'});
          const chat=document.getElementById('tab-chat'); chat.style.display='block'; chat.classList.add('active');
          for(let i=0;i<3;i++) appendChatMsg('ai','<p>测试消息'+i+'</p>',new Date().toISOString(),'测试'+i,'q');
        }""")
        await pg.wait_for_timeout(200)

        chk('chatFitViewport 函数存在', await pg.evaluate("()=>typeof chatFitViewport==='function'"))
        chk('kb-open CSS 规则存在', await pg.evaluate("()=>[...document.styleSheets].some(s=>{try{return [...s.cssRules].some(r=>r.cssText&&r.cssText.includes('kb-open'))}catch(e){return false}})"))

        # 基线（键盘未弹起）
        base = await pg.evaluate("""() => ({
          kb: document.documentElement.classList.contains('kb-open'),
          nav: getComputedStyle(document.querySelector('.bottom-nav')).display,
          inputPos: getComputedStyle(document.querySelector('#tab-chat .demo-chat-input-row')).position
        })""")
        chk('基线无 kb-open', base['kb'] is False, base)
        chk('基线导航可见', base['nav'] != 'none', base['nav'])

        # 模拟键盘弹起：visualViewport.height 收缩到 500
        await pg.evaluate("""() => {
          Object.defineProperty(window.visualViewport,'height',{configurable:true,get:()=>500});
          Object.defineProperty(window.visualViewport,'offsetTop',{configurable:true,get:()=>0});
          window.visualViewport.dispatchEvent(new Event('resize'));
        }""")
        await pg.wait_for_timeout(200)
        kb = await pg.evaluate("""() => {
          const row=document.querySelector('#tab-chat .demo-chat-input-row');
          const box=document.getElementById('chatHistory');
          const scr=document.getElementById('screen-app');
          const rr=row.getBoundingClientRect();
          return {
            kb: document.documentElement.classList.contains('kb-open'),
            vvh: document.documentElement.style.getPropertyValue('--vvh'),
            kbh: document.documentElement.style.getPropertyValue('--kb-h'),
            nav: getComputedStyle(document.querySelector('.bottom-nav')).display,
            inputPos: getComputedStyle(row).position,
            rowBottom: Math.round(rr.bottom),
            chatH: Math.round(box.getBoundingClientRect().height),
            screenH: Math.round(scr.getBoundingClientRect().height),
            vvH: Math.round(window.visualViewport.height), innerH: window.innerHeight
          };
        }""")
        chk('键盘弹起触发 kb-open', kb['kb'] is True, kb['kb'])
        chk('--vvh 写入可视高度', kb['vvh'] == '500px', kb['vvh'])
        chk('--kb-h = innerHeight-vv.height', kb['kbh'] == str(kb['innerH'] - kb['vvH']) + 'px', f"kbh={kb['kbh']} expect={kb['innerH']-kb['vvH']}px")
        chk('键盘弹起隐藏底部导航', kb['nav'] == 'none', kb['nav'])
        chk('输入行改为 fixed 定位', kb['inputPos'] == 'fixed', kb['inputPos'])
        chk('输入行落在可视区底部(不被键盘盖)', abs(kb['rowBottom'] - kb['vvH']) <= 2, f"rowBottom={kb['rowBottom']} vvH={kb['vvH']}")
        chk('对话区收缩腾出空间', kb['chatH'] < base.get('chatH', 999) or kb['chatH'] <= 210, kb['chatH'])
        chk('screen 收缩到可视高度', abs(kb['screenH'] - kb['vvH']) <= 2, f"screenH={kb['screenH']} vvH={kb['vvH']}")

        # 模拟键盘收起
        await pg.evaluate("""() => {
          Object.defineProperty(window.visualViewport,'height',{configurable:true,get:()=>window.innerHeight});
          window.visualViewport.dispatchEvent(new Event('resize'));
        }""")
        await pg.wait_for_timeout(200)
        cl = await pg.evaluate("""() => ({
          kb: document.documentElement.classList.contains('kb-open'),
          nav: getComputedStyle(document.querySelector('.bottom-nav')).display,
          inputPos: getComputedStyle(document.querySelector('#tab-chat .demo-chat-input-row')).position,
          vvh: document.documentElement.style.getPropertyValue('--vvh'),
          kbh: document.documentElement.style.getPropertyValue('--kb-h')
        })""")
        chk('键盘收起撤销 kb-open', cl['kb'] is False, cl['kb'])
        chk('导航恢复', cl['nav'] != 'none', cl['nav'])
        chk('输入行恢复文档流', cl['inputPos'] == 'static', cl['inputPos'])
        chk('CSS变量已清理', cl['vvh'] == '' and cl['kbh'] == '', cl)

        chk('零 pageerror', len(errs) == 0, errs[:2])
        await b.close()

    ok = sum(1 for _, c in res if c)
    total = len(res)
    print(f"\n===== 第71轮: {ok}/{total} =====")
    if ok != total:
        raise SystemExit(1)

asyncio.run(main())

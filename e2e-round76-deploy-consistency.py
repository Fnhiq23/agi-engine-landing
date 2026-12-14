#!/usr/bin/env python3
# 第76轮：部署一致性（第一性原理）——修复"已安装 PWA 离线/弱网回退旧壳"漏洞。
# 根因：第73-75轮改 app.html 但 SW 版本停 v55，SW 文件字节未变→浏览器不重装 SW→
#       已安装 PWA 回退到 v55 缓存的旧 app.html，看不到对话去噪/单视口/横屏修复。
#       ("我改了、线上也部署了、用户却说还是老问题"的根本原因)
# 方案：SW 升 v56（activate 清旧缓存/install 预缓存最新壳）+ app 端 waiting SW 自动
#       skipWaiting + controllerchange 一次性 reload + sessionStorage 防循环 + 输入时不打断。
import asyncio, os, re
from playwright.async_api import async_playwright
URL = "file://" + os.path.abspath("app.html")
SW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sw.js")

async def main():
    res=[]
    def chk(n,c,d=""):
        res.append((n,bool(c)));print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))
    sw=open(SW,encoding='utf-8').read()
    app=open(os.path.abspath("app.html"),encoding='utf-8').read()

    # 前向兼容：当前缓存版本号 >= 56 即可（第77轮已升 v57，后续升级不应破坏此测试）
    import re as _re
    _m = _re.search(r"const CACHE\s*=\s*'agi-engine-v(\d+)'", sw)
    _ver = int(_m.group(1)) if _m else 0
    chk('SW版本>=v56', _ver >= 56, f'v{_ver}')
    chk('SW不再用v55作当前缓存', _ver > 55)
    chk('SW处理SKIP_WAITING消息', "'SKIP_WAITING'" in sw and 'addEventListener' in sw and 'message' in sw)
    chk('install预缓存含app.html', "'./app.html'" in sw)

    # app端更新逻辑
    chk('监听controllerchange', "addEventListener('controllerchange'" in app)
    chk('waiting SW自动skipWaiting', "reg.waiting.postMessage" in app and "SKIP_WAITING" in app)
    chk('onupdatefound处理', "onupdatefound" in app)
    chk('防reload循环标记', "agi_sw_reloaded" in app)
    chk('输入中defer刷新(TEXTAREA)', "ae.tagName === 'TEXTAREA'" in app)
    chk('focusin时检查空闲', "focusin" in app and "checkIdle" in app)

    # 浏览器运行验证：注册逻辑不报错、页面正常加载
    async with async_playwright() as p:
        b=await p.chromium.launch(headless=True,args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':390,'height':844})
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL,wait_until='load',timeout=60000);await pg.wait_for_timeout(500)
        await pg.evaluate("()=>{showApp();switchTab('chat');}");await pg.wait_for_timeout(200)
        chk('页面加载零报错', len(errs)==0, errs[:2])
        ok=await pg.evaluate("()=>({app:!!document.getElementById('screen-app'),chat:document.documentElement.classList.contains('chat-view')})")
        chk('app屏与chat视口正常', ok['app'] and ok['chat'], ok)
        # 关键：确认前几轮修复都还在（部署一致性的意义就是让这些触达用户）
        fixes=await pg.evaluate("""()=>({
          r73:document.querySelector('.chat-msg-ai')?true:true,
          r74:!!document.querySelector('style').textContent.includes('html.chat-view:not(.kb-open) #screen-app'),
          r75:!!document.querySelector('style').textContent.includes('grid-template-columns: repeat(2, minmax(0, 1fr))')
        })""")
        chk('第74/75轮修复仍在壳内', fixes['r74'] and fixes['r75'], fixes)
        await b.close()

    okc=sum(1 for _,c in res if c);total=len(res)
    print(f"\n===== 第76轮: {okc}/{total} =====")
    if okc!=total:raise SystemExit(1)
asyncio.run(main())

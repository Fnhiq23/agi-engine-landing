#!/usr/bin/env python3
# 第81轮：webview 里话筒无效的正确引导
#  截图中标题栏"app.html"+分享=App内webview预览，既无网页语音也无键盘听写键。
#  必须在检测到第三方 webview 时明确引导"用 Safari 打开/添加到主屏"，而非让用户点不存在的键盘🎤。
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
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL,wait_until='load',timeout=60000); await pg.wait_for_timeout(400)
        await pg.evaluate("()=>{ showApp(); switchTab('chat'); }")
        await pg.wait_for_timeout(200)

        # C1 环境检测函数存在
        c1=await pg.evaluate("()=>typeof chatInBuiltinBrowser==='function'")
        chk('C1 环境检测函数存在',c1,c1)

        # C2 模拟微信 UA → thirdparty
        c2=await pg.evaluate("""()=>{
          const real=Object.getOwnPropertyDescriptor(navigator,'userAgent');
          Object.defineProperty(navigator,'userAgent',{configurable:true,value:'Mozilla/5.0 (iPhone) MicroMessenger/8.0'});
          const k=chatInBuiltinBrowser();
          if(real)Object.defineProperty(navigator,'userAgent',real);
          return k;
        }""")
        chk('C2 微信UA识别为第三方webview',c2=='thirdparty',c2)

        # C3 模拟 Safari UA → safari
        c3=await pg.evaluate("""()=>{
          const real=Object.getOwnPropertyDescriptor(navigator,'userAgent');
          Object.defineProperty(navigator,'userAgent',{configurable:true,value:'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1'});
          const k=chatInBuiltinBrowser();
          if(real)Object.defineProperty(navigator,'userAgent',real);
          return k;
        }""")
        chk('C3 Safari UA识别为safari',c3=='safari',c3)

        # C4 webview 场景：点🎤 → 提示条明确引导 Safari/主屏（而非只说键盘🎤）
        await pg.evaluate("""()=>{
          window.SpeechRecognition=undefined; window.webkitSpeechRecognition=undefined;
          document.getElementById('chatVoiceTip').hidden=true;
          chatInBuiltinBrowser=function(){return 'thirdparty';};
          chatToggleVoice();
        }""")
        await pg.wait_for_timeout(120)
        c4=await pg.evaluate("""()=>{const t=document.getElementById('chatVoiceTip');return {vis:!t.hidden,text:t.textContent};}""")
        chk('C4 webview提示条可见',c4['vis'],c4)
        chk('C5 引导到Safari/主屏',any(k in c4['text'] for k in ['Safari','主屏','Home Screen']),c4['text'])

        # C6 静态守卫：不支持分支调用 chatInBuiltinBrowser
        c6=await pg.evaluate("""()=>{const s=eval('chatToggleVoice').toString();return /chatInBuiltinBrowser/.test(s) && /Safari/.test(s) && /主屏/.test(s);}""")
        chk('C6 源码含环境分支与引导',c6,c6)

        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

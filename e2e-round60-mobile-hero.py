#!/usr/bin/env python3
# 第60轮：iPhone 首屏精修 E2E
# 覆盖：移动端标题均衡两行/单字孤立消除/重复CTA隐藏/首屏CTA可见；桌面端不受影响；诚实披露未破坏
import asyncio, os
from playwright.async_api import async_playwright

URL = "file://" + os.path.abspath("index.html")

async def measure(b, w, h, mobile):
    ctx = await b.new_context(viewport={'width':w,'height':h}, is_mobile=mobile, has_touch=mobile)
    pg = await ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(URL, wait_until='load', timeout=60000)
    await pg.evaluate("()=>setLang('zh-CN')")
    await pg.wait_for_timeout(200)
    m = await pg.evaluate("""()=>{
      const h1=document.querySelector('h1'), cs=getComputedStyle(h1);
      const navCta=document.querySelector('.nav-cta .btn-primary');
      const heroCta=document.querySelector('.hero-cta');
      return {
        font:parseFloat(cs.fontSize),
        hlDisplay:getComputedStyle(h1.querySelector('.hl')).display,
        lines:Math.round(h1.getBoundingClientRect().height/parseFloat(cs.lineHeight)),
        navCtaHidden:getComputedStyle(navCta).display==='none',
        ctaBottom:Math.round(heroCta.getBoundingClientRect().bottom),
        bodyW:document.body.scrollWidth, winW:innerWidth,
        heroText:h1.innerText,
        hasRoadmap:document.body.innerText.includes('AGI 是北极星，不是今天的能力声明')
      };
    }""")
    m['errs']=errs
    await ctx.close()
    return m

async def main():
    res=[]
    def chk(n,c,d=""):
        res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))

    async with async_playwright() as p:
        b=await p.chromium.launch(headless=True,args=['--no-sandbox'])
        # 移动端 iPhone 390
        ip=await measure(b,390,844,True)
        chk('iPhone 标题字号30px', ip['font']==30, ip['font'])
        chk('iPhone 标题仅2行(无单字孤立)', ip['lines']==2, ip['lines'])
        chk('iPhone 橙句独占一行(hl block)', ip['hlDisplay']=='block')
        chk('iPhone 顶部重复CTA隐藏', ip['navCtaHidden'])
        chk('iPhone 主CTA首屏内可见', ip['ctaBottom']<844, ip['ctaBottom'])
        chk('iPhone 无横向溢出', ip['bodyW']<=ip['winW']+2, (ip['bodyW'],ip['winW']))
        chk('iPhone 文案完整未改', '记忆不进我们的服务器' in ip['heroText'] and '只留在你自己的设备' in ip['heroText'])
        chk('iPhone 诚实披露保留', ip['hasRoadmap'])
        chk('iPhone 零pageerror', len(ip['errs'])==0, ip['errs'][:2])

        # 小屏 360
        sm=await measure(b,360,780,True)
        chk('小屏360 标题2行', sm['lines']==2, sm['lines'])
        chk('小屏360 无横向溢出', sm['bodyW']<=sm['winW']+2, (sm['bodyW'],sm['winW']))

        # 桌面不受影响
        dt=await measure(b,1280,900,False)
        chk('桌面字号未受影响(>30)', dt['font']>40, dt['font'])
        chk('桌面橙句保持inline', dt['hlDisplay']=='inline')
        chk('桌面顶部CTA保留', not dt['navCtaHidden'])
        chk('桌面无横向溢出', dt['bodyW']<=dt['winW']+2)

        # 平板不受影响
        tb=await measure(b,768,1024,False)
        chk('平板顶部CTA保留', not tb['navCtaHidden'])
        chk('平板橙句inline', tb['hlDisplay']=='inline')

        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n=== {ok}/{total} passed ===")
    if ok!=total: raise SystemExit(1)

asyncio.run(main())

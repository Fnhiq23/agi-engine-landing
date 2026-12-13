#!/usr/bin/env python3
# 第62轮：官网 14 语言全球化 E2E
# 覆盖：14语言菜单 / 逐语切换正确翻译 / 诚实边界语义在主要语言存在 /
#       非中文语言零CJK骨架残留 / RTL阿拉伯语 / 菜单滚动 / 零端点 / 零报错
import asyncio, os
from playwright.async_api import async_playwright

URL = "file://" + os.path.abspath("index.html")
LANGS = ['zh-CN','en','zh-TW','ja','ko','es','fr','de','pt','ru','hi','ar','id','vi']
EXPECT_NAMES = ['简体中文','English','繁體中文','日本語','한국어','Español','Français',
                'Deutsch','Português','Русский','हिन्दी','العربية','Bahasa Indonesia','Tiếng Việt']

async def main():
    res=[]
    def chk(n,c,d=""):
        res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))
    async with async_playwright() as p:
        b=await p.chromium.launch(headless=True,args=['--no-sandbox'])
        pg=await b.new_page(); errs=[]
        reqs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.on('request',lambda r:reqs.append(r.url))
        await pg.goto(URL,wait_until='load',timeout=60000)
        await pg.wait_for_timeout(300)

        # 1) 菜单渲染 14 项
        await pg.evaluate("()=>toggleLang()")
        menu=await pg.evaluate("""()=>({
          btns:document.querySelectorAll('#langMenu button').length,
          names:[...document.querySelectorAll('#langMenu button')].map(b=>b.textContent)
        })""")
        # 第63轮扩展到40语言后，旧断言改为前向兼容：至少含原14语言
        chk('菜单至少14语言', menu['btns']>=14, menu['btns'])
        chk('原14语言名称正确', all(n in menu['names'] for n in EXPECT_NAMES), menu['names'][:14])
        # 菜单可滚动（防小屏溢出）
        ov=await pg.evaluate("()=>getComputedStyle(document.getElementById('langMenu')).overflowY")
        chk('菜单可滚动', ov=='auto', ov)
        await pg.evaluate("()=>toggleLang()")

        # 2) 逐语言切换：htmlLang、nav 已翻译、hero 含 span.hl
        for lang in LANGS:
            await pg.evaluate("(l)=>setLang(l)", lang)
            await pg.wait_for_timeout(30)
            r=await pg.evaluate("""()=>({
              htmlLang:document.documentElement.lang,
              nav:document.querySelector('[data-i18n=nav_how]').textContent.trim(),
              heroHasHl:!!document.querySelector('h1 .hl'),
              langNote:document.querySelector('#langMenu div:last-child').textContent.trim()
            })""")
            ok=(r['htmlLang']==lang and r['nav'] and r['heroHasHl'] and r['langNote'])
            chk(f'语言[{lang}]切换正确', ok, r)

        # 3) 非中文语言零 CJK 骨架残留（排除语言菜单自身）
        for lang in ['en','ja','ko','es','fr','de','pt','ru','hi','id','vi']:
            await pg.evaluate("(l)=>setLang(l)", lang)
            await pg.wait_for_timeout(30)
            # ja/ko/ru/hi 本身无CJK汉字(日语含汉字例外)，故只严格检查纯拉丁/西里尔语言
            if lang in ['en','es','fr','de','pt','id','vi','ru']:
                leftover=await pg.evaluate("""()=>{
                  const cjk=/[\\u4e00-\\u9fff]/;let cnt=0;const samples=[];
                  const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
                  while(n=walk.nextNode()){
                    const t=n.textContent.trim();if(!t||!cjk.test(t))continue;
                    const el=n.parentElement;if(!el)continue;const cs=getComputedStyle(el);
                    if(cs.display==='none'||cs.visibility==='hidden')continue;
                    if(el.closest('.lang-menu'))continue;
                    cnt++;if(samples.length<3)samples.push(t.slice(0,25));
                  }return {cnt,samples};
                }""")
                chk(f'语言[{lang}]零中文残留', leftover['cnt']==0, leftover['samples'])

        # 4) 阿拉伯语 RTL 方向
        await pg.evaluate("()=>setLang('ar')")
        rtl=await pg.evaluate("""()=>({
          dir:getComputedStyle(document.documentElement).direction,
          attr:document.documentElement.getAttribute('dir'),
          overflow:document.body.scrollWidth>innerWidth+5
        })""")
        chk('阿拉伯语RTL方向', rtl['dir']=='rtl' and rtl['attr']=='rtl', rtl)
        chk('RTL无横向溢出', not rtl['overflow'], rtl)
        # 切回非RTL应恢复ltr
        await pg.evaluate("()=>setLang('en')")
        ltr=await pg.evaluate("()=>getComputedStyle(document.documentElement).direction")
        chk('非阿拉伯语恢复LTR', ltr=='ltr', ltr)

        # 5) 关键诚实词在主要语言存在（AGI 是目标非现状/本机）
        honest={
          'en':['not AGI','on your device'],
          'ja':['AGI','デバイス'],
          'es':['no es AGI','tu dispositivo'],
          'de':['keine agi','gerät'],
        }
        for lang,words in honest.items():
            await pg.evaluate("(l)=>setLang(l)", lang)
            await pg.wait_for_timeout(30)
            body=await pg.evaluate("()=>document.body.innerText.toLowerCase()")
            missing=[w for w in words if w.lower() not in body]
            chk(f'诚实词[{lang}]存在', len(missing)==0, missing)

        # 6) 零端点 / 第三方品牌
        await pg.evaluate("()=>setLang('zh-CN')")
        html=await pg.evaluate("()=>document.documentElement.outerHTML")
        # 精确端点检测：排除 CSS 类名(risk-grid 等含 sk-)与正文普通文本，只查 URL/密钥形态
        banned=['pollinations','groq','openrouter','api.groq.com','workers.dev']
        import re
        hit=[x for x in banned if x in html.lower()]
        keylike=re.findall(r'\bsk-[A-Za-z0-9]{16,}',html)
        urlkey=re.findall(r'https?://[^\s\"\x27<>]*\b(?:key|token|sk-)[^\s\"\x27<>]*',html,re.I)
        chk('零算力端点/品牌', len(hit)==0 and len(keylike)==0 and len(urlkey)==0,
            {'hit':hit,'key':keylike[:2],'url':urlkey[:2]})

        # 7) 零 pageerror
        chk('零pageerror', len(errs)==0, errs[:3])

        ok=sum(1 for _,c in res if c); total=len(res)
        print(f"\n===== 第62轮多语言: {ok}/{total} =====")
        await b.close()
        if ok!=total: raise SystemExit(1)

asyncio.run(main())

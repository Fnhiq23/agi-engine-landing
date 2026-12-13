#!/usr/bin/env python3
# 第64轮：官网 60 语言全球化 E2E
# 覆盖：60语言菜单 / 逐语切换 / f5t显示40 / 四种RTL语言 / 零残留 / 诚实词 / 零端点 / 零报错
import asyncio, os, re
from playwright.async_api import async_playwright

URL = "file://" + os.path.abspath("index.html")
LANGS = ['zh-CN','en','zh-TW','ja','ko','es','fr','de','pt','ru','hi','ar','id','vi',
         'it','nl','pl','sv','tr','uk','cs','ro','el','hu','he','fa','ur','sw','am',
         'th','ms','fil','bn','ta','te','mr','ne','si','km','da',
         'pa','jv','gu','ha','sd','kn','ml','my','yo','or','ps','af','zu','om','ig','su','uz','xh','tsn','st']
EXPECT_NAMES = ['简体中文','English','繁體中文','日本語','한국어','Español','Français',
                'Deutsch','Português','Русский','हिन्दी','العربية','Bahasa Indonesia','Tiếng Việt',
                'Italiano','Nederlands','Polski','Svenska','Türkçe','Українська','Čeština','Română',
                'Ελληνικά','Magyar','עברית','فارسی','اردو','Kiswahili','አማርኛ','ไทย','Bahasa Melayu',
                'Filipino','বাংলা','தமிழ்','తెలుగు','मराठी','नेपाली','සිංහල','ខ្មែរ','Dansk',
                'ਪੰਜਾਬੀ','Jawa','ગુજરાતી','Hausa','سنڌي','ಕನ್ನಡ','മലയാളം','မြန်မာ','Yorùbá','ଓଡ଼ିଆ',
                'پښتو','Afrikaans','isiZulu','Afaan Oromoo','Igbo','Sunda','Oʻzbekcha','isiXhosa','Setswana','Sesotho']
RTL = ['ar','he','fa','ur','ps','sd']

async def main():
    res=[]
    def chk(n,c,d=""):
        res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))
    async with async_playwright() as p:
        b=await p.chromium.launch(headless=True,args=['--no-sandbox'])
        pg=await b.new_page(); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL,wait_until='load',timeout=60000)
        await pg.wait_for_timeout(300)

        # 1) 菜单渲染 40 项
        await pg.evaluate("()=>toggleLang()")
        menu=await pg.evaluate("""()=>({
          btns:document.querySelectorAll('#langMenu button').length,
          names:[...document.querySelectorAll('#langMenu button')].map(b=>b.textContent),
          overflow:getComputedStyle(document.getElementById('langMenu')).overflowY
        })""")
        chk('菜单渲染60语言', menu['btns']==60, menu['btns'])
        chk('语言名称正确', menu['names']==EXPECT_NAMES, f"{len(menu['names'])}项")
        chk('菜单可滚动', menu['overflow']=='auto', menu['overflow'])
        await pg.evaluate("()=>toggleLang()")

        # 2) I18N/LANGS 各60段、每段245key（按需加载：先经测试钩子加载全部段）
        await pg.evaluate("()=>_ensureAll()")
        stats=await pg.evaluate("""()=>({langs:Object.keys(LANGS).length,i18n:Object.keys(I18N).length,
          bad:Object.keys(I18N).filter(k=>Object.keys(I18N[k]).length!==245)})""")
        chk('LANGS=60/I18N=60', stats['langs']==60 and stats['i18n']==60, stats)
        chk('每段245key', len(stats['bad'])==0, stats['bad'])

        # 3) 逐语言切换：htmlLang、nav翻译、hero标签、脚注
        fail_switch=[]
        for lang in LANGS:
            await pg.evaluate("(l)=>setLang(l)", lang)
            await pg.wait_for_timeout(15)
            r=await pg.evaluate("""()=>({
              htmlLang:document.documentElement.lang,
              nav:document.querySelector('[data-i18n=nav_how]').textContent.trim(),
              heroHasHl:!!document.querySelector('h1 .hl'),
              langNote:document.querySelector('#langMenu div:last-child').textContent.trim()
            })""")
            if not (r['htmlLang']==lang and r['nav'] and r['heroHasHl'] and r['langNote']):
                fail_switch.append((lang,r))
        chk('60语言逐一切换正确', len(fail_switch)==0, fail_switch[:3])

        # 4) f5t / p_free_f3 显示40（抽查多语）
        for lang in ['zh-CN','en','ja','fa','bn','fil','ar','pa','ha','sd','my']:
            await pg.evaluate("(l)=>setLang(l)", lang)
            await pg.wait_for_timeout(15)
            f5t=await pg.evaluate("()=>document.querySelector('[data-i18n=f5t]').textContent.trim()")
            has60=('60' in f5t or '۶۰' in f5t or '৬০' in f5t or '၆၀' in f5t or '६०' in f5t)
            chk(f'语言[{lang}]语言数显示60', has60, f5t)

        # 5) 四种 RTL 语言方向正确，其余 LTR
        for lang in RTL:
            await pg.evaluate("(l)=>setLang(l)", lang)
            await pg.wait_for_timeout(15)
            d=await pg.evaluate("()=>({dir:getComputedStyle(document.documentElement).direction,attr:document.documentElement.getAttribute('dir'),ov:document.body.scrollWidth>innerWidth+5})")
            chk(f'{lang} RTL方向', d['dir']=='rtl' and d['attr']=='rtl', d)
            chk(f'{lang} 无横向溢出', not d['ov'], d)
        for lang in ['en','zh-CN','ja','fr']:
            await pg.evaluate("(l)=>setLang(l)", lang)
            d=await pg.evaluate("()=>getComputedStyle(document.documentElement).direction")
            chk(f'{lang} 恢复LTR', d=='ltr', d)

        # 6) 拉丁/西里尔语言零中文骨架残留
        fail_cjk=[]
        for lang in ['en','es','fr','de','pt','id','vi','ru','it','nl','pl','sv','tr','uk','cs','ro','hu','sw','ms','fil','da','si','km']:
            await pg.evaluate("(l)=>setLang(l)", lang)
            await pg.wait_for_timeout(12)
            leftover=await pg.evaluate("""()=>{
              const cjk=/[\\u4e00-\\u9fff]/;let cnt=0;const s=[];
              const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
              while(n=w.nextNode()){const t=n.textContent.trim();if(!t||!cjk.test(t))continue;
                const el=n.parentElement;if(!el)continue;const cs=getComputedStyle(el);
                if(cs.display==='none'||cs.visibility==='hidden')continue;
                if(el.closest('.lang-menu'))continue;cnt++;if(s.length<2)s.push(t.slice(0,20));}
              return {cnt,s};
            }""")
            if leftover['cnt']>0: fail_cjk.append((lang,leftover['s']))
        chk('23种语言零中文骨架残留', len(fail_cjk)==0, fail_cjk[:3])

        # 7) 诚实词主要语言存在
        honest={'en':['not agi','on your device'],'ja':['agi','デバイス'],
                'es':['no es agi','dispositivo'],'de':['keine agi','gerät'],
                'fr':['aucune agi','appareil'],'pa':['agi','ਡਿਵਾਈਸ'],'ha':['agi','na']}
        for lang,words in honest.items():
            await pg.evaluate("(l)=>setLang(l)", lang)
            await pg.wait_for_timeout(15)
            body=await pg.evaluate("()=>document.body.innerText.toLowerCase()")
            missing=[w for w in words if w not in body]
            chk(f'诚实词[{lang}]', len(missing)==0, missing)

        # 8) 零端点/品牌（精确正则，排除risk-grid类名）
        await pg.evaluate("()=>setLang('zh-CN')")
        html=await pg.evaluate("()=>document.documentElement.outerHTML")
        banned=['pollinations','groq','openrouter','api.groq.com','workers.dev','claude','openai']
        hit=[x for x in banned if x in html.lower()]
        keylike=re.findall(r'\bsk-[A-Za-z0-9]{16,}',html)
        urlkey=re.findall(r'https?://[^\s\"\x27<>]*\b(?:key|token|sk-)[^\s\"\x27<>]*',html,re.I)
        chk('零算力端点/品牌', len(hit)==0 and len(keylike)==0 and len(urlkey)==0, {'hit':hit,'key':keylike[:2]})

        chk('零pageerror', len(errs)==0, errs[:3])

        ok=sum(1 for _,c in res if c); total=len(res)
        print(f"\n===== 第64轮60语言: {ok}/{total} =====")
        await b.close()
        if ok!=total: raise SystemExit(1)

asyncio.run(main())

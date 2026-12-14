#!/usr/bin/env python3
# 第59轮：官网综合升级 E2E
# 覆盖：已交付能力板块 / 多端板块 / 诚实边界词 / 双语 / SEO基建 / canonical / JSON-LD / 零端点 / 全模块不回退
import asyncio, os, json, re
from playwright.async_api import async_playwright

BASE = os.path.dirname(os.path.abspath(__file__))
IDX = "file://" + os.path.join(BASE, "index.html")
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

# 端点/品牌红线（宪法第一/四条）
BANNED = ['pollinations', 'groq', 'openrouter', 'ovh', 'api.groq.com']

async def main():
    # ── 静态文件核验（SEO 基建）──
    for fn in ['sitemap.xml', 'robots.txt', 'llms.txt']:
        chk(f'{fn} 存在', os.path.exists(os.path.join(BASE, fn)))
    sm = open(os.path.join(BASE,'sitemap.xml'),encoding='utf-8').read()
    chk('sitemap 含首页与应用', 'agi-engine-landing/</loc>' in sm and 'app.html</loc>' in sm)
    # 第99轮：killcriteria 战略页内部化，sitemap 由12→11，无 killcriteria 条目
    chk('sitemap 页面数≥11且无killcriteria', sm.count('<loc>') >= 11 and 'killcriteria' not in sm, sm.count('<loc>'))
    rb = open(os.path.join(BASE,'robots.txt'),encoding='utf-8').read()
    chk('robots 指向 sitemap', 'Sitemap:' in rb and 'sitemap.xml' in rb)
    chk('robots 屏蔽内部报告', 'REPORT-2026-12-13.html' in rb)
    ll = open(os.path.join(BASE,'llms.txt'),encoding='utf-8').read()
    chk('llms 含诚实边界', 'AGI 是长期目标' in ll and '尚未实现' in ll)
    chk('llms 无端点', not any(b in ll.lower() for b in BANNED))

    # canonical 全站
    for f in ['app','faq','pricing','privacy','terms','refund','transparency','promo','verify']:
        s=open(os.path.join(BASE,f+'.html'),encoding='utf-8').read()
        chk(f'{f}.html 自引用 canonical', f'<link rel="canonical" href="https://fnhiq23.github.io/agi-engine-landing/{f}.html">' in s)

    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await b.new_context()
        pg = await ctx.new_page(); errs=[]; reqs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: reqs.append(r.url))
        await         pg.goto(IDX, wait_until="load", timeout=60000)
        await pg.wait_for_timeout(700)
        # headless 默认语言可能为 en，强制切中文后再检查中文诚实词
        await pg.evaluate("()=>setLang('zh-CN')")
        await pg.wait_for_timeout(150)

        # ── 板块存在 ──
        sec = await pg.evaluate("""()=>({
          caps: !!document.querySelector('#capabilities'),
          plat: !!document.querySelector('#platforms'),
          capCards: document.querySelectorAll('#capabilities .cap-card').length,
          platCards: document.querySelectorAll('#platforms .plat-card').length,
          navCaps: !!document.querySelector('a[href="#capabilities"]'),
          navPlat: !!document.querySelector('a[href="#platforms"]')
        })""")
        chk('#capabilities 板块存在', sec['caps'])
        chk('#platforms 板块存在', sec['plat'])
        chk('能力卡=6', sec['capCards']==6, sec['capCards'])
        chk('端卡=4', sec['platCards']==4, sec['platCards'])
        chk('导航含能力/多端', sec['navCaps'] and sec['navPlat'])

        # ── 诚实边界词（中文默认）──
        captext = await pg.evaluate("()=>document.querySelector('#capabilities').innerText")
        for kw in ['非 AGI','本机工程实现','模板变体','待核','不是 10 万个独立已验证能力','非权重／代码蒸馏']:
            chk(f'诚实词:{kw}', kw in captext)
        plattext = await pg.evaluate("()=>document.querySelector('#platforms').innerText")
        for kw in ['非 App Store 原生','Linux x64','未构建','不宣称「完全零网络」']:
            chk(f'端诚实词:{kw}', kw in plattext)

        # ── 版本号 ──
        ver = await pg.evaluate("()=>/build v9\\d/.test(document.body.innerText)")
        chk('版本号 build v9x', ver)

        # ── 双语切换 ──
        await pg.evaluate("()=>setLang('en')")
        await pg.wait_for_timeout(150)
        en = await pg.evaluate("""()=>({
          enCap: document.querySelector('#capabilities').innerText.includes('Not AGI') || document.querySelector('#capabilities').innerText.includes('not AGI'),
          enHonest: document.querySelector('#capabilities').innerText.includes('on-device engineering'),
          platEn: document.querySelector('#platforms').innerText.includes('not App Store native'),
          navEn: !!document.querySelector('a[href="#capabilities"]')
        })""")
        chk('英文能力板块生效', en['enHonest'], en)
        chk('英文端板块生效', en['platEn'])
        # 切回中文
        await pg.evaluate("()=>setLang('zh-CN')")

        # ── JSON-LD ──
        ld = await pg.evaluate("""()=>{
          const s=document.querySelector('script[type="application/ld+json"]');
          try{const o=JSON.parse(s.textContent);return {graph:Array.isArray(o['@graph']),types:(o['@graph']||[]).map(x=>x['@type'])};}catch(e){return {err:String(e)}}
        }""")
        chk('JSON-LD 为 @graph', ld.get('graph'))
        chk('含 FAQPage 结构化数据', 'FAQPage' in ld.get('types',[]), ld)

        # ── 零端点泄露：只查正文与属性文本，排除 CSS 类名（.risk-grid 含 "sk-"）──
        bodytext = await pg.evaluate("()=>document.body.innerText")
        found=[x for x in BANNED if x in bodytext.lower()]
        # sk- 仅在"sk- + 长串密钥"时算泄露，排除 ordinary 文本
        import re as _re
        keylike = _re.findall(r'sk-[A-Za-z0-9]{20,}', bodytext)
        chk('首页无算力端点/模型品牌', len(found)==0 and len(keylike)==0, found+keylike)

        # ── hero 与诚实披露未被破坏（审计裁定红线）──
        hero = await pg.evaluate("""()=>({
          h1: (document.querySelector('h1')||{}).innerText||'',
          roadmap: !!document.querySelector('.roadmap') && document.querySelector('.roadmap').innerText.includes('AGI 是北极星'),
          flow: !!document.querySelector('.flow')
        })""")
        chk('hero H1 保留', '记忆' in hero['h1'], hero['h1'][:30])
        chk('路线图诚实披露保留', hero['roadmap'])
        chk('数据流图保留', hero['flow'])

        chk('全程零 pageerror', len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n=== {ok}/{total} passed ===")
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

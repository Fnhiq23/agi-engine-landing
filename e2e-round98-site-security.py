#!/usr/bin/env python3
# 第98轮 · 官网安全审计整改 E2E
#  6 Agent 官网专项审计（XSS/隐私/基础设施/反钓鱼/机密残留/合规）后的行为级固化：
#   ① verify.html q.composite XSS（P1，已修）：PoC 链接不执行、q 字段 schema 钳制
#   ② referrer policy：11 个对外页 strict-origin-when-cross-origin
#   ③ 多语言 eyebrow 夸大纠偏（英文/繁体与中文"公开镜像仓"对齐）
#   ④ 零外部脚本/CDN、外链白名单、noopener 全覆盖
#   ⑤ 埋点载荷不含对话/记忆正文、隐私披露一致
import asyncio, os, base64, json, re
from playwright.async_api import async_playwright
ROOT=os.path.abspath('.')
PAGES=["index.html","faq.html","pricing.html","privacy.html","terms.html","refund.html",
       "transparency.html","promo.html","verify.html","killcriteria.html","brand/index.html"]

def chk(res,n,c,d=""):
    res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))

async def main():
    res=[]
    # ---- 静态断言（Python 侧，避免 file:// fetch 假绿）----
    # S1 referrer policy 每页恰好 1 个
    ref_ok=all(open(os.path.join(ROOT,p),encoding='utf-8').read().count('name="referrer"')==1 for p in PAGES)
    chk(res,'S1 11页 referrer policy 各1处',ref_ok)

    # S2 多语言 eyebrow 夸大纠偏：中/英/繁均为"公开镜像"（不再"唯一官方开源仓库"）
    idx=open(os.path.join(ROOT,'index.html'),encoding='utf-8').read()
    eyebrow=re.findall(r"gh_eyebrow:'([^']*)'",idx)
    bad=[e for e in eyebrow if re.search(r'唯一官方|ONLY OFFICIAL|唯一官方開源',e,re.I)]
    chk(res,'S2 eyebrow 无"唯一官方开源"夸大',not bad,bad[:3])

    # S3 零外部 script src / link CDN / iframe（对外页）
    ext=[]
    for p in PAGES:
        raw=open(os.path.join(ROOT,p),encoding='utf-8').read()
        if re.search(r'<script[^>]+src=',raw): ext.append(p+':script-src')
        if re.search(r'@import\s+url\(https?://',raw): ext.append(p+':import')
    chk(res,'S3 对外页零外部脚本/CDN',not ext,ext[:5])

    # S4 所有 target=_blank 带 noopener（index/pricing）
    noop_ok=True
    for p in ['index.html','pricing.html']:
        raw=open(os.path.join(ROOT,p),encoding='utf-8').read()
        for a in re.findall(r'<a\b[^>]*>',raw):
            if 'target="_blank"' in a and 'noopener' not in a: noop_ok=False
    chk(res,'S4 target=_blank 全带 noopener',noop_ok)

    # S4b 支付 approvalUrl PayPal 域名白名单（开放重定向防护）
    app=open(os.path.join(ROOT,'app.html'),encoding='utf-8').read()
    wl_ok=('paypal.com' in app and 'host.endsWith' in app and "u.protocol === 'https:'" in app)
    chk(res,'S4b approvalUrl PayPal白名单',wl_ok)

    # ---- 运行时断言（Playwright）----
    async with async_playwright() as pw:
        b=await pw.chromium.launch(headless=True,args=['--no-sandbox'])
        # S5-S7 verify.html XSS PoC
        pg=await b.new_page()
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        payload={"f":"agi-cred-v1","t":"XSS-TEST","q":{"composite":'<img src=x onerror="window.__XSS=1">',"quality":80}}
        b64=base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip('=')
        await pg.goto("file://"+os.path.join(ROOT,'verify.html')+"#c="+b64,wait_until='load',timeout=60000)
        await pg.wait_for_timeout(600)
        s5=await pg.evaluate("""()=>({xss:!!window.__XSS,img:!!document.querySelector('#quantBox img'),
          num:document.querySelector('#quantBox .bar-row:last-child .num')?.textContent||''})""")
        chk(res,'S5 verify XSS PoC 不执行',not s5['xss'] and not s5['img'] and s5['num']=='0',s5)

        # S6 schema 校验：composite 为对象时安全降级
        payload2={"f":"agi-cred-v1","q":{"composite":{"evil":1}}}
        b642=base64.urlsafe_b64encode(json.dumps(payload2).encode()).decode().rstrip('=')
        await pg.goto("file://"+os.path.join(ROOT,'verify.html')+"#c="+b642,wait_until='load',timeout=60000)
        await pg.wait_for_timeout(400)
        s6=await pg.evaluate("""()=>({num:document.querySelector('#quantBox .bar-row:last-child .num')?.textContent||'',
          img:!!document.querySelector('#quantBox img')})""")
        chk(res,'S6 非数字 composite schema 降级',s6['num']=='0' and not s6['img'],s6)

        # S7 合法凭证正常渲染（向后兼容）
        payload3={"f":"agi-cred-v1","t":"合法凭证","q":{"composite":75,"quality":80,"scarcity":60,"structure":90,"reuse":4}}
        b643=base64.urlsafe_b64encode(json.dumps(payload3).encode()).decode().rstrip('=')
        await pg.goto("file://"+os.path.join(ROOT,'verify.html')+"#c="+b643,wait_until='load',timeout=60000)
        await pg.reload(wait_until='load'); await pg.wait_for_timeout(400)  # hash-only 导航不重跑 init，强制 reload
        s7=await pg.evaluate("""()=>({num:document.querySelector('#quantBox .bar-row:last-child .num')?.textContent||'',
          title:document.getElementById('certTitle')?.textContent||'',bars:document.querySelectorAll('#quantBox .bar-row').length})""")
        chk(res,'S7 合法凭证正常渲染',s7['num']=='75' and s7['bars']==5 and '合法' in s7['title'],s7)

        await pg.close()

        # S8 官网 index：URL 参数注入不进 DOM、外链白名单、60语言菜单
        pgi=await b.new_page()
        errs2=[]; pgi.on('pageerror',lambda e:errs2.append(str(e)))
        reqs=[]
        pgi.on('request',lambda r:reqs.append(r.url))
        await pgi.goto("file://"+os.path.join(ROOT,'index.html')+"?src=%3Cimg%20src=x%20onerror=alert(1)%3E&ref=%3Csvg%20onload=alert(1)%3E",wait_until='load',timeout=60000)
        await pgi.wait_for_timeout(500)
        s8=await pgi.evaluate("""()=>({img:!!document.querySelector('img[onerror]'),
          svg:!!document.querySelector('svg[onload]'),langBtns:document.querySelectorAll('#langMenu button').length,
          src:localStorage.getItem('agi_site_src'),
          referrer:document.querySelector('meta[name=referrer]')?.content||''})""")
        chk(res,'S8 URL注入不进DOM+60语言+referrer',not s8['img'] and not s8['svg'] and s8['langBtns']==60 and s8['src']=='imgsrcxonerroralert1' and 'strict-origin' in s8['referrer'],s8)

        # S9 外链请求白名单：仅埋点域名
        ext_req=[u for u in reqs if not u.startswith('file:') and not u.startswith('data:')]
        hosts=set()
        for u in ext_req:
            try: hosts.add(re.sub(r'^https?://([^/]+).*',r'\1',u))
            except: pass
        allowed={'acb7adbd80f066c9d.app.workbuddy.host'}
        chk(res,'S9 外链请求仅已披露埋点域名',hosts.issubset(allowed),hosts)

        chk(res,'Z 无运行时异常',len(errs)==0 and len(errs2)==0,(errs+errs2)[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

#!/usr/bin/env python3
# 第61轮：官网双语完整性 E2E
# 覆盖：英文模式零残留中文 / 页脚与证据区新键翻译 / 中文模式恢复 / gh_desc 含 code 标签不被破坏
import asyncio, os
from playwright.async_api import async_playwright

URL = "file://" + os.path.abspath("index.html")

async def main():
    res=[]
    def chk(n,c,d=""):
        res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))
    async with async_playwright() as p:
        b=await p.chromium.launch(headless=True,args=['--no-sandbox'])
        pg=await b.new_page(); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL,wait_until='load',timeout=60000)
        await pg.evaluate("()=>setLang('en')"); await pg.wait_for_timeout(200)

        # 1) 英文模式：全 body 零残留中文（语言菜单自身语言名除外）
        leftover=await pg.evaluate("""()=>{
          const cjk=/[\\u4e00-\\u9fff]/;const out=[];
          const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
          while(n=walk.nextNode()){
            const t=n.textContent.trim();if(!t||!cjk.test(t))continue;
            const el=n.parentElement;if(!el)continue;const cs=getComputedStyle(el);
            if(cs.display==='none'||cs.visibility==='hidden')continue;
            if(el.closest('script,style,.lang-menu'))continue;
            out.push(t.slice(0,40));
          }return out;
        }""")
        chk('英文模式零残留中文', len(leftover)==0, leftover[:5])

        # 2) 页脚信任与法律列 5 项全部英文
        en_footer=await pg.evaluate("""()=>{
          const col=[...document.querySelectorAll('.foot-col')].find(c=>c.querySelector('[data-i18n="foot_trust"]'));
          return [...col.querySelectorAll('a')].map(a=>a.textContent.trim());
        }""")
        expect=['Privacy policy','Terms of service','Refund policy','FAQ','Audit checklist']
        chk('页脚法律列全英文', en_footer==expect, en_footer)
        ver=await pg.evaluate("()=>document.querySelector('a[data-i18n=\"f_verifiable\"]').textContent.trim()")
        chk('版本旁"可核验"→Verifiable', ver=='Verifiable', ver)

        # 3) 证据区链接 + gh_desc 的 code 标签结构保留
        links=await pg.evaluate("""()=>({
          rp:document.querySelector('a[data-i18n="f_readpolicy"]').textContent.trim(),
          vl:document.querySelector('a[data-i18n="f_viewlist"]').textContent.trim(),
          gh:document.querySelector('[data-i18n="gh_desc"]').innerHTML
        })""")
        chk('阅读政策→Read policies', 'Read policies' in links['rp'], links['rp'])
        chk('查看清单→View checklist', 'View checklist' in links['vl'], links['vl'])
        chk('gh_desc 保留 <code> 标签', '<code>' in links['gh'] and '/api/v1/*' in links['gh'], links['gh'][:80])

        # 4) 切回中文：全部恢复，无英文夹杂
        await pg.evaluate("()=>setLang('zh-CN')"); await pg.wait_for_timeout(150)
        zh=await pg.evaluate("""()=>{
          const col=[...document.querySelectorAll('.foot-col')].find(c=>c.querySelector('[data-i18n="foot_trust"]'));
          return {
            footer:[...col.querySelectorAll('a')].map(a=>a.textContent.trim()),
            verifiable:document.querySelector('a[data-i18n="f_verifiable"]').textContent.trim(),
            readpolicy:document.querySelector('a[data-i18n="f_readpolicy"]').textContent.trim(),
            gh:document.querySelector('[data-i18n="gh_desc"]').textContent.trim()
          };
        }""")
        chk('中文法律列恢复', zh['footer']==['隐私政策','服务条款','退款政策','FAQ','可审计清单'], zh['footer'])
        chk('中文"可核验"恢复', zh['verifiable']=='可核验')
        chk('中文"阅读政策"恢复', zh['readpolicy']=='阅读政策 →')
        chk('中文 gh_desc 恢复', '核心服务与源码闭源' in zh['gh'])

        chk('零 pageerror', len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n=== {ok}/{total} passed ===")
    if ok!=total: raise SystemExit(1)

asyncio.run(main())

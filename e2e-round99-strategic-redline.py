#!/usr/bin/env python3
# 第99轮 · 战略收敛（宪法第八条）：Kill Criteria 内部化
#  killcriteria.html 含6个战略指标+具体阈值+触发动作（暂停投放/缩减预算），属Tier-1战略机密。
#  从公开面内部化：移入 internal/（gitignored, git取消跟踪）、从 sitemap/SW/守卫/E2E 移除。
import asyncio, os, re
from playwright.async_api import async_playwright
ROOT=os.path.abspath('.')

def chk(res,n,c,d=""):
    res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))

async def main():
    res=[]
    # S1 killcriteria 已从公开根目录移除，仅在 internal/（gitignored）
    pub=os.path.exists(os.path.join(ROOT,'killcriteria.html'))
    internal=os.path.exists(os.path.join(ROOT,'internal','killcriteria.html'))
    chk(res,'S1 公开根无killcriteria+内部保留',not pub and internal,{'public':pub,'internal':internal})

    # S2 internal/ 被 gitignore
    gi=open(os.path.join(ROOT,'.gitignore'),encoding='utf-8').read()
    chk(res,'S2 internal/ 已gitignore',re.search(r'^internal/',gi,re.M) is not None)

    # S3 sitemap 不再列出 killcriteria
    sm=open(os.path.join(ROOT,'sitemap.xml'),encoding='utf-8').read()
    chk(res,'S3 sitemap 无killcriteria','killcriteria' not in sm)

    # S4 SW SHELL 不含 killcriteria + 版本 v9x（不写死具体版本，避免正常升级误报）
    sw=open(os.path.join(ROOT,'sw.js'),encoding='utf-8').read()
    shell=sw[sw.find('const SHELL'):sw.find('const SHELL')+900]  # 只看 SHELL 数组段，注释提及不算
    chk(res,'S4 SW SHELL无killcriteria且v9x','killcriteria' not in shell and bool(re.search(r"agi-engine-v9\d",sw)))

    # S5 constitution-check PAGES 与 round98 PAGES 均不含 killcriteria
    cc=open(os.path.join(ROOT,'constitution-check.py'),encoding='utf-8').read()
    e98=open(os.path.join(ROOT,'e2e-round98-site-security.py'),encoding='utf-8').read()
    chk(res,'S5 守卫/E2E清单已清理','killcriteria.html' not in cc and 'killcriteria.html' not in e98)

    # S6 llms.txt 语言数纠偏 60
    llms=open(os.path.join(ROOT,'llms.txt'),encoding='utf-8').read()
    chk(res,'S6 llms 60语言无旧14','60 种语言' in llms and '14 种语言' not in llms)

    # S7 全站公开页无任何战略阈值/触发器字面量
    strategic=['暂停付费投放','缩减悬赏投放','停止扩大渠道预算','提案阈值：D30','提案阈值：累计验签付费','提案阈值：WAS']
    pubfiles=[f for f in os.listdir(ROOT) if f.endswith('.html')]+['brand/index.html']
    leaks=[]
    for f in pubfiles:
        p=os.path.join(ROOT,f)
        if not os.path.exists(p): continue
        raw=open(p,encoding='utf-8').read()
        for s in strategic:
            if s in raw: leaks.append(f+':'+s)
    chk(res,'S7 公开页零战略阈值/触发器',not leaks,leaks[:5])

    # S8 版本 v93（运行时）
    async with async_playwright() as pw:
        b=await pw.chromium.launch(headless=True,args=['--no-sandbox'])
        pg=await b.new_page()
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto("file://"+os.path.join(ROOT,'index.html'),wait_until='load',timeout=60000)
        await pg.wait_for_timeout(400)
        ver=await pg.evaluate("()=>/build v9\\d/.test(document.body.innerText)")
        chk(res,'S8 版本 v9x 运行时',ver)
        chk(res,'Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()

    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

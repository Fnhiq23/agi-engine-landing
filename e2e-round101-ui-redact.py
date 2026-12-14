#!/usr/bin/env python3
# 第101轮 · App 界面文案过度暴露收敛 E2E（宪法第八条：不为诚实裸奔，也不为透明裸奔）
#  用户反馈"模块界面说得太细暴露机密"。整改：去内部编号M03-M20/R50、架构代号
#  (HyperPool/SkillMesh/TrustKernel/CognitionBase/brain L0/六化/超图)、内部技能id、
#  第三方仓库路径；技能清单泛化展示；保留宪法第三条诚实边界声明。
import asyncio, os, re
from playwright.async_api import async_playwright
ROOT=os.path.abspath('.')

# 界面可见面绝不允许出现的内部代号（不含官方公开仓库地址——按97轮判定边界）
FORBID={
 '模块编号':r'\bM\d{2}(?:/M\d{2})?\b',
 '内部代号R':r'\bR\d{2}\b',
 '架构代号':r'(?i)(brain L0|Cognition Base|HyperPool|HyperMem|SkillMesh|SkillGraph|TrustKernel|CognitiveKernel|NeuralEngine|ReasoningEngine|SoulWeave|CapabilityAdapt|CognitionBase|六化|超图|hypergraph|可信认知层|统一大脑模型|认知底座|大脑超图|本轮只落地|三层架构|第\d+轮)',
 '内部技能id':r'(?i)(agi-audit|agi-build-verify|agi-pwa-maintain|agi-i18n-consistency|spec-driven-development|mcp-builder|react-best-practices|systematic-debugging)',
 '第三方仓库路径':r'(?i)(anthropics/skills|ComposioHQ|awesome-claude|addyosmani/agent-skills|obra/superpowers|github\.com/anthropics|github\.com/obra)',
}
# 必须保留的诚实边界声明（宪法第三条，防过度删减）
HONESTY=[
 r'不是生物神经元',r'no autonomous consciousness|不含自主意识',
 r'cross-device sync requires a backend|跨设备.*需要后端|同步需要后端',
 r'not theorem proofs|不是数学定理证明',r'语料零上传|never uploaded',
]

def chk(res,n,c,d=""):
    res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))

async def main():
    res=[]
    async with async_playwright() as pw:
        b=await pw.chromium.launch(headless=True,args=['--no-sandbox'])
        pg=await b.new_page()
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto("file://"+os.path.join(ROOT,'app.html'),wait_until='load',timeout=60000)
        await pg.wait_for_timeout(500)

        # S1 11 Tab 运行时可见文本零内部代号
        tabs=['home','chat','memory','identity','knowledge','vault','social','earn','settings','pro','govern']
        hits={}
        for t in tabs:
            txt=await pg.evaluate("""(t)=>{try{switchTab(t)}catch(e){return ''};const el=document.getElementById('tab-'+t);return el?el.innerText:''}""",t)
            for n,p in FORBID.items():
                m=[x.strip()[:90] for x in txt.split('\n') if re.search(p,x)]
                if m: hits.setdefault(n,[]).extend([(t,x) for x in m[:3]])
        chk(res,'S1 全Tab可见文本零内部代号',not hits,hits)

        # S2 技能下拉框 option 不暴露内部 id（中英双语各验）
        opts=await pg.evaluate("""()=>[...document.querySelectorAll('#chatSkillSelect option')].map(x=>x.textContent)""")
        bad_opts=[o for o in opts if re.search(r'(?i)(agi-|gh-|spec-driven|mcp-builder|react-best|systematic-debug)',o)]
        chk(res,'S2 技能下拉无内部id',not bad_opts and len(opts)>=50,{'n':len(opts),'bad':bad_opts[:5]})

        # S3 英文界面技能显示通用名（切到 en 抽取）
        await pg.evaluate("""()=>{try{setLang('en')}catch(e){}}""")
        await pg.wait_for_timeout(250)
        en_opts=await pg.evaluate("""()=>[...document.querySelectorAll('#chatSkillSelect option')].map(x=>x.textContent)""")
        bad_en=[o for o in en_opts if re.search(r'(?i)(agi-audit|agi-build-verify|spec-driven-development|mcp-builder|systematic-debugging)',o)]
        chk(res,'S3 英文界面技能名泛化',not bad_en,bad_en[:5])
        await pg.evaluate("""()=>{try{setLang('zh-CN')}catch(e){}}""")
        await pg.wait_for_timeout(200)

        # S4 蒸馏列表汇总展示（不逐张列技能名/仓库路径）
        vt=await pg.evaluate("""()=>{try{switchTab('vault')}catch(e){};const el=document.getElementById('distillList');return el?el.innerText:''}""")
        chk(res,'S4 蒸馏列表汇总不列明细',
            'anthropics' not in vt.lower() and 'canvas-design' not in vt.lower() and len(vt)<500,
            vt[:200])

        # S5 诚实边界声明仍在（防过度删减）
        alltext=' '.join([await pg.evaluate("""(t)=>{try{switchTab(t)}catch(e){};const el=document.getElementById('tab-'+t);return el?el.innerText:''}""",t) for t in tabs])
        missing=[p for p in HONESTY if not re.search(p,alltext,re.I)]
        chk(res,'S5 诚实边界声明保留',not missing,missing)

        # S6 i18n 字典零内部代号
        d=open(os.path.join(ROOT,'app.html'),encoding='utf-8').read()
        dict_hits=[]
        for name in ['I18N','I18N_EXTRA']:
            m=re.search(r'const '+name+r'\s*=\s*(\{.*?\});',d,re.S)
            if not m: continue
            for v in re.findall(r':\s*"((?:[^"\\]|\\.)*)"',m.group(1)):
                if re.search(FORBID['架构代号'],v) or re.search(FORBID['内部技能id'],v):
                    dict_hits.append(v[:60])
        chk(res,'S6 i18n字典零内部代号',not dict_hits,dict_hits[:5])

        # S7 官方公开仓库地址保留（按97轮判定边界，不算机密）
        has_repo='github.com/Fnhiq23/agi-engine-landing' in d
        chk(res,'S7 官方公开仓库保留(非机密)',has_repo)

        chk(res,'Z 无运行时异常',not errs,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

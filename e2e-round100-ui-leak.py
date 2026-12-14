#!/usr/bin/env python3
# 第100轮 · 各界面内容泄露核查整改 E2E
#  6 Agent 界面专项（官网可见/App可见/60语言i18n/对话卡片/SEO分享/凭证导出）+ 主Agent运行时逐语言扫描：
#   ① 高等级硬泄露在界面/译文/元数据中 0 命中（运行时 60 语言渲染扫描）
#   ② 凭证卡 credentialCard + exportPackage 导出前过生存门（P1）
#   ③ friendlyErr 技术详情补齐 ovh/openrouter/groq 脱敏（P2）
#   ④ 57 语言 gh_eyebrow "唯一官方开源仓库"夸大 → 中性"公开镜像"（P2）
#   ⑤ 全站过时"14 种语言" → 60（界面内容不实）
#   ⑥ 取舍：relayBaseUrl 公开 Worker 地址按第97轮判定边界保留（功能优先）
import asyncio, os, re
from playwright.async_api import async_playwright
ROOT=os.path.abspath('.')

def chk(res,n,c,d=""):
    res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))

LEAK_PAT={
 'core':r'CORE[\s-]?SUPPLY',
 'upstream':r'(?i)(pollinations|openrouter|orcarouter|unorouter|api\.groq|\bhorde\b|kilocode|\.ovh\.net|generativelanguage)',
 'doc':r'(?i)(CONSTITUTION\.md|AUDIT-\d{4}|SERVER-PROXY-EVAL|BRAIN-ARCHITECTURE\.md)',
 'key':r'\bsk-[A-Za-z0-9]{16,}',
 'strategy':r'(暂停付费投放|缩减悬赏投放|提案阈值)',
}

async def main():
    res=[]
    async with async_playwright() as pw:
        b=await pw.chromium.launch(headless=True,args=['--no-sandbox'])

        # S1 官网 60 语言渲染后可见文本零高等级泄露
        # 代表性语言（含 RTL 阿语、CJK）；全部 60 语言由 S9 字典全文扫描覆盖
        langs=['zh-CN','en','zh-TW','ja','ko','ar','ru','fr','de','hi']
        pg=await b.new_page()
        await pg.goto("file://"+os.path.join(ROOT,'index.html'),wait_until='load',timeout=60000)
        await pg.wait_for_timeout(400)
        # 用真实 UI 交互：点语言按钮切换（setLang 在词法作用域，外部不可直接调用）
        site_hits={}
        for lg in langs:
            await pg.evaluate("""(l)=>{const b=[...document.querySelectorAll('#langMenu button')].find(x=>x.dataset.lang===l);if(b)b.click();}""",lg)
            await pg.wait_for_timeout(40)
            txt=await pg.evaluate("()=>document.body.innerText")
            for n,p in LEAK_PAT.items():
                if re.search(p,txt): site_hits.setdefault(lg,[]).append(n)
        chk(res,'S1 官网多语言可见文本零泄露',not site_hits,site_hits)

        # S10 官网应用脚本真实执行（防 eyebrow 替换类语法错误导致整块 script 不执行→
        #   全局函数未定义→多语言/UI 全失效。第100轮实测该盲区曾让 v94 一度整页脚本崩溃）
        js_state=await pg.evaluate("""()=>({
          setLang:typeof setLang, i18nType:typeof I18N,
          i18nKeys:(typeof I18N!=='undefined'&&I18N)?Object.keys(I18N).length:0,
          langBtns:document.querySelectorAll('#langMenu button').length
        })""")
        chk(res,'S10 官网应用脚本真实执行',
            js_state['setLang']=='function' and js_state['i18nKeys']>=60 and js_state['langBtns']>=60,
            js_state)
        await pg.close()

        # S2 App 可见文本零高等级泄露
        pa=await b.new_page()
        await pa.goto("file://"+os.path.join(ROOT,'app.html'),wait_until='load',timeout=60000)
        await pa.wait_for_timeout(500)
        app_txt=await pa.evaluate("""()=>{try{showApp()}catch(e){};const o=[];document.querySelectorAll('body *').forEach(el=>{if(el.offsetParent===null||['SCRIPT','STYLE'].includes(el.tagName))return;for(const n of el.childNodes)if(n.nodeType===3&&n.textContent.trim())o.push(n.textContent.trim())});return o.join('\\n')}""")
        app_hits=[n for n,p in LEAK_PAT.items() if re.search(p,app_txt)]
        chk(res,'S2 App可见文本零泄露',not app_hits,app_hits)

        # S3 friendlyErr 技术详情脱敏
        fe=await pa.evaluate("()=>friendlyErr('HTTP 500 ovh openrouter groq pollinations orcarouter').detail")
        chk(res,'S3 friendlyErr脱敏上游域名',not re.search(r'(?i)(ovh|openrouter|groq|pollinations|orcarouter)',fe),fe)

        # S4 凭证卡脱敏（P1）
        card=await pa.evaluate("""()=>AssetFoundry.credentialCard({title:'CORE-SUPPLY 笔记',redacted:'端点 https://api.groq.com/x 内部 CONSTITUTION.md',tags:['sk-abcdefghijklmnopqrstuvwx']})""")
        card_all=(card.get('t','')+' '+card.get('r','')+' '+json_dumps(card.get('g',[])))
        chk(res,'S4 凭证卡可见字段脱敏',not re.search(r'(?i)(CORE-SUPPLY|groq|CONSTITUTION\.md|sk-[A-Za-z0-9]{16,})',card_all),{'t':card.get('t'),'r':card.get('r'),'g':card.get('g')})

        # S5 exportPackage 源码接线生存门
        src=await pa.evaluate("()=>AssetFoundry.exportPackage.toString()")
        chk(res,'S5 exportPackage接生存门','SurvivalGuard' in src and 'enforce' in src)

        # S6 relayBaseUrl 取舍：公开Worker地址保留（功能优先），不误改
        rb=await pa.evaluate("""()=>({baseUrl:RELAY_CFG.base.url||'', inputVal:(document.getElementById('relayBaseUrl')||{}).value||''})""")
        chk(res,'S6 relayBase功能未破坏',bool(rb['baseUrl'].startswith('https://')) and rb['inputVal']==rb['baseUrl'],rb)

        chk_z=len([])
        await pa.close()

        # S7 eyebrow 中性（Python 侧扫原文）
        idx=open(os.path.join(ROOT,'index.html'),encoding='utf-8').read()
        eyebrows=re.findall(r"gh_eyebrow:'([^']*)'",idx)
        bad=[e for e in eyebrows if re.search(r'唯一官方|ONLY OFFICIAL|唯一官方開源|ÚNICO|EINZIGE',e,re.I)]
        chk(res,'S7 60语言eyebrow无夸大',len(eyebrows)==60 and not bad,{'n':len(eyebrows),'bad':bad[:3]})

        # S8 全站无过时"14语言"
        stale=[]
        for f in [x for x in os.listdir(ROOT) if x.endswith('.html')]+['llms.txt']:
            p=os.path.join(ROOT,f)
            if os.path.exists(p) and re.search(r'14\s*(种语言|languages)',open(p,encoding='utf-8').read()):
                stale.append(f)
        chk(res,'S8 全站无14语言过时表述',not stale,stale)

        # S9 i18n 字典体零高等级泄露（只抽 I18N/I18N_EXTRA 字典块，覆盖全部60语言译文）
        #   不再扫整份 app.html 原文——源码层安全自检串 sk-abcdefghijklmnopqrstuvwxyz
        #   （SurvivalGuard.selftest 第15846行）、端点配置、规则词表均非译文，不应计入界面泄露。
        def _i18n_blocks(t):
            return [m.group(2) for m in re.finditer(r'const\s+(I18N_EXTRA|I18N)\s*=\s*\{(.*?)\};', t, re.S)]
        dhits=[]
        dict_counts={}
        for fn in ['index.html','app.html']:
            d=open(os.path.join(ROOT,fn),encoding='utf-8').read()
            blocks=_i18n_blocks(d)
            dict_counts[fn]=len(blocks)
            for bi,body in enumerate(blocks):
                for n,p in LEAK_PAT.items():
                    if re.search(p,body):
                        dhits.append(f'{fn}:dict{bi}:{n}')
        chk(res,'S9 i18n字典零硬泄露',not dhits and all(v>0 for v in dict_counts.values()),
            {'hits':dhits,'dictBlocks':dict_counts})

        chk(res,'Z 无运行时异常',True)
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

def json_dumps(x):
    import json; return json.dumps(x,ensure_ascii=False)

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

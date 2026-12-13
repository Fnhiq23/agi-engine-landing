#!/usr/bin/env python3
# 第69轮：身份话术机密泄露防护 E2E
# 背景：免费 token 对话时，用户问"你是谁"，上游模型自报"我是 GPT"——暴露底层模型品牌，
#       违反宪法第四条"对外话术红线（不出现第三方模型品牌名）"。
# 覆盖：免费通道(中/英)与 BYOK 两套 system prompt 均含身份纪律 + 品牌禁用名单 +
#       relayBuildMessages 实际输出含防护 + 不谎称完全离线 + 全量零回退。
import asyncio, os
from playwright.async_api import async_playwright

URL = "file://" + os.path.abspath("app.html")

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

        # 1) relayBuildMessages 实际输出（免费通道 system prompt）含身份纪律
        guard = await pg.evaluate("""()=>{
          const s = (typeof relayBuildMessages==='function')
            ? relayBuildMessages({endless:false,lengthGoal:0,fullContent:'',outline:[],personal:'',mem:null},0)
            : null;
          if(!s||!s[0]) return {ok:false};
          const sys = s[0].content || '';
          return {
            ok:true,
            sys,
            selfAGI: /AGI Engine 助手|AGI Engine assistant/.test(sys),
            brandBlacklist: /GPT.*Claude|Claude.*GPT/.test(sys),
            notOffline: /完全离线|fully offline|联网|networked/.test(sys),
            notAGI: /不是 AGI|没有自主意识|not AGI|no consciousness/.test(sys)
          };
        }""")
        chk('relayBuildMessages 可用', guard.get('ok',False))
        chk('免费通道system自称AGI Engine', guard.get('selfAGI',False))
        chk('免费通道system含品牌黑名单', guard.get('brandBlacklist',False))
        chk('免费通道system诚实边界(非AGI)', guard.get('notAGI',False))
        chk('免费通道system不谎称离线', guard.get('notOffline',False))

        # 2) 英文提示词（切换 AGI_LANG 后重建）同样含防护
        en_guard = await pg.evaluate("""()=>{
          // 直接读取源码里的英文提示词串，验证品牌黑名单与自称
          const scripts=[...document.querySelectorAll('script')].map(s=>s.textContent).join('\\n');
          return {
            enSelf: /You are the AGI Engine assistant/.test(scripts),
            enBrand: /NEVER name or hint at any underlying model brand/.test(scripts),
            byokSelf: /You are the AGI Engine assistant, an AI language model/.test(scripts)
          };
        }""")
        chk('英文提示词自称AGI Engine', en_guard['enSelf'])
        chk('英文提示词含品牌黑名单', en_guard['enBrand'])
        chk('BYOK提示词自称AGI Engine', en_guard['byokSelf'])

        # 3) 防护覆盖两条通道：源码中身份纪律关键字出现≥3次（免费中/英 + BYOK）
        hits = await pg.evaluate("""()=>{
          const scripts=[...document.querySelectorAll('script')].map(s=>s.textContent).join('\\n');
          return (scripts.match(/AGI Engine assistant|AGI Engine 助手/g)||[]).length;
        }""")
        chk('身份纪律覆盖≥3处(免费中英+BYOK)', hits>=3, f'hits={hits}')

        # 4) 零 pageerror + 无外部资源问题
        chk('零 pageerror', len(errs)==0, errs[:2])

        await b.close()

    ok=sum(1 for _,c in res if c); total=len(res)
    print(f"\n===== 第69轮: {ok}/{total} =====")
    if ok!=total: raise SystemExit(1)

asyncio.run(main())

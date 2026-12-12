#!/usr/bin/env python3
# 第21轮第二/三块：付费话术诚实化 + 记忆回执/留存钩子 E2E
import asyncio, os, json, re
from playwright.async_api import async_playwright
APP="file://"+os.path.abspath("app.html")
SRC=open("app.html",encoding="utf-8").read()
R=[]
def chk(n,c,d=""): R.append((n,bool(c),d))

async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(headless=True,args=["--no-sandbox"])
    pg=await b.new_page(); errs=[]
    pg.on("pageerror",lambda e: errs.append(str(e)))
    await pg.goto(APP,wait_until="domcontentloaded"); await pg.wait_for_timeout(700)

    # 1) I18N 无夸大话术
    bad=await pg.evaluate("""() => {
      const out=[];
      for(const lang in I18N){for(const k in I18N[lang]){
        const v=String(I18N[lang][k]||'').toLowerCase();
        if(/unlimited memory|无限记忆|無限記憶|无限本地|unlimited local memory|no hard cap|没有硬性上限/.test(v)) out.push(lang+'.'+k);
      }} return out;
    }""")
    chk("I18N无夸大无限话术",len(bad)==0,str(bad[:5]))
    chk("JS动态文案无夸大",not any(x in SRC for x in ['无限本地记忆','unlimited local memory','没有硬性上限','no hard cap']))
    # 2) 新话术存在
    chk("pw_f1改加密备份口径", "Encrypted backup + larger local memory" in SRC)
    chk("cta_why改诚实口径", "larger local capacity" in SRC)
    # 3) pricing.html 未被动（诚实基线保留）
    pr=open("pricing.html",encoding="utf-8").read()
    chk("pricing诚实标注保留", "规划中" in pr and "不承诺" in pr)

    # 4) 记忆回执：函数存在 + 生成 HTML
    rb=await pg.evaluate("""() => {
      const html = chatRecallBadgeHtml([
        {title:'学习', day:'2026-12-01', q:'我在学Python'},
        {title:'宠物', day:'2026-12-05', q:'养了只猫叫小雪'}
      ]);
      return { html, empty: chatRecallBadgeHtml([]) };
    }""")
    chk("回执显示条数",("2 段记录" in rb["html"] or "2 note" in rb["html"]), rb["html"][:120])
    chk("回执含真实片段","小雪" in rb["html"] and "学习" in rb["html"])
    chk("回执可展开(details)","<details" in rb["html"])
    chk("无来源时不显示",rb["empty"]=="")
    chk("回执声明非强引用",("是否采用由回答本身决定" in rb["html"] or "up to the answer itself" in rb["html"]))

    # 5) buildPersonalContext 记录来源到 chatRecallSources
    rec=await pg.evaluate("""() => {
      // 构造两个会话：当前 + 其它（含可命中 Q&A）
      GAME.chatSessions = [
        {id:'a',title:'宠物',messages:[{role:'user',content:'我养了一只叫小雪的猫',time:new Date().toISOString()},{role:'assistant',content:'记住了',time:new Date().toISOString()}]},
        {id:'b',title:'学习',messages:[{role:'user',content:'我在学Python',time:new Date().toISOString()},{role:'assistant',content:'好的',time:new Date().toISOString()}]}
      ];
      GAME.activeSessionId='b';
      chatRecallSources=[];
      const ctx = buildPersonalContext('我的猫叫什么', {lang:'zh',excludeSessionId:'b'});
      return { sources: chatRecallSources.slice(), hasPast: ctx.includes('过往对话')||ctx.includes('PAST') };
    }""")
    chk("跨会话命中记录到回执来源",len(rec["sources"])>=1,str(rec["sources"])[:150])
    chk("上下文含过往对话段",rec["hasPast"])

    # 6) 首条记忆引导钩子存在
    chk("首条记忆引导钩子","First memory saved" in SRC or "已存下第一条记忆" in SRC)

    chk("0运行时错误",len(errs)==0,"; ".join(errs[:3]))
    await b.close()
  ok=sum(1 for _,c,_ in R if c)
  for n,c,d in R: print(("PASS " if c else "FAIL ")+n+(("  :: "+d) if d and not c else ""))
  print(f"\n结果: {ok}/{len(R)} 通过")
  return 0 if ok==len(R) else 1

if __name__=="__main__": raise SystemExit(asyncio.run(main()))

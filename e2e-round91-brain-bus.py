#!/usr/bin/env python3
# 第91轮：技能总动态超图作为大脑一部分 + 大脑总线统一编排 + 语言包参与对话
#  缺口1：skillBrain（频次/共现/近因）只在保险库UI画图，从未召回进对话 → 新增 SkillGraph.recallForChat 接入 buildPersonalContext
#  缺口2：各引擎各自召回各自拼接、无统一编排 → 新增 BrainBus 统一寻址/召回/去重/预算/诚信门
#  缺口3：注入说明硬编码中英二元，语言包没参与 → BrainBus.LABELS 14语言标签随 AGI_LANG
#  诚实边界：本机确定性启发式、非语义理解、非AI已执行、非能力认证、未接入外部生态。
import asyncio, os
from playwright.async_api import async_playwright
URL = "file://" + os.path.abspath("app.html")

async def main():
    res=[]
    def chk(n,c,d=""):
        res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))
    async with async_playwright() as p:
        b=await p.chromium.launch(headless=True,args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':390,'height':844})
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL,wait_until='load',timeout=60000); await pg.wait_for_timeout(400)
        await pg.evaluate("()=>{ showApp(); switchTab('chat'); }")
        await pg.wait_for_timeout(200)

        # B1 大脑总线 + 技能图谱接口存在
        b1=await pg.evaluate("()=>typeof BrainBus!=='undefined'&&typeof BrainBus.orchestrate==='function'&&typeof BrainBus.status==='function'&&typeof SkillGraph!=='undefined'&&typeof SkillGraph.recallForChat==='function'")
        chk('B1 大脑总线与技能图谱接口存在',b1,b1)

        # B2 注册源齐全（技能超图/知识超图/灵魂层/认知底座/神经/推理/记忆/知识）
        b2=await pg.evaluate("()=>{const s=BrainBus.status();return s.sources.length>=6&&s.sources.indexOf('skillgraph')>=0&&s.sources.indexOf('hyperpool')>=0&&s.budget>0;}")
        chk('B2 统一寻址清单齐全',b2,b2)

        # B3 技能图谱空时零命中（新用户诚实不注入）
        b3=await pg.evaluate("()=>{ GAME.skillBrain={usage:{},edges:{},lastActive:[],generation:0}; return SkillGraph.recallForChat('写邮件',3).length===0; }")
        chk('B3 图谱空零命中',b3,b3)

        # B4 喂真实使用痕迹后按频次+任务命中召回
        b4=await pg.evaluate("""()=>{
          GAME.skillBrain={usage:{},edges:{},lastActive:[],generation:0};
          skillRecordUse(['email-writer']);skillRecordUse(['email-writer']);skillRecordUse(['email-writer']);
          skillRecordUse(['email-writer','summarize']);skillRecordUse(['email-writer','summarize']);
          const hits=SkillGraph.recallForChat('帮我写一封邮件',3);
          return {n:hits.length, top:hits[0]&&hits[0].id, freq:hits[0]&&hits[0].freq, score:hits[0]&&hits[0].score};
        }""")
        chk('B4 频次+任务命中召回',b4['n']>0 and b4['top']=='email-writer' and b4['freq']==5 and b4['score']>3,b4)

        # B5 近因加权：lastActive 第一名加分
        b5=await pg.evaluate("""()=>{
          const a=SkillGraph.recallForChat('邮件',3).find(x=>x.id==='summarize');
          return !!a && a.lastIndex>=0;
        }""")
        chk('B5 近因/共现加权生效',b5,b5)

        # B6 技能图谱接入对话：buildPersonalContext 注入技能习惯段 + 来源卡
        b6=await pg.evaluate("""()=>{
          chatRecallCards=[]; chatRecallSources=[];
          const ctx=buildPersonalContext('帮我写一封邮件',{lang:'zh'});
          const card=chatRecallCards.some(c=>c.source==='skillgraph');
          return {hasText:/技能习惯|Skill habits|大脑协同|Brain sync/.test(ctx), card, len:ctx.length};
        }""")
        chk('B6 技能图谱进对话正文',b6['hasText'],b6)
        chk('B7 技能图谱来源卡可见',b6['card'],b6)

        # B8 语言包参与：14 语言标签随 AGI_LANG 切换
        b8=await pg.evaluate("""()=>{
          const old=AGI_LANG; const r={};
          ['zh-CN','ja','fr','es','ar','en'].forEach(c=>{AGI_LANG=c;r[c]=BrainBus.L('brain');});
          AGI_LANG=old;
          return r;
        }""")
        distinct=set(b8.values())
        chk('B8 语言包标签随语言切换',len(distinct)>=5 and b8['zh-CN']!=b8['en'],b8)

        # B9 大脑总线编排：去重 + 预算封顶
        b9=await pg.evaluate("""()=>{
          const r=BrainBus.orchestrate('帮我写一封邮件',{perSource:3,budget:300});
          return {count:r.count,chars:r.chars,budget:300,within:r.chars<=300,sources:r.sources};
        }""")
        chk('B9 统一编排预算封顶',b9['within'] and b9['count']>=1,b9)

        # B10 跨源去重：同一 body 只留一次
        b10=await pg.evaluate("""()=>{
          const r=BrainBus.orchestrate('总结记忆',{perSource:3,budget:9000});
          const lines=r.text.split('\\n').filter(Boolean).map(s=>s.replace(/^- \\[.*?\\] /,''));
          return lines.length===new Set(lines).size;
        }""")
        chk('B10 跨源去重',b10,b10)

        # B11 sendChat 两条路径都过 buildPersonalContext（大脑统一供给）
        b11=await pg.evaluate("""()=>{const s=eval('sendChat').toString();
          return (s.match(/buildPersonalContext/g)||[]).length>=2; }""")
        chk('B11 两模型路径都过统一上下文',b11,b11)

        # B12 诚实边界文案保留
        b12=await pg.evaluate("""()=>{
          chatRecallCards=[];const ctx=buildPersonalContext('邮件',{lang:'en'});
          return /NOT a verified capability|not AI-executed|no external ecosystem|NOT a verified/i.test(ctx);
        }""")
        chk('B12 诚实边界保留',b12,b12)

        # B13 零运行时异常
        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

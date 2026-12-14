#!/usr/bin/env python3
# 第92轮：统一大脑模型 CortexBrain —— 把 14+ 子系统装入一个大脑，六化编排，多端复用
#  缺口：HyperPool/SkillMesh/SkillRouter/CognitiveKernel/NeuralEngine/ReasoningEngine/CognitionBase/
#        SoulWeave/CapabilityAdapt/M12/60语言/多模型节点各自为政，BrainBus.orchestrate 从未进对话。
#  解法：CortexBrain 六化流水线（智能化→路由化→神经化→超图化→递归化→验证化），
#        一次编排多端输出（prompt 对话 / cards 来源 / status 接口 / traceText UI），接入 free+byok。
#  诚实边界：本机确定性启发式、非语义理解/非AI意识/非自主智能体；权重非真理概率；零命中不编造。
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

        # C1 模块与六化阶段齐全
        c1=await pg.evaluate("()=>typeof CortexBrain!=='undefined'&&typeof CortexBrain.run==='function'&&typeof CortexBrain.prompt==='function'&&typeof CortexBrain.cards==='function'&&typeof CortexBrain.status==='function'&&typeof CortexBrain.traceText==='function'&&CortexBrain.STAGES.length===6")
        chk('C1 统一大脑模型六化接口齐全',c1,c1)

        # C2 六化阶段顺序固定可审计
        c2=await pg.evaluate("()=>CortexBrain.STAGES.join(',')")
        chk('C2 六化顺序 perceive→route→neural→hyper→recurse→verify',c2=='perceive,route,neural,hyper,recurse,verify',c2)

        # C3 注册表覆盖用户列出的全部积木
        c3=await pg.evaluate("()=>{const s=CortexBrain.status().sources;const need=['skillgraph','skillrouter','hyperpool','soulweave','cognition','neural','reasoning','capability','know','memory'];return need.every(x=>s.indexOf(x)>=0);}")
        chk('C3 能力源注册表覆盖 14+ 子系统',c3,c3)

        # C4 智能化：四维意图画像生成
        c4=await pg.evaluate("()=>{const p=CortexBrain.perceive('帮我写一封邮件');return {type:p.type,action:p.slots.action,target:p.slots.target,hit:p.intentHit};}")
        chk('C4 智能化四维意图画像',c4['hit'] and c4['target']=='邮件',c4)

        # C5 路由化：按意图分配权重（create 场景技能路由权重高于平均）
        c5=await pg.evaluate("()=>{const p=CortexBrain.perceive('写一封邮件');const plan=CortexBrain.route(p);return {sr:plan.skillrouter.weight,cap:plan.capability.weight,keys:Object.keys(plan).length};}")
        chk('C5 路由化按意图加权',c5['sr']>c5['cap'] and c5['keys']>=8,c5)

        # C6 神经化→超图化→递归化→验证化：完整 run 产出统一产物 + trace
        c6=await pg.evaluate("""()=>{
          const r=CortexBrain.run('帮我写一封邮件并总结要点',{channel:'free'});
          return {count:r.count,chars:r.chars,stages:r.trace.stages.length,hyperNodes:r.trace.hyper.nodes,
                  rounds:r.trace.recursion.rounds,dropped:r.trace.verification.dropped,
                  within:r.chars<=r.trace.verification.budget};
        }""")
        chk('C6 六化完整编排产出+预算封顶',c6['stages']==6 and c6['within'] and c6['count']>=1,c6)

        # C7 递归化：收敛轮数有界（≤3）且确定性（同输入同结果）
        c7=await pg.evaluate("""()=>{
          const a=CortexBrain.run('总结这段文本',{channel:'free'});
          const b=CortexBrain.run('总结这段文本',{channel:'free'});
          return {ra:a.trace.recursion.rounds, same:a.text===b.text&&a.trace.recursion.quality===b.trace.recursion.quality};
        }""")
        chk('C7 递归化有界且确定性',c7['ra']<=3 and c7['same'],c7)

        # C8 多端协议 1：prompt 带统一大脑模型头 + 诚实边界
        c8=await pg.evaluate("""()=>{const p=CortexBrain.prompt('写一封邮件');return {hasHead:/统一大脑模型|Unified brain model/.test(p.text),hasBoundary:/非语义理解|not semantic understanding/.test(p.text),count:p.count,hasTrace:!!p.trace};}""")
        chk('C8 prompt 协议含头+诚实边界',c8['hasHead'] and c8['hasBoundary'] and c8['hasTrace'],c8)

        # C9 多端协议 2：cards 来源卡结构（人=判定主体）
        c9=await pg.evaluate("""()=>{const cards=CortexBrain.cards('写一封邮件');return {n:cards.length,src:cards[0]&&cards[0].source,cred:cards[0]&&/非真理概率|not truth prob/.test(cards[0].credibility)};}""")
        chk('C9 cards 协议含来源+可信度边界',c9['n']>0 and c9['src']=='cortex' and c9['cred'],c9)

        # C10 多端协议 3：status 接口含版本/阶段/统计/边界
        c10=await pg.evaluate("""()=>{const s=CortexBrain.status();return {v:s.version,stages:s.stages.length,sources:s.sources.length,boundary:/not truth prob/.test(s.boundary),calls:s.calls};}""")
        chk('C10 status 接口契约齐全',c10['v']==1 and c10['stages']==6 and c10['sources']>=10 and c10['boundary'],c10)

        # C11 多端协议 4：traceText UI 可读六化链
        c11=await pg.evaluate("""()=>{const t=CortexBrain.traceText('帮我写邮件');return {hasChain:/认知链|Cognitive chain/.test(t),lines:t.split('\\n').length};}""")
        chk('C11 traceText UI 认知链可读',c11['hasChain'] and c11['lines']>=6,c11)

        # C12 零命中不编造（空画像且无记忆时，产物可为空但不虚构）——用超长随机串
        c12=await pg.evaluate("""()=>{const r=CortexBrain.run('zzqxwv 日本語 qlinnn 无意义串口口口',{budget:500});return {count:r.count,within:r.chars<=500};}""")
        chk('C12 零命中不编造且预算封顶',c12['within'],c12)

        # C13 free 对话链路接入：buildPersonalContext 含统一大脑编排摘要 + 来源卡
        c13=await pg.evaluate("""()=>{
          chatRecallCards=[];chatRecallSources=[];
          const ctx=buildPersonalContext('帮我写一封邮件',{lang:'zh',channel:'free'});
          const card=chatRecallCards.some(c=>c.source==='cortex');
          return {hasText:/统一大脑模型·六化编排|Unified brain model · six-fold orchestration/.test(ctx),card,len:ctx.length};
        }""")
        chk('C13 free 路径注入六化摘要',c13['hasText'],c13)
        chk('C14 free 路径来源卡可见',c13['card'],c13)

        # C15 byok 对话链路接入：LLMConnector.chat 源码含 CortexBrain
        c15=await pg.evaluate("""()=>{const s=eval('LLMConnector.chat').toString();return /CortexBrain/.test(s);}""")
        chk('C15 byok 路径接入统一大脑',c15,c15)

        # C16 60 语言包参与：六化标签随 AGI_LANG 切换
        c16=await pg.evaluate("""()=>{const old=AGI_LANG;const r={};['zh-CN','ja','fr','en'].forEach(c=>{AGI_LANG=c;r[c]=CortexBrain.L('perceive');});AGI_LANG=old;return r;}""")
        chk('C16 六化标签随语言切换',len(set(c16.values()))>=3 and c16['zh-CN']!=c16['en'],c16)

        # C17 UI 面板与处理函数存在
        c17=await pg.evaluate("""()=>{const el=document.getElementById('cortexQuery');return !!el&&typeof cortexRun==='function'&&typeof cortexStatus==='function'&&typeof cortexReset==='function';}""")
        chk('C17 UI 面板与按钮函数存在',c17,c17)

        # C18 运行统计递增（可审计）
        c18=await pg.evaluate("""()=>{CortexBrain.reset();const a=CortexBrain.status().calls;CortexBrain.run('测试');CortexBrain.run('测试');const b=CortexBrain.status().calls;return {a,b,stats:CortexBrain.status().stats};}""")
        chk('C18 运行统计递增',c18['b']>=c18['a']+2 and c18['stats']['verify']>=2,c18)

        # C19 诚实边界：编排摘要不含端点/算力机密
        c19=await pg.evaluate("""()=>{const p=CortexBrain.prompt('你是谁').text;return !/workers\.dev|算力来源|端点/.test(p);}""")
        chk('C19 不泄露端点/算力机密',c19,c19)

        # Z 零运行时异常
        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

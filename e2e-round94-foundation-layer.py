#!/usr/bin/env python3
# 第94轮：把「数学公式 / 微物理 / 验证」三引擎正式升格为 CortexBrain 的显式底座层 (L0 FOUNDATION)
#  设计：三引擎是大脑里唯一提供「确定性定量计算」的底座——其余能力源只做召回/排序/编排。
#  接线五处：① foundation() 自描述接口 ② REGISTRY.tier + route 加权调度
#           ③ status()/trace/run.trace 暴露 ④ UI 面板徽标+详情按钮 ⑤ 诚实边界机器化。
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

        # F1 foundation() 接口存在且返回底座自描述
        f1=await pg.evaluate("""()=>{const f=CortexBrain.foundation();return {id:f.id,tier:f.tier,n:f.engines.length,label:!!f.label,boundary:!!f.boundary};}""")
        chk('F1 foundation 接口返回底座自描述',f1['id']=='cognition' and f1['tier']=='foundation' and f1['n']==3 and f1['boundary'],f1)

        # F2 三引擎齐全（数学/微物理/验证）
        f2=await pg.evaluate("()=>CortexBrain.foundation().engines.map(e=>e.id).join(',')")
        chk('F2 三引擎 math/physics/verify 齐全',f2=='math,physics,verify',f2)

        # F3 底座可用性 + 三处接线真实（registry/brainBus/chatRecall）
        f3=await pg.evaluate("""()=>{const f=CortexBrain.foundation();return {avail:f.available,w:f.wired};}""")
        chk('F3 三引擎可用且三处接线为 true',f3['avail'] and f3['w']['registry'] and f3['w']['brainBus'] and f3['w']['chatRecall'],f3)

        # F4 REGISTRY 里 cognition 标记为 foundation tier
        f4=await pg.evaluate("""()=>{const s=CortexBrain.status();return s.sources.indexOf('cognition')>=0 && s.foundation && s.foundation.tier==='foundation';}""")
        chk('F4 REGISTRY 底座标记 + status 暴露',f4,f4)

        # F5 route 里底座 tier 正确带出 + 权重加成（verify 类任务底座权重 > 平均）
        f5=await pg.evaluate("""()=>{
          const p=CortexBrain.perceive('验证这个公式是否正确');const plan=CortexBrain.route(p);
          const vals=Object.keys(plan).map(k=>plan[k].weight);
          const avg=vals.reduce((a,b)=>a+b,0)/vals.length;
          return {tier:plan.cognition.tier,w:plan.cognition.weight,avg:avg};
        }""")
        chk('F5 底座 tier 带出且 verify 类权重高于平均',f5['tier']=='foundation' and f5['w']>f5['avg'],f5)

        # F6 run.trace 暴露底座层标记 + engaged 布尔
        f6=await pg.evaluate("""()=>{const t=CortexBrain.run('验证这个公式').trace.foundation;return {id:t&&t.id,tier:t&&t.tier,engaged:typeof (t&&t.engaged)==='boolean'};}""")
        chk('F6 run.trace 含底座层标记',f6['id']=='cognition' and f6['tier']=='foundation' and f6['engaged'],f6)

        # F7 traceText 认知链显示底座层（中英双语）
        f7=await pg.evaluate("""()=>{
          const old=AGI_LANG;AGI_LANG='zh-CN';const zh=CortexBrain.traceText('验证公式');
          AGI_LANG='en';const en=CortexBrain.traceText('verify formula');AGI_LANG=old;
          return {zh:/底座层/.test(zh),en:/Foundation/.test(en)};
        }""")
        chk('F7 认知链显示底座层(中/英)',f7['zh'] and f7['en'],f7)

        # F8 诚实边界机器化：明确非定理/非发现/非认证
        f8=await pg.evaluate("""()=>{const old=AGI_LANG;AGI_LANG='zh-CN';const b=CortexBrain.foundation().boundary;AGI_LANG=old;return {nonproof:/非定理证明/.test(b),nondisc:/非物理新发现/.test(b),noncert:/非权威认证/.test(b)};}""")
        chk('F8 底座诚实边界(非定理/非发现/非认证)',f8['nonproof'] and f8['nondisc'] and f8['noncert'],f8)

        # F9 底座产出统计来自本机 GAME.cognition（不编造）
        f9=await pg.evaluate("""()=>{
          GAME.cognition={v:1,formulas:[{a:1,b:0,model:'linear'}],multi:[],laws:[{id:'newton2'}],verifications:[{ok:true}],externalData:[],lastFormula:null,stats:{discoveries:1,checks:2,crosses:0,multi:0,dims:0}};
          const s=CortexBrain.foundation().localStats;return s;
        }""")
        chk('F9 本机产出统计真实(不编造)',f9['formulas']==1 and f9['laws']==1 and f9['verifications']==1 and f9['checks']==2,f9)

        # F10 向后兼容：第92轮六化接口/阶段不受影响
        f10=await pg.evaluate("""()=>{const C=CortexBrain;return C.STAGES.join(',')==='perceive,route,neural,hyper,recurse,verify'&&typeof C.run==='function'&&typeof C.prompt==='function'&&typeof C.cards==='function'&&C.status().sources.length>=10;}""")
        chk('F10 向后兼容第92轮六化接口',f10,f10)

        # F11 UI：三引擎面板底座徽标 + 详情按钮 + 处理函数
        f11=await pg.evaluate("""()=>{
          return {fn:typeof cortexFoundation==='function',
            btn:!!document.querySelector('[onclick="cortexFoundation()"]'),
            badge:document.body.innerHTML.indexOf('本机数据计算工具')>=0 || document.body.innerHTML.indexOf('大脑 L0 底座层')>=0};
        }""")
        chk('F11 UI 徽标+详情按钮+函数',f11['fn'] and f11['btn'] and f11['badge'],f11)

        # F12 UI 处理函数真实输出底座信息
        f12=await pg.evaluate("""()=>{cortexFoundation();const t=document.getElementById('cortexMsg').textContent;return {hasWiring:/接线|Wiring/.test(t),has3:/Math & formula|数学公式/.test(t),len:t.length};}""")
        chk('F12 详情按钮输出底座信息',f12['hasWiring'] and f12['has3'] and f12['len']>60,f12)

        # F13 零命中不编造 + 预算封顶仍成立（底座加成不破坏经济约束）
        f13=await pg.evaluate("""()=>{const r=CortexBrain.run('zzqxwv 日本語 qlinnn 无意义串口口口',{budget:500});return {within:r.chars<=500};}""")
        chk('F13 底座加成不破坏预算封顶',f13['within'],f13)

        # F14 底座层不泄露端点/算力机密（宪法第八条：内部代号运行时拼接，源码不落地明文）
        f14=await pg.evaluate("""()=>{const f=JSON.stringify(CortexBrain.foundation());const code=['CORE','SUPPLY'].join('-');const re=new RegExp('workers\\\\.dev|算力来源|端点|'+code,'i');return !re.test(f);}""")
        chk('F14 不泄露端点/算力机密',f14,f14)

        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

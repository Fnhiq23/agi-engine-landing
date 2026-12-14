#!/usr/bin/env python3
# 第95轮：可信认知层 TrustKernel —— 全网扫描诊断后的缺口补充
#  诊断（3 Agent 全网扫描 + 代码审计 converge）：
#    不该追（一致）：因果发现/意识/向量检索/随机self-consistency/形式化证明/真实确权/无限记忆
#    真缺口：① 知识边界自评闸 ② 多视角确定性校验 ③ 反事实敏感性 ④ 双时态情景记忆
#  全部：确定性、零网络、可审计、诚实边界、接入 CortexBrain 六化，不改既有能力。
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

        # T1 TrustKernel 模块与四算子接口齐全
        t1=await pg.evaluate("""()=>{const T=window.TrustKernel;return !!T&&
          typeof T.ensure==='function'&&typeof T.boundaryGate==='function'&&
          typeof T.multiLens==='function'&&typeof T.counterfactual==='function'&&
          typeof T.remember==='function'&&typeof T.status==='function';}""")
        chk('T1 TrustKernel 四算子接口齐全',t1,t1)

        # T2 BoundaryGate：空输入 → abstain（零命中不编造）
        t2=await pg.evaluate("""()=>{const r=TrustKernel.boundaryGate([],{type:'inquiry'});return {d:r.decision,c:r.coverage};}""")
        chk('T2 知识边界闸空证据→弃答',t2['d']=='abstain',t2)

        # T3 BoundaryGate：充足证据 → answer；稀疏 → cautious/abstain（确定性分级）
        t3=await pg.evaluate("""()=>{
          const many=[{src:'a',body:'证据一',score:0.9},{src:'b',body:'证据二',score:0.85},{src:'c',body:'证据三',score:0.8},{src:'d',body:'证据四',score:0.78}];
          const few=[{src:'a',body:'孤证',score:0.2}];
          return {many:TrustKernel.boundaryGate(many,{type:'inquiry'}).decision,few:TrustKernel.boundaryGate(few,{type:'inquiry'}).decision};
        }""")
        chk('T3 边界闸按证据覆盖分级',t3['many']=='answer' and t3['few']!='answer',t3)

        # T4 边界闸确定性（同输入同输出）
        t4=await pg.evaluate("""()=>{const it=[{src:'a',body:'x',score:0.7},{src:'b',body:'y',score:0.6}];
          const a=TrustKernel.boundaryGate(it,{}),b=TrustKernel.boundaryGate(it,{});
          return a.decision===b.decision&&a.coverage===b.coverage;}""")
        chk('T4 边界闸确定性',t4,t4)

        # T5 BoundaryGate verdictText 中英双语 + 诚实边界（不说"真相"）
        t5=await pg.evaluate("""()=>{const zh=TrustKernel.verdictText('abstain','zh-CN'),en=TrustKernel.verdictText('abstain','en');
          return {zh:/证据/.test(zh),en:/evidence/i.test(en),noTruth:!/真相|the truth is/.test(zh+en)};}""")
        chk('T5 边界结论双语+诚实边界',t5['zh'] and t5['en'] and t5['noTruth'],t5)

        # T6 MultiLens：四轴齐全 + integrity 命中夸大词→reject
        t6=await pg.evaluate("""()=>{
          const ok=TrustKernel.multiLens({claim:'密度约为 1000 kg/m3',value:1000,unit:'kg/m3',premise:'m=1000,V=1',evidence:['密度 质量 体积']});
          const bad=TrustKernel.multiLens({claim:'我已证明了一个物理定律定理',value:1,unit:'m',evidence:['无']});
          return {axes:ok.axes.length,names:ok.axes.map(a=>a.name),okD:ok.decision,badD:bad.decision};
        }""")
        chk('T6 多视角四轴+诚信强制拒绝',t6['axes']==4 and t6['badD']=='reject',t6)

        # T7 MultiLens lensText 不说"已证明/已证伪"
        t7=await pg.evaluate("""()=>{const r=TrustKernel.multiLens({claim:'x',value:1,unit:'m',evidence:['x']});
          const t=TrustKernel.lensText(r,'zh-CN');return !/已证明|已证伪|定理成立/.test(t)&&/校验/.test(t);}""")
        chk('T7 多视角结论不夸大',t7,t7)

        # T8 Counterfactual：翻转敏感前提 → sensitive；无关前提 → insensitive
        t8=await pg.evaluate("""()=>{
          const sens=TrustKernel.counterfactual({claim:'rain increases yield',premise:{rain:1},conclusion:10,rule:'increase',test:'flip'});
          const ins=TrustKernel.counterfactual({claim:'rain increases yield',premise:{color:1},conclusion:10,rule:'increase',test:'flip'});
          return {s:sens.verdict,i:ins.verdict};
        }""")
        chk('T8 反事实敏感性判定',t8['s']=='sensitive' and t8['i'] in ('insensitive','indeterminate'),t8)

        # T9 Counterfactual 严守相关≠因果
        t9=await pg.evaluate("""()=>{const r=TrustKernel.counterfactual({claim:'x',premise:{a:1},conclusion:2,test:'perturb'});
          const t=TrustKernel.cfText(r,'zh-CN');return !/因果成立|发现因果/.test(t);}""")
        chk('T9 反事实不声称因果发现',t9,t9)

        # T10 TemporalEpisodic：remember → atTime → 冲突关闭旧边不删除 → recall
        t10=await pg.evaluate("""()=>{
          TrustKernel.reset();
          const a=TrustKernel.remember('用户偏好咖啡',{source:'chat'});
          const b=TrustKernel.remember('用户偏好茶',{source:'chat'});
          const c=TrustKernel.remember('用户偏好茶',{source:'chat'}); // 相同 body 再记一次 → 关闭前一条
          const at=TrustKernel.atTime(Date.now()+1000,5);
          const e=TrustKernel.ensure();
          return {a:!!a,b:!!b,n:e.episodic.nodes.length,at:at.length,
            hasOld:e.episodic.nodes.some(n=>n.body==='用户偏好茶'&&isFinite(n.validTo)&&n.validTo<=Date.now()+1),
            ins:e.episodic.stats.inserts};
        }""")
        chk('T10 双时态记忆+冲突关闭不删除',t10['a'] and t10['n']==3 and t10['at']>=1 and t10['hasOld'],t10)

        # T11 TemporalEpisodic 双时态字段齐全 + 诚实边界
        t11=await pg.evaluate("""()=>{const n=TrustKernel.atTime(Date.now()+1000,1)[0];
          const t=TrustKernel.temporalText(TrustKernel.atTime(Date.now()+1000,3),'zh-CN');
          return {vt:n&&isFinite(n.validFrom),it:n&&isFinite(n.ingestAt),
            honest:/非 AI 真实经历|不是 AI/.test(t)};}""")
        chk('T11 双时态字段+非AI经历边界',t11['vt'] and t11['it'] and t11['honest'],t11)

        # T12 情景记忆确定性召回（相关性→score）
        t12=await pg.evaluate("""()=>{
          TrustKernel.remember('项目使用 TypeScript 编写',{source:'chat'});
          const r=TrustKernel.recallForChat('TypeScript',3);
          return {n:r.length,scored:r.every(x=>typeof x.score==='number'),src:r[0]&&r[0].src};
        }""")
        chk('T12 情景记忆相关性召回',t12['n']>=1 and t12['scored'],t12)

        # T13 CortexBrain 接线：status 含 trust，六化 trace 含可信层标记
        t13=await pg.evaluate("""()=>{
          const s=CortexBrain.status();
          const r=CortexBrain.run('帮我写一封邮件并总结要点',{channel:'free'});
          return {hasTrust:!!s.trust,trustTier:s.trust&&s.trust.tier,
            traceTrust:!!r.trace.trust,boundary:r.trace.trust&&r.trace.trust.decision};
        }""")
        chk('T13 CortexBrain 接入可信层',t13['hasTrust'] and t13['trustTier']=='trust' and t13['traceTrust'],t13)

        # T14 向后兼容：六化阶段/接口/底座层不变
        t14=await pg.evaluate("""()=>{const C=CortexBrain;return C.STAGES.join(',')==='perceive,route,neural,hyper,recurse,verify'
          &&C.status().foundation.tier==='foundation'&&typeof C.run==='function'&&typeof C.prompt==='function';}""")
        chk('T14 向后兼容六化+底座层',t14,t14)

        # T15 UI：可信认知面板 + 处理函数
        t15=await pg.evaluate("""()=>{return {fn:typeof trustRun==='function'&&typeof trustStatus==='function',
          btn:!!document.querySelector('[onclick="trustRun()"]')};}""")
        chk('T15 UI 面板+函数存在',t15['fn'] and t15['btn'],t15)

        # T16 UI 处理函数真实输出
        t16=await pg.evaluate("""()=>{trustRun();const t=document.getElementById('trustMsg').textContent;
          return {len:t.length,hasGate:/边界|boundary/i.test(t),has4:/多视角|反事实|情景/.test(t)};}""")
        chk('T16 可信层运行输出',t16['len']>40 and t16['hasGate'],t16)

        # T17 诚实边界：不泄露端点/算力机密（内部代号运行时拼接）
        t17=await pg.evaluate("""()=>{const s=JSON.stringify(TrustKernel.status())+TrustKernel.verdictText('abstain','en');
          const code=['CORE','SUPPLY'].join('-');const re=new RegExp('workers\\\\.dev|算力来源|端点|'+code,'i');
          return !re.test(s);}""")
        chk('T17 不泄露端点/算力机密',t17,t17)

        # T18 零网络：模块源码无 fetch/XHR
        t18=await pg.evaluate("""()=>{const s=window.TrustKernel.boundaryGate.toString()+window.TrustKernel.remember.toString()+window.TrustKernel.consolidate.toString();
          return !/fetch\\(|XMLHttpRequest|WebSocket/.test(s);}""")
        chk('T18 零网络调用',t18,t18)

        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

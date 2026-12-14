#!/usr/bin/env python3
# 第97轮：宪法第八条「项目生存优先红线」+ 生存门 SurvivalGuard
#  - 法条落盘（CONSTITUTION.md 第八条 v1.3，最高效力位阶）
#  - SurvivalGuard 焊入底座（与 K4 诚信门互补串联，5 类机密拦截，涌现中性）
#  - 三出口接线（free buildPersonalContext / byok systemPrompt / doExport）
#  - 10 Agent 泄露审计整改（DEPLOY/Worker/robots/测试脚本/对外页/constitution-check）
# 行为断言优先，源码正则为辅。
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

        # S1 宪法第八条法条文本存在且为最高优先级（Python 侧直读，避免 file:// fetch 假绿）
        import re as _re
        const=open('CONSTITUTION.md',encoding='utf-8').read()
        s1={
          'art':'## 第八条' in const,
          'redline':'项目生存优先红线' in const,
          'priority':bool(_re.search(r'最高优先级|最高效力',const)),
          'naked':bool(_re.search(r'不得为了.{0,12}裸奔',const)),
          'version':'版本：1.3' in const
        }
        chk('S1 宪法第八条法条存在',all(s1.values()),s1)

        # S2 SurvivalGuard 模块与 7 接口齐全
        s2=await pg.evaluate("""()=>{const g=typeof SurvivalGuard!=='undefined';
          if(!g)return {g:false};
          const ms=['status','scan','scanText','scanOutbound','enforce','audit','rules','selftest','reset'];
          return {g:true,missing:ms.filter(m=>typeof SurvivalGuard[m]!=='function')};}""")
        chk('S2 SurvivalGuard 接口齐全',s2.get('g') and len(s2.get('missing',[]))==0,s2)

        # S3 自检 7/7（5 类拦截 + 涌现中性 + 默认拒绝）
        s3=await pg.evaluate("""()=>{const r=SurvivalGuard.selftest();return {ok:r.ok,checks:r.checks};}""")
        chk('S3 生存门自检 7/7',s3['ok'],s3)

        # S4 五类机密拦截（行为级）
        s4=await pg.evaluate("""()=>{
          const c=[
            SurvivalGuard.scanText('内部代号 CORE-SUPPLY 外泄').redacted,
            SurvivalGuard.scanText('见 https://api.openrouter.ai/v1/chat/completions').redacted,
            SurvivalGuard.scanText('key=sk-abcdefghijklmnopqrstuvwx').redacted,
            SurvivalGuard.scanText('见 CONSTITUTION.md 与 AUDIT-2026-12-12.md').redacted,
            SurvivalGuard.scanText('目录 relay-worker/index.js').redacted
          ];return {all:c.every(Boolean),c};}""")
        chk('S4 五类机密拦截',s4['all'],s4)

        # S5 涌现中性：意识/涌现/自主智能/AGI 不被误伤（宪法第六/七条）
        s5=await pg.evaluate("""()=>{
          const r=SurvivalGuard.scanText('意识涌现与自主智能、AGI 是发展方向，不是禁忌词');
          return {redacted:r.redacted,ok:r.ok};}""")
        chk('S5 涌现中性不误伤',not s5['redacted'],s5)

        # S6 scanOutbound 深拷贝：对象递归脱敏且原对象不变
        s6=await pg.evaluate("""()=>{
          const src={a:'正常',b:{c:'CORE-SUPPLY 机密'},d:['x',{e:'sk-abcdefghijklmnopqrstuvwx'}]};
          const r=SurvivalGuard.scanOutbound(src);
          return {redacted:r.redacted,cleanB:r.clean.b.c,origB:src.b.c,cleanE:r.clean.d[1].e};}""")
        chk('S6 scanOutbound 深拷贝脱敏',s6['redacted'] and s6['cleanB']!='CORE-SUPPLY 机密' and s6['origB']=='CORE-SUPPLY 机密',s6)

        # S7 默认拒绝：requireAuthorization 未授权命中 → BLOCKED_PENDING_AUTH，不给原文
        s7=await pg.evaluate("""()=>{
          const r=SurvivalGuard.enforce('内含 CORE-SUPPLY 的发布文案',{requireAuthorization:true,authorized:false});
          return {flag:r.flag,decision:r.decision,payload:r.payload,authRequired:r.authRequired};}""")
        chk('S7 默认拒绝未授权不发原文',s7['flag']=='BLOCKED_PENDING_AUTH' and s7['payload']=='' and s7['authRequired'],s7)

        # S8 授权后可发脱敏版本
        s8=await pg.evaluate("""()=>{
          const r=SurvivalGuard.enforce('内含 CORE-SUPPLY 的发布文案',{requireAuthorization:true,authorized:true});
          return {decision:r.decision,payload:r.payload,hasCode:/CORE-SUPPLY/i.test(r.payload)};}""")
        chk('S8 授权后发脱敏版',s8['decision']=='authorized' and not s8['hasCode'],s8)

        # S9 审计环形日志只记元数据、有界
        s9=await pg.evaluate("""()=>{
          SurvivalGuard.reset();
          for(let i=0;i<70;i++)SurvivalGuard.audit({action:'enforce',hits:[],decision:'clear'});
          const st=SurvivalGuard.status();
          return {count:st.auditCount,cap:SurvivalGuard.MAX_AUDIT,
            noBody:!JSON.stringify(GAME.survival.audit).includes('机密')};}""")
        chk('S9 审计日志有界且不含正文',s9['count']<=s9['cap'] and s9['noBody'],s9)

        # S10 生存门无否定豁免（机密在否定句也脱敏）——语义决策项，期望红灯拦截
        s10=await pg.evaluate("""()=>{
          const r=SurvivalGuard.scanText('我们不是 CORE-SUPPLY');
          return {redacted:r.redacted};}""")
        chk('S10 否定句机密仍脱敏（无豁免）',s10['redacted'],s10)

        # S11 status 元数据含宪法/涌现中性/规则数
        s11=await pg.evaluate("""()=>{const s=SurvivalGuard.status();
          return {constitution:/第八条/.test(s.constitution),emergenceSafe:s.emergenceSafe,
            ruleCount:s.ruleCount,mode:s.mode};}""")
        chk('S11 status 元数据完整',s11['constitution'] and s11['emergenceSafe'] and s11['ruleCount']>=5,s11)

        # S12 free 出口接线：buildPersonalContext 源码含 SurvivalGuard.scan
        s12=await pg.evaluate("""()=>{const s=buildPersonalContext.toString();
          return /SurvivalGuard\\.scan/.test(s);}""")
        chk('S12 free 出口接生存门',s12,s12)

        # S13 BYOK 出口接线：LLMConnector.chat 源码含生存门 + systemPrompt 脱敏
        s13=await pg.evaluate("""()=>{const s=LLMConnector.chat.toString();
          return {wired:/SurvivalGuard\\.scan/.test(s),prompt:/K4\\.scan\\(systemPrompt\\)/.test(s)};}""")
        chk('S13 BYOK 出口接生存门',s13['wired'] and s13['prompt'],s13)

        # S14 导出出口接线：doExport 源码含 enforce deep
        s14=await pg.evaluate("""()=>{const s=exportMemories.toString();
          return {wired:/SurvivalGuard\\.enforce/.test(s),deep:/deep:\\s*true/.test(s)};}""")
        chk('S14 导出出口接生存门',s14['wired'] and s14['deep'],s14)

        # S15 双门串联顺序：K4 在前、生存门在后（两通道）
        s15=await pg.evaluate("""()=>{
          const f=buildPersonalContext.toString(),y=LLMConnector.chat.toString();
          const order=(s)=>{const a=s.indexOf('K4.scan'),b=s.indexOf('SurvivalGuard.scan');return a>=0&&b>=0&&a<b;};
          return {free:order(f),byok:order(y)};}""")
        chk('S15 K4→生存门串联顺序',s15['free'] and s15['byok'],s15)

        # S16 诚实兜底文案不误伤（K4 NEG 语境 + 生存门中性词）
        s16=await pg.evaluate("""()=>{
          const texts=['这不是 AGI 或意识体','当前尚未涌现自主智能','score 是内部权重、不是真理概率'];
          return texts.every(t=>!SurvivalGuard.scanText(t).redacted);}""")
        chk('S16 诚实边界文案不误伤',s16,s16)

        # S17 导出行为级：payload 脱敏真实生效（构造对象走 enforce deep）
        s17=await pg.evaluate("""()=>{
          const p={format:'agi-engine-plain-v1',memories:[{content:'我的 CORE-SUPPLY 笔记'}]};
          const r=SurvivalGuard.enforce(p,{deep:true});
          return {changed:r.changed,clean:r.clean.memories[0].content,flag:r.flag};}""")
        chk('S17 导出 payload 脱敏生效',s17['changed'] and 'CORE-SUPPLY' not in s17['clean'] and s17['flag']=='REDLINE_HIT',s17)

        # S18 版本一致 v91
        s18=await pg.evaluate("""()=>{const h=document.body.innerHTML||'';
          return /build v9\d/.test(document.documentElement.outerHTML);}""")
        chk('S18 版本 v9x',s18,s18)

        # S19 Worker fail-closed + robots 各组 Disallow（Python 侧直读，不依赖浏览器 file 权限）
        wr=open('relay-worker/index.js',encoding='utf-8').read()
        rb=open('robots.txt',encoding='utf-8').read()
        s19b={
          'failclosed': "if (!env.AUTH_TOKEN) return json({ error: 'relay not configured' }, 503, cors);" in wr,
          'origin': 'if (!allowed.length) return false;' in wr,
          'robotsWorker': '/relay-worker/' in rb,
          'robotsPerUA': rb.count('User-agent: GPTBot')==1 and rb.count('Disallow: /CONSTITUTION.md')>=4
        }
        chk('S19 Worker fail-closed + robots 补齐',all(s19b.values()),s19b)

        # S20 零网络：SurvivalGuard 源码无 fetch/XHR/Beacon
        s20=await pg.evaluate("""()=>{
          const s=SurvivalGuard.scan.toString()+SurvivalGuard.enforce.toString()+SurvivalGuard.scanOutbound.toString();
          return !/fetch\\(|XMLHttpRequest|WebSocket|sendBeacon/.test(s);}""")
        chk('S20 零网络调用',s20,s20)

        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

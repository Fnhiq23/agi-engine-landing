#!/usr/bin/env python3
# 第83轮：全链路智能技能路由 —— 10万技能池全对话适配所有任务
#  根因：旧 SkillMesh.recall 是纯 BM25 关键词匹配：零命中(解释概念)、槽位错配(写邮件→审查)、
#        constraint灌水(Top5全是离线/可核验变体)、只给 sm9o 目录编号不驱动回答。
#  修复：SkillRouter 四维意图解析(动作/对象/领域/约束)+同义词典+加权打分+槽位去重+零命中兜底，
#        把技能变成"可执行意图"注入对话，任何任务都能适配。
import asyncio, os
from playwright.async_api import async_playwright
URL="file://"+os.path.abspath("app.html")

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

        # R1 路由引擎存在，池规模>10万
        r1=await pg.evaluate("()=>({has:typeof SkillRouter!=='undefined'&&typeof SkillRouter.match==='function', size:SkillMesh.size()})")
        chk('R1 智能路由引擎存在',r1['has'],r1)
        chk('R2 技能池规模>10万',r1['size']>100000,r1['size'])

        # R3 四维意图解析（动作+对象+领域）
        r3=await pg.evaluate("()=>{const i=SkillRouter.parse('帮我写一封请假邮件');return {a:i.action.primary,t:i.target.primary,d:i.domain.primary};}")
        chk('R3 意图解析:写邮件→生成/邮件/写作',r3['a']=='生成' and r3['t']=='邮件' and r3['d']=='写作与表达',r3)

        # R4 槽位精确映射（旧版错配为审查/代码与工程）
        r4=await pg.evaluate("()=>{const h=SkillRouter.match('帮我写一封请假邮件',3,[])[0];return h.slots;}")
        chk('R4 首召回=生成/邮件',r4['action']=='生成' and r4['target']=='邮件',r4)

        # R5 零命中兜底（旧版对"解释量子纠缠"返回空）
        r5=await pg.evaluate("()=>{const h=SkillRouter.match('解释一下什么是量子纠缠',3,[]);return {n:h.length,first:h[0]&&h[0].slots};}")
        chk('R5 解释概念零命中兜底',r5['n']>0 and r5['first']['action']=='分析',r5)

        # R6 槽位去重多样性（旧版Top5全是constraint变体）
        r6=await pg.evaluate("""()=>{const h=SkillRouter.match('把这些CSV数据转换成图表',5,[]);
          const keys=h.map(x=>x.slots.action+'/'+x.slots.target);return {keys,unique:new Set(keys).size===keys.length};}""")
        chk('R6 召回去重多样性',r6['unique'] and len(r6['keys'])>=2,r6)

        # R7 闲聊/情感也适配（全对话覆盖）
        r7=await pg.evaluate("()=>{const h=SkillRouter.match('今天心情不太好想聊聊',3,[]);return h.length>0;}")
        chk('R7 闲聊任务也适配',r7,r7)

        # R8 领域兜底合理（解释→学习思考，非代码与工程）
        r8=await pg.evaluate("()=>{const h=SkillRouter.match('解释什么是黑洞',3,[])[0];return h.slots.domain;}")
        chk('R8 领域兜底=学习与思考',r8=='学习与思考',r8)

        # R9 buildSkillContext 用智能路由且注入可读意图（非sm编号）
        r9=await pg.evaluate("""()=>{const ctx=buildSkillContext('帮我写一封邮件');
          return {uses:/技能智能路由|Skill intelligent routing/.test(ctx),readable:/进行「邮件」|生成/.test(ctx)||/the email/i.test(ctx)||/email/i.test(ctx),noCode:!/sm[0-9a-z]{2,}/.test(ctx),raw:ctx.slice(0,120)};}""")
        chk('R9 注入智能路由标记',r9['uses'],r9)
        chk('R10 注入可读意图非目录编号',r9['readable'] and r9['noCode'],r9)

        # R11 sendChat 全链路调用 buildSkillContext（每轮对话都适配）
        r11=await pg.evaluate("()=>/buildSkillContext/.test(eval('sendChat').toString())")
        chk('R11 每条对话都过智能路由',r11,r11)

        # R12 诚实边界保留
        r12=await pg.evaluate("""()=>{const ctx=buildSkillContext('帮我写一封邮件');
          return /非AI已执行|not AI-executed/.test(ctx)&&/非10万独立|not 100k/.test(ctx);}""")
        chk('R12 诚实边界保留',r12,r12)

        # R13 大批量任务覆盖（30个随机任务零异常且都有召回）
        r13=await pg.evaluate("""()=>{const tasks=['总结会议纪要','翻译合同','修复登录bug','生成测试用例',
          '对比两个方案','提取PDF文字','规划旅行路线','评分作文','压缩长文','拆分模块','合并分支','标注数据',
          '检索文档','分析销售数据','优化SQL','校验配置','格式化代码','归类邮件','可视化指标','生成海报',
          '解释相对论','推荐一本书','写封感谢信','制定健身计划','审查安全漏洞','转换时间戳','展开大纲',
          '提取关键词','总结财报','修复样式问题'];
          let ok=0; tasks.forEach(t=>{try{if(SkillRouter.match(t,3,[]).length>0)ok++;}catch(e){}});
          return {ok,total:tasks.length};}""")
        chk('R13 30类任务全覆盖',r13['ok']==r13['total'],r13)

        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

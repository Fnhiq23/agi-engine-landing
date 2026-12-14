#!/usr/bin/env python3
# 第82轮：修复「技能模块没智能接入过对话」
#  根因：buildSkillContext 因历史"复述内部步骤"事故把技能 desc 全删，只注入英文代号+空话，
#        技能等于没接入；且纯关键词匹配常错配。
#  修复：注入可读中文名 + 公开用途说明(desc，剥掉元标记)，保留并强化"勿复述本段"指令。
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

        # S1 sendChat 路径确实调用 buildSkillContext（静态守卫）
        s1=await pg.evaluate("""()=>{const s=eval('sendChat').toString();return /buildSkillContext/.test(s);}""")
        chk('S1 sendChat 调用 buildSkillContext',s1,s1)

        # S2 邮件技能：注入含可读名 + 用途描述（不再只是空话代号）
        s2=await pg.evaluate("""()=>{
          const old=GAME.activeSkillId; GAME.activeSkillId='email-writer';
          const ctx=buildSkillContext('帮我写封邮件'); GAME.activeSkillId=old;
          return {ctx, hasName:ctx.includes('邮件起草')||ctx.includes('email-writer'),
                  hasPurpose:/[Dd]raft|起草|context|背景/.test(ctx),
                  hasNoInvent:/no invented facts|不虚构/.test(ctx)};
        }""")
        chk('S2 注入含技能名',s2['hasName'],s2['ctx'][:200])
        chk('S3 注入含用途(可操作)',s2['hasPurpose'],s2['hasPurpose'])
        chk('S4 注入含"不虚构"等关键约束',s2['hasNoInvent'],s2['hasNoInvent'])

        # S5 元标记被剥离（不应出现"提示词模板"字样）
        s5=await pg.evaluate("""()=>{
          const old=GAME.activeSkillId; GAME.activeSkillId='email-writer';
          const ctx=buildSkillContext('x'); GAME.activeSkillId=old;
          return !/提示词模板|prompt template/.test(ctx);
        }""")
        chk('S5 剥离元标记',s5,s5)

        # S6 防复述指令保留且强化
        s6=await pg.evaluate("""()=>{
          const old=GAME.activeSkillId; GAME.activeSkillId='email-writer';
          const ctx=buildSkillContext('x'); GAME.activeSkillId=old;
          return /NEVER quote|绝不要把|复述/.test(ctx) && (/skill name|技能名/.test(ctx));
        }""")
        chk('S6 强化防复述指令',s6,s6)

        # S7 中文环境注入中文可读名
        s7=await pg.evaluate("""()=>{
          const oldLang=(typeof AGI_LANG!=='undefined')?AGI_LANG:null;
          try{ AGI_LANG='zh-CN';
            const old=GAME.activeSkillId; GAME.activeSkillId='email-writer';
            const ctx=buildSkillContext('帮我写封邮件'); GAME.activeSkillId=old;
            if(oldLang!==null)AGI_LANG=oldLang;
            return ctx.includes('启用技能') && ctx.includes('邮件起草') && ctx.includes('按背景');
          }catch(e){ if(oldLang!==null)AGI_LANG=oldLang; return 'ERR:'+e; }
        }""")
        chk('S7 中文注入可读名+用途',s7 is True,s7)

        # S8 无技能命中时返回空（闲聊不注入）
        s8=await pg.evaluate("""()=>{
          const old=GAME.activeSkillId; GAME.activeSkillId='';
          const ctx=buildSkillContext('今天天气不错随便聊聊'); GAME.activeSkillId=old;
          return ctx==='';
        }""")
        chk('S8 无命中不注入',s8,s8)

        # S9 技能用途确实进入用户消息（sendChat ctxPrefix 静态结构）
        s9=await pg.evaluate("""()=>{const s=eval('sendChat').toString();return /skillCtx/.test(s)&&/ctxPrefix/.test(s)&&/ctxPrefix \\+ text/.test(s);}""")
        chk('S9 技能上下文进入消息体',s9,s9)

        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

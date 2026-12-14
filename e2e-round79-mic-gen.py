#!/usr/bin/env python3
# 第79轮：修复「发出对话不生成 + 话筒无效」
#  A. 话筒：error/timeout/stop 后必须复位 recognizing 与按钮态（旧逻辑 error 后卡 ⏹ 死键）
#  B. 生成：停止且一字未成时给「重试」出路，而非「已停止生成」死胡同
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

        # ===== A 话筒 =====
        # A1 支持性检测存在
        sup=await pg.evaluate("()=>typeof chatVoiceSupported==='function' && typeof chatVoiceUIReset==='function' && typeof chatVoiceHardReset==='function'")
        chk('A1 话筒复位函数存在',sup,sup)

        # A2 各结束路径均复位 recognizing（静态源码守卫）
        src=await pg.evaluate("""()=>{
          const fns=['chatToggleVoice','chatStopVoice','chatVoiceHardReset'];
          const t=fns.map(n=>eval(n).toString()).join('\\n');
          return {
            onerrorReset:/onerror[\\s\\S]{0,300}chatVoiceHardReset/.test(t),
            watchdog:/watchdog[\\s\\S]{0,200}chatVoiceHardReset/.test(t),
            endReset:/onend[\\s\\S]{0,120}chatVoiceUIReset/.test(t),
            startCatchReset:/rec\\.start\\(\\)[\\s\\S]{0,200}chatVoiceHardReset/.test(t)
          };
        }""")
        chk('A2 onerror 即复位',src['onerrorReset'],src)
        chk('A3 看门狗超时复位',src['watchdog'],src)
        chk('A4 onend 复位',src['endReset'],src)
        chk('A5 start 失败复位',src['startCatchReset'],src)

        # A6 实测：not-allowed 后 recognizing=false、按钮回 🎤
        await pg.evaluate("""()=>{
          window.SpeechRecognition=function(){
            this.start=function(){ if(this.onerror) this.onerror({error:'not-allowed'}); };
            this.stop=function(){}; this.abort=function(){};
          };
          chatVoiceHardReset();
        }""")
        await pg.evaluate("()=>chatToggleVoice()")
        await pg.wait_for_timeout(150)
        st=await pg.evaluate("""()=>({rec:chatSpeech.recognizing, txt:document.getElementById('chatVoiceBtn').textContent, cls:document.getElementById('chatVoiceBtn').classList.contains('recording')})""")
        chk('A6 拒绝授权后不卡死', st['rec']==False and st['cls']==False and st['txt']=='⚠', st)
        await pg.wait_for_timeout(3200)
        st2=await pg.evaluate("()=>document.getElementById('chatVoiceBtn').textContent")
        chk('A7 ⚠ 提示后按钮回 🎤', st2=='🎤', st2)

        # A8 错误后再点能重新启动（不是死键）
        await pg.evaluate("""()=>{
          window.SpeechRecognition=function(){ this.start=function(){ window.__started=true; }; this.stop=function(){}; this.abort=function(){}; };
          window.__started=false; chatVoiceHardReset();
          chatToggleVoice();
        }""")
        await pg.wait_for_timeout(100)
        started=await pg.evaluate("()=>window.__started===true && chatSpeech.recognizing===true")
        chk('A8 错误后可重新录音',started,started)
        await pg.evaluate("()=>chatStopVoice()")

        # ===== B 生成停止出路 =====
        # B1 settleStoppedChat 空内容路径给出重试按钮（静态守卫）
        bsrc=await pg.evaluate("""()=>{
          const s=eval('settleStoppedChat').toString();
          return /chatRetryStopped/.test(s) && /重试/.test(s);
        }""")
        chk('B1 停止空内容含重试按钮',bsrc,bsrc)

        # B2 实测：构造 pending 空回答 -> 出现重试按钮 + 问题回填
        await pg.evaluate("""()=>{
          document.getElementById('chatHistory').innerHTML='';
          chatLastUserText='你会长大吗';
          const wrap=appendChatMsg('ai',chatDotsHtml(),new Date().toISOString(),'','你会长大吗');
          wrap.classList.add('chat-pending');
          chatStopped=true;
          settleStoppedChat(wrap,null);
          chatStopped=false;
        }""")
        await pg.wait_for_timeout(150)
        bst=await pg.evaluate("""()=>{
          const btn=document.querySelector('.chat-msg-ai .chat-icon-btn[data-action=\"retry\"]');
          return {btn:!!btn, txt:btn?btn.textContent:'', input:document.getElementById('chatInput').value,
                  noDead:!document.getElementById('chatHistory').textContent.includes('已停止生成')};
        }""")
        chk('B2 空停止显示重试按钮',bst['btn'] and bst['txt'].strip() in ('重试','Retry'),bst)
        chk('B3 问题回填输入框',bst['input']=='你会长大吗',bst['input'])
        chk('B4 不再显示死胡同文案',bst['noDead'],bst)

        # B5 chatRetryStopped 存在
        cr=await pg.evaluate("()=>typeof chatRetryStopped==='function'")
        chk('B5 重试处理函数存在',cr,cr)

        # 无 pageerror
        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    p=sum(1 for _,c in res if c); f=len(res)-p
    print(f"\n=== 结果: {p} PASS / {f} FAIL ===")
    return 0 if f==0 else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

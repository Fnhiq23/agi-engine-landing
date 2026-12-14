#!/usr/bin/env python3
# 第80轮：话筒「还是不行」根因修复
#  A. 反馈必须在手机上"看得见"——用可见提示条替代 title + 一闪 ⚠
#  B. 环境不支持/报错 → 调出输入框 + 常驻可见提示引导"系统键盘 🎤 听写"
#  C. 原生识别成功 → 文本填入、显示 ok；结束路径全部复位（不回退第79轮）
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

        # A1 提示条 DOM 存在且默认隐藏
        a1=await pg.evaluate("""()=>{const t=document.getElementById('chatVoiceTip');return !!t && t.hidden===true;}""")
        chk('A1 可见提示条存在且默认隐藏',a1,a1)

        # A2 支持性检测 / 复位函数仍在（不回退79轮）
        a2=await pg.evaluate("()=>typeof chatVoiceSupported==='function'&&typeof chatVoiceUIReset==='function'&&typeof chatVoiceHardReset==='function'&&typeof chatVoiceTipShow==='function'&&typeof chatVoiceGuideSystem==='function'")
        chk('A2 关键函数齐全',a2,a2)

        # A3 不支持时：点击 → 提示条可见、含引导文案、输入框被聚焦
        await pg.evaluate("""()=>{ window.SpeechRecognition=undefined; window.webkitSpeechRecognition=undefined; document.getElementById('chatVoiceTip').hidden=true; document.getElementById('chatInput').blur(); }""")
        await pg.evaluate("()=>chatToggleVoice()")
        await pg.wait_for_timeout(120)
        a3=await pg.evaluate("""()=>{const t=document.getElementById('chatVoiceTip');return {vis:!t.hidden, text:t.textContent, focused:document.activeElement&&document.activeElement.id==='chatInput', warn:t.classList.contains('warn')};}""")
        chk('A3 不支持→提示条可见',a3['vis'],a3['vis'])
        chk('A4 提示条引导键盘听写',any(k in a3['text'] for k in ['键盘','keyboard','🎤','听写','dictat']),a3['text'])
        chk('A5 自动聚焦输入框',a3['focused'],a3)
        chk('A6 warn 样式',a3['warn'],a3)

        # A7 提示条有关闭按钮且可关闭
        a7=await pg.evaluate("""()=>{const c=document.querySelector('#chatVoiceTip .chat-voice-tip-close');if(!c)return false;c.click();return document.getElementById('chatVoiceTip').hidden===true;}""")
        chk('A7 提示可手动关闭',a7,a7)

        # B1 原生识别成功：填入 + ok 提示
        await pg.evaluate("""()=>{
          window.SpeechRecognition=function(){
            this.start=function(){ setTimeout(()=>{ this.onresult && this.onresult({results:[{isFinal:true,0:{transcript:'你好世界'}}]}); this.onend && this.onend(); },30); };
            this.stop=function(){}; this.abort=function(){};
          };
          document.getElementById('chatInput').value=''; chatVoiceHardReset();
          chatToggleVoice();
        }""")
        await pg.wait_for_timeout(150)
        b1=await pg.evaluate("""()=>{const t=document.getElementById('chatVoiceTip');return {val:document.getElementById('chatInput').value, vis:!t.hidden, ok:t.classList.contains('ok'), rec:chatSpeech.recognizing};}""")
        chk('B1 识别文本填入',b1['val']=='你好世界',b1)
        chk('B2 显示 ok 提示',b1['vis'] and b1['ok'],b1)
        chk('B3 识别后复位 recognizing',b1['rec']==False,b1)

        # B4 onerror 复位 + 可见引导（not-allowed）
        await pg.evaluate("""()=>{
          window.SpeechRecognition=function(){ this.start=function(){ if(this.onerror)this.onerror({error:'not-allowed'}); }; this.stop=function(){}; this.abort=function(){}; };
          chatVoiceHardReset(); chatToggleVoice();
        }""")
        await pg.wait_for_timeout(120)
        b4=await pg.evaluate("""()=>{const t=document.getElementById('chatVoiceTip');return {rec:chatSpeech.recognizing,vis:!t.hidden,warn:t.classList.contains('warn'),btn:document.getElementById('chatVoiceBtn').textContent,cls:document.getElementById('chatVoiceBtn').classList.contains('recording')};}""")
        chk('B4 error 后不卡死',b4['rec']==False and b4['cls']==False,b4)
        chk('B5 error 后可见引导',b4['vis'] and b4['warn'],b4)
        await pg.wait_for_timeout(3100)
        b6=await pg.evaluate("()=>document.getElementById('chatVoiceBtn').textContent")
        chk('B6 ⚠ 后按钮回 🎤',b6=='🎤',b6)

        # B7 error 后可再点重启（不是死键）
        await pg.evaluate("""()=>{ window.SpeechRecognition=function(){this.start=function(){window.__s=true;};this.stop=function(){};this.abort=function(){}}; window.__s=false; chatVoiceHardReset(); chatToggleVoice(); }""")
        await pg.wait_for_timeout(80)
        b7=await pg.evaluate("()=>window.__s===true&&chatSpeech.recognizing===true")
        chk('B7 错误后可重新录音',b7,b7)
        await pg.evaluate("()=>chatStopVoice()")

        chk('Z 无运行时异常',len(errs)==0,errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); print(f"\n=== {ok}/{len(res)} PASS ===")
    return 0 if ok==len(res) else 1

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))

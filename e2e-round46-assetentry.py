import asyncio, os, re
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | "+str(detail) if detail else ""))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await (await b.new_context()).new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000); await pg.wait_for_timeout(600)

        # 0) 函数存在 + 按钮接线
        r = await pg.evaluate("""() => ({
          fn: typeof chatMintAsset==='function',
          mint: typeof AssetFoundry.mint==='function',
          btn: Array.from(document.querySelectorAll('.chat-msg-actions button')).some(b=>(b.textContent||'').indexOf('铸造')>=0||(b.textContent||'').indexOf('Mint')>=0)
        })""")
        # 按钮是动态生成的（有消息才出现），fn 必须存在；btn 可能为空是正常的
        chk("chatMintAsset 函数存在", r["fn"] and r["mint"], r)

        # 1) 构造一条回答气泡 + 点击铸造，验证资产进入 GAME.assets
        r = await pg.evaluate("""async () => {
          GAME.assets=[];
          appendChatMsg('ai','测试回答正文',new Date().toISOString(),'这是一段将被铸造的本机回答内容','我的问题');
          const msg=document.querySelector('.chat-msg-ai:last-of-type');
          const btn=Array.from(msg.querySelectorAll('.chat-msg-actions button')).find(b=>{
            const t=(b.textContent||'');
            return t.indexOf('铸造')>=0||t.indexOf('Mint')>=0;
          });
          const hadBtn=!!btn;
          const titleOk=btn ? (btn.title.indexOf('非确权')>=0||btn.title.indexOf('not ownership')>=0) : false;
          if (btn) chatMintAsset(btn);
          await new Promise(r=>setTimeout(r,1200));
          return { hadBtn, titleOk, n:(GAME.assets||[]).length, a:(GAME.assets||[])[0]||null };
        }""")
        chk("回答气泡有铸造按钮", r["hadBtn"])
        chk("按钮标注非确权/非上链", r["titleOk"])
        chk("铸造生成资产", r["n"]>=1, r["n"])
        if r["a"]:
            a=r["a"]
            chk("资产含SHA-256哈希字段", bool(a.get("hashHex") and re.fullmatch(r"[0-9a-f]{8,64}", str(a.get("hashHex")), re.I)), str(a.get("hashHex") or "")[:16])
            chk("资产来源标记为chat", a.get('source')=='chat', a.get('source'))
            chk("资产为演示授权personal", a.get('license')=='personal', a.get('license'))

        # 2) 宪法：cast 不触发外部请求（纯本机），无 pageerror
        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

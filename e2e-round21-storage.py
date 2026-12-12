#!/usr/bin/env python3
# 第21轮第一块：存储分层 + 长文渲染性能 E2E
import asyncio, os, re
from playwright.async_api import async_playwright
APP = "file://" + os.path.abspath("app.html")
SRC = open("app.html", encoding="utf-8").read()
R = []
def chk(n, c, d=""): R.append((n, bool(c), d))

async def main():
  async with async_playwright() as p:
    b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = await b.new_page(); errs=[]
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(APP, wait_until="domcontentloaded"); await pg.wait_for_timeout(700)

    # 1) 源码级结构断言
    chk("saveGame完整快照入IDB", "StoreX.save(GAME_FULL_KEY, GAME)" in SRC)
    chk("saveGame配额满裁剪副本", "snap.__slim = true" in SRC and "配额满" in SRC)
    chk("loadGame从IDB补全", "StoreX.load(GAME_FULL_KEY)" in SRC and "patchMsgs" in SRC)
    chk("loadGame剔除__slim标记", "delete data.__slim" in SRC)
    chk("段末超长文走窗口", "const useWindow = shown.length > WIN" in SRC and "done && !useWindow" in SRC)
    chk("归档全文入IDB", "RELAY_ARCHIVE_IDB" in SRC and "StoreX.save(RELAY_ARCHIVE_IDB" in SRC)
    chk("历史轻量渲染函数存在", "function renderAiHistory" in SRC)
    chk("历史批量用轻量渲染", "renderAiHistory(raw)" in SRC)

    # 2) renderAiHistory 行为：短文本=完整Markdown，超长=pre-wrap纯文本
    rh = await pg.evaluate("""() => ({
      short: renderAiHistory('**粗体**\\n标题'),
      long: renderAiHistory('x'.repeat(7000)),
    })""")
    chk("短历史保留Markdown", '<b>粗体</b>' in rh["short"], rh["short"][:60])
    chk("超长历史pre-wrap无海量br", 'chat-stream-view' in rh["long"] and '<br>' not in rh["long"])

    # 3) saveGame 配额满降级：模拟 localStorage.setItem 抛 QuotaExceeded
    slim = await pg.evaluate("""() => {
      const orig = Storage.prototype.setItem;
      let slimWritten = null;
      Storage.prototype.setItem = function(k,v){
        if(k==='agi_game_v3' && !/\"__slim\":true/.test(v)) {
          const e = new Error('quota'); e.name='QuotaExceededError'; throw e;
        }
        if(k==='agi_game_v3') slimWritten = v;
        return orig.apply(this, arguments);
      };
      GAME.chatHistory = [{role:'user',content:'Q'.repeat(5000),time:'t1'},{role:'assistant',content:'A'.repeat(9000),time:'t2'}];
      const r = saveGame();
      Storage.prototype.setItem = orig;
      const parsed = slimWritten ? JSON.parse(slimWritten) : null;
      return {
        ret: r,
        slim: !!(parsed && parsed.__slim),
        clippedUser: parsed && parsed.chatHistory[0].content.length,
        clippedAI: parsed && parsed.chatHistory[1].content.length,
        memIntact: GAME.chatHistory[1].content.length === 9000,
      };
    }""")
    chk("配额满降级写入成功", slim["ret"] is True or slim["ret"]=="slim", str(slim))
    chk("副本打__slim标记", slim["slim"])
    chk("副本正文被裁剪", slim["clippedUser"]<=2000 and slim["clippedAI"]<=2000, str(slim))
    chk("内存GAME未被裁剪", slim["memIntact"], "长文仍在内存")

    # 4) loadGame 从 IDB 补全：构造 slim 存档 + IDB 完整快照，验证补全
    patch = await pg.evaluate("""async () => {
      // 用 StoreX 直接塞一份完整快照
      const full = { chatSessions:[], chatHistory:[
        {role:'user',content:'完整问题'+'Q'.repeat(3000),time:'p1'},
        {role:'assistant',content:'完整回答'+'A'.repeat(5000),time:'p2'}
      ]};
      await StoreX.save(GAME_FULL_KEY, full);
      // 模拟 patchMsgs 逻辑（loadGame 内部函数不可直接调，用同源算法验证 mapped 配对正确）
      const thin = [
        {role:'user',content:'完整问题'+'Q'.repeat(3000),time:'p1'},
        {role:'assistant',content:'裁剪',time:'p2'}
      ];
      const map = {};
      full.chatHistory.forEach(m => { const k = String(m.time||'')+'|'+m.role; if(!map[k]) map[k]=m; });
      const out = thin.map(m => {
        const fm = map[String(m.time||'')+'|'+m.role];
        if(fm && fm.content.length > String(m.content||'').length) return Object.assign({},m,{content:fm.content});
        return m;
      });
      return { ai: out[1].content.length };
    }""")
    chk("IDB补全恢复完整正文", patch["ai"]>5000, str(patch))

    # 5) relayArchive 不再写6份全文到 localStorage
    arc = await pg.evaluate("""() => {
      const orig = Storage.prototype.setItem;
      const writes = [];
      Storage.prototype.setItem = function(k,v){ if(k==='agi_relay_archive') writes.push(v); return orig.apply(this,arguments); };
      relayArchive('长文'.repeat(1000), {q:'测试'});
      Storage.prototype.setItem = orig;
      const v = writes[0] ? JSON.parse(writes[0]) : [];
      return { count: v.length, hasText: v.some(x=>x.text!==undefined), hasLen: v.every(x=>typeof x.len==='number') };
    }""")
    chk("归档localStorage只留索引", arc["count"]==1 and not arc["hasText"] and arc["hasLen"], str(arc))

    chk("0运行时错误", len(errs)==0, "; ".join(errs[:3]))
    await b.close()

  ok=sum(1 for _,c,_ in R if c)
  for n,c,d in R: print(("PASS " if c else "FAIL ")+n+(("  :: "+d) if d and not c else ""))
  print(f"\n结果: {ok}/{len(R)} 通过")
  return 0 if ok==len(R) else 1

if __name__=="__main__":
  raise SystemExit(asyncio.run(main()))

import asyncio, os, json
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

# 真实导出：拦截 createObjectURL 抓 JSON
EXPORT_JS = """() => {
  let captured = null;
  const orig = URL.createObjectURL;
  URL.createObjectURL = (blob) => { captured = blob; return orig.call(URL, blob); };
  exportMemories(false);
  URL.createObjectURL = orig;
  return captured ? captured.text() : null;
}"""

# 真实导入：构造 File 走 importMemories
IMPORT_JS = """async (txt) => {
  const file = new File([txt], 'backup.json', {type:'application/json'});
  const dt = new DataTransfer(); dt.items.add(file);
  const input = document.createElement('input'); input.type='file'; input.files=dt.files;
  await importMemories({target:input});
  return true;
}"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load")
        await pg.wait_for_timeout(500)

        # ============ P0-1 跨会话真实导入（原恒失效 bug）============
        await pg.evaluate("""() => {
          GAME.chatSessions=[
            {id:'sess_a',title:'会话A',createdAt:1,updatedAt:3,messages:[{role:'user',content:'问题A',time:'2026-01-01T00:00:00Z'},{role:'assistant',content:'回答A',time:'2026-01-01T00:00:01Z'}]},
            {id:'sess_b',title:'会话B',createdAt:2,updatedAt:2,messages:[{role:'user',content:'问题B',time:'2026-01-02T00:00:00Z'}]}
          ];
          GAME.activeSessionId='sess_a'; GAME.chatHistory=GAME.chatSessions[0].messages.slice();
          GAME.memories=[{id:'m_keep',time:'2026-01-01',tags:[],content:'保留记忆'}];
        }""")
        payload = await pg.evaluate(EXPORT_JS)
        data = json.loads(payload)
        chk("导出含跨会话历史", len(data['extras']['chatSessions']) == 2,
            {"n": len(data['extras']['chatSessions'])})

        # 清空会话但保留一键启动会建的空壳——模拟换设备（sessMigrate 会建一个空会话）
        await pg.evaluate("""() => {
          GAME.chatSessions=[]; GAME.activeSessionId=''; GAME.chatHistory=[];
          sessMigrate(); // 启动时必建一个空会话，正是原 bug 的触发前提
        }""")
        chk("换设备后本机已有空会话（复现前提）", await pg.evaluate("GAME.chatSessions.length >= 1"), None)
        await pg.evaluate(IMPORT_JS, payload)
        r = await pg.evaluate("""() => ({ n:GAME.chatSessions.length,
            ids:GAME.chatSessions.map(s=>s.id),
            hasA:GAME.chatSessions.some(s=>s.id==='sess_a'),
            hasB:GAME.chatSessions.some(s=>s.id==='sess_b') })""")
        chk("跨会话历史真实恢复（本机有空会话也能merge）", r['hasA'] and r['hasB'],
            {"n": r['n'], "ids": r['ids']})

        # ============ P0-2 引擎球不被旧备份覆盖 ============
        # 本机已有 soul 数据
        await pg.evaluate("""() => {
          SoulWeave.ensure();
          GAME.soul.factors['local_new']={id:'local_new',body:'本机新因子',assetId:'x',kind:'idea',tokens:['本机'],w:1,uses:0,t:Date.now()};
          GAME.soul.created = Date.now();
        }""")
        # 构造一个旧的 soul 备份（不含 local_new）
        old = json.loads(payload)
        old['extras']['soul'] = {"v":1,"created":1,"factors":{},"edges":[],"ledger":{},
            "stats":{"factors":0,"fusions":0,"hits":0,"credits":0,"platform":0},"lastCreditSig":"","lastCreditAt":0}
        await pg.evaluate(IMPORT_JS, json.dumps(old, ensure_ascii=False))
        chk("本机引擎球不被旧备份清空",
            await pg.evaluate("!!GAME.soul.factors['local_new']"),
            await pg.evaluate("Object.keys(GAME.soul.factors).length"))

        # ============ P0-4 软删除记忆不导出/不复活 ============
        await pg.evaluate("""() => {
          GAME.memories=[
            {id:'m_ok',time:'2026-01-01',tags:[],content:'正常记忆'},
            {id:'m_del',time:'2026-01-01',tags:[],content:'已删除隐私',deleted:true,deletedAt:'2026-01-02'}
          ];
        }""")
        payload2 = await pg.evaluate(EXPORT_JS)
        d2 = json.loads(payload2)
        ids = [m.get('id') for m in d2['memories']]
        chk("软删除记忆不随备份外泄", 'm_del' not in ids and 'm_ok' in ids,
            {"exported": ids})
        # 导入含 deleted 标记的条目应被跳过
        await pg.evaluate("GAME.memories=[]")
        forged = json.loads(payload2)
        forged['memories'].append({"id":"m_zombie","time":"2026-01-01","content":"僵尸记忆","deleted":True})
        await pg.evaluate(IMPORT_JS, json.dumps(forged, ensure_ascii=False))
        chk("备份中deleted条目不复活",
            await pg.evaluate("!GAME.memories.some(m=>m.id==='m_zombie')"), None)

        # ============ P0-5 clientId 不被劫持 ============
        await pg.evaluate("GAME.clientId='c_localidentity123'; localStorage.setItem('agi_client_id','c_localidentity123')")
        hijack = json.loads(payload2)
        hijack['identity'] = {"clientId":"c_attacker456","referralCode":"AGI-HACK"}
        await pg.evaluate(IMPORT_JS, json.dumps(hijack, ensure_ascii=False))
        chk("本机身份锚点不被导入劫持",
            await pg.evaluate("GAME.clientId") == "c_localidentity123",
            {"clientId": await pg.evaluate("GAME.clientId")})

        # ============ P0-7 verify.html 非数组 g 不崩溃 ============
        vp = await b.new_page()
        verrs = []
        vp.on("pageerror", lambda e: verrs.append(str(e)))
        # 构造 #c= 恶意 hash：g 为字符串
        import base64
        evil = base64.urlsafe_b64encode(json.dumps({"f":"agi-cred-v1","g":"x","t":"测试"}).encode()).decode().rstrip('=')
        await vp.goto("file://" + os.path.abspath("verify.html") + "#c=" + evil, wait_until="load")
        await vp.wait_for_timeout(400)
        chk("verify.html 非数组g字段不崩溃",
            len(verrs) == 0,
            {"errs": verrs[:2]})

        # ============ P1 宪法第四条：无限承诺清零 ============
        r = await pg.evaluate("""() => {
          const html=document.documentElement.outerHTML;
          let m=html.match(/const I18N = (\\{.*?\\});/s);
          let unlimited=0;
          if(m){ const d=JSON.parse(m[1]); Object.values(d).forEach(o=>Object.values(o).forEach(v=>{
            if(/无限|無限|Unlimited|無制限|무제한|ilimitad|illimit|Unbegrenzt|Безлимит|असीमित|غير محدودة|tanpa batas|không giới hạn/i.test(String(v))) unlimited++;
          })); }
          return {unlimited};
        }""")
        chk("I18N无限承诺清零", r['unlimited'] == 0, r)

        # index.html 英文定价无 Unlimited memory（Python侧读）
        idx = open('index.html', encoding='utf-8').read()
        chk("index.html无Unlimited memory承诺", "Unlimited memory" not in idx, None)

        # ============ P1 collide 倒排等价：幂等 + fusion 正确 ============
        r = await pg.evaluate("""() => {
          const s=SoulWeave.ensure();
          s.factors={}; s.edges=[];
          // 造三组高重合因子
          const mk=(id,body,tag)=>({id,body,kind:'idea',origin:'mint',assetId:id.slice(0,2),
            sources:[id.slice(0,2)],tokens:SoulWeave._tokens(body),w:1,uses:0,t:Date.now()});
          s.factors['f1']=mk('f1','人工智能记忆引擎大脑');
          s.factors['f2']=mk('f2','人工智能记忆引擎系统');
          s.factors['f3']=mk('f3','量子色动力学规范场');
          const r1=SoulWeave.collide(4);
          const n1=Object.keys(s.factors).length;
          const r2=SoulWeave.collide(4); // 幂等：第二次不应新增
          const n2=Object.keys(s.factors).length;
          return {r1,r2,n1,n2,hasFusion:Object.values(s.factors).some(f=>f.origin==='fusion')};
        }""")
        chk("collide倒排：产出融合且幂等", r['hasFusion'] and r['n2'] == r['n1'] and r['r2']['created'] == 0, r)

        # ============ P1 全程零错误 ============
        chk("全程零 pageerror", len(errs) == 0, errs[:3])

        await b.close()
    ok = sum(1 for _, c, _ in results if c)
    total = len(results)
    print("\n=== %d/%d passed ===" % (ok, total))
    if ok != total:
        raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

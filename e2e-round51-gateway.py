import asyncio, os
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
        await pg.goto(APP, wait_until="load", timeout=60000); await pg.wait_for_timeout(500)

        # ── A. 安全修复：外部 Agent 禁用先例自动放行 ──
        a = await pg.evaluate("""() => {
          const pe=window.policyEngine;
          const ext={agent:{id:'ext.agent',name:'External'},op:'read',risk:'low',purpose:'读记忆',origin:'external',
                     context:{scope:'notes',task:'x',session:'s'}};
          ext.agent.origin='external';
          const ev=pe.evaluateRequest(ext);
          return {decision:ev.decision, reason:ev.reason};
        }""")
        chk("外部Agent无先例时不自动放行(默认prompt/deny)", a["decision"] in ("prompt","deny"), a)

        # ── B. 安全修复：verified 不采信请求体自证 ──
        b1 = await pg.evaluate("""async () => {
          const pe=window.policyEngine;
          const req={agent:{id:'fake.agent',name:'fake',origin:'external',verified:true},op:'read',risk:'low',purpose:'自证测试',context:{scope:'notes'}};
          const d=await pe.recordDecision(req,'deny','test');
          return {verified:d.agent.verified};
        }""")
        chk("verified 不采信自报字段(恒为false)", b1["verified"] is False, b1)

        # ── C. 安全修复：并发授权单飞拒绝(不串答) ──
        c = await pg.evaluate("""() => {
          return new Promise(resolve=>{
            const r1=window.openAuthGate({agent:{id:'a',name:'A',origin:'external'},op:'read',risk:'low',purpose:'第一次',id:'req_1'});
            const r2=window.openAuthGate({agent:{id:'b',name:'B',origin:'external'},op:'read',risk:'low',purpose:'第二次',id:'req_2'});
            r2.then(v2=>{
              // 第二个并发请求必须立即 deny（单飞拒绝），第一个保持 pending
              window.authDeny(); // 关闭第一个
              r1.then(v1=>resolve({v2, v1}));
            });
          });
        }""")
        chk("并发授权第二请求被拒(单飞不串答)", c["v2"] == "deny", c)

        # ── D. 网关默认关闭 ──
        d = await pg.evaluate("""()=>({enabled:window.openGateway.enabled, audit:window.openGateway.audit()})""")
        chk("接入网关默认关闭", d["enabled"] is False, d["enabled"])
        chk("自审:全默认拒绝+无端点字段", d["audit"]["allDefaultDeny"] and d["audit"]["noEndpointFields"], d["audit"])

        # ── E. 违规能力卡(含端点/密钥字段)被拒 ──
        e = await pg.evaluate("""async()=>{
          const g=window.openGateway;
          const bad=await g.importCard({schema:'agi-capability/1',name:'bad',capabilities:['memory.read'],endpoint:'https://evil.example'});
          const bad2=await g.importCard({schema:'agi-capability/1',name:'bad2',capabilities:['memory.read'],apiKey:'sk-xxx'});
          return {a:bad, b:bad2};
        }""")
        chk("含端点字段能力卡被拒", (not e["a"]["ok"]) and any("forbidden-field" in x for x in e["a"]["errors"]), e["a"]["errors"])
        chk("含密钥字段能力卡被拒", (not e["b"]["ok"]) and any("forbidden-field" in x for x in e["b"]["errors"]), e["b"]["errors"])

        # ── F. 未知能力被拒 ──
        f = await pg.evaluate("""async()=>window.openGateway.importCard({schema:'agi-capability/1',name:'bad3',capabilities:['wallet.transfer']})""")
        chk("未知/危险越界能力被拒", (not f["ok"]) and any("unknown-capability" in x for x in f["errors"]), f["errors"])

        # ── G. 合规能力卡导入 + 默认deny + 一键吊销 ──
        g = await pg.evaluate("""async()=>{
          const g=window.openGateway;
          const r=await g.importCard({schema:'agi-capability/1',name:'partner',capabilities:['memory.read'],scope:['notes'],
            humanAuthorization:{required:true,decisionBy:'human',revocable:true,default:'deny'}});
          const req=g.makeRequest(r.id,'read','测试');
          const rev=g.revoke(r.id);
          return {ok:r.ok, state:r.state, reqOk:!!req, reqVerified:req?req.agent.verified:null,
                  reqRisk:req?req.risk:null, revoked:rev.ok, isRevoked:g.isRevoked(r.id)};
        }""")
        chk("合规能力卡导入成功且状态declared", g["ok"] and g["state"]=="declared", g)
        chk("协商请求默认verified=false且读操作low风险", g["reqOk"] and g["reqVerified"] is False and g["reqRisk"]=="low", g)
        chk("一键吊销生效(前向失效)", g["revoked"] and g["isRevoked"], g)

        # ── H. 网关关闭时 post 一律丢弃 ──
        h = await pg.evaluate("""async()=>{
          const g=window.openGateway; g.setEnabled(false);
          const env=await g.makeEnvelope('me','ping',{x:1});
          return {hasCommit:!!env.commit, posted:g.post(env)};
        }""")
        chk("envelope含SHA256 commit", h["hasCommit"], h)
        chk("网关关闭时消息不广播", h["posted"] is False, h)

        # ── I. 宪法：新增接入模块/UI 本身不含算力来源字段 ──
        # 注意：app.html 内置节点配置里本就含端点（宪法1.1已承认前台技术暴露），
        # 此处只校验【本轮新增的 OpenGateway 模块 + M11 UI】未引入任何算力来源泄露。
        i = await pg.evaluate("""()=>{
          const html=document.documentElement.outerHTML;
          const start=html.indexOf('第85轮 · 无边界接入网关');
          const uiStart=html.indexOf('M11 · 无边界接入底座');
          const seg=(start>=0?html.slice(start,start+9000):'')+(uiStart>=0?html.slice(uiStart,uiStart+4000):'');
          const banned=['pollinations','openrouter','groq','CHANNELS_JSON','AUTH_TOKEN','api.groq.com'];
          return {found:banned.filter(k=>seg.indexOf(k)>=0), hasModule:start>=0, hasUI:uiStart>=0};
        }""")
        chk("新增接入模块+UI未引入算力来源字段", i["hasModule"] and i["hasUI"] and len(i["found"])==0, i)

        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

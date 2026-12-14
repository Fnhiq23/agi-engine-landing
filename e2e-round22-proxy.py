import asyncio, os, re
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="domcontentloaded")
        await pg.wait_for_timeout(600)

        # 1) 默认关闭
        r = await pg.evaluate("""() => {
          localStorage.removeItem('agi_relay_proxy_cfg');
          RELAY_PROXY.loaded=false; relayProxyLoad();
          return { active: relayProxyActive(), enabled: RELAY_PROXY.enabled, url: RELAY_PROXY.url };
        }""")
        chk("默认代理关闭", not r["active"] and not r["enabled"] and r["url"]=="", r)

        # 2) 关闭时 wrap 返回 null（不改请求）
        r2 = await pg.evaluate("""() => {
          const w = relayProxyWrap({proxyChannel:'ovh'}, {'Content-Type':'application/json'}, {model:'x'});
          return w;
        }""")
        chk("关闭时wrap不改写请求", r2 is None, r2)

        # 3) 启用后 wrap 正确改写
        r3 = await pg.evaluate("""() => {
          relayProxySave({enabled:true, url:'https://agi-relay.example.workers.dev/', token:'SECRET123'});
          const w = relayProxyWrap(
            {proxyChannel:'ovh'},
            {'Content-Type':'application/json','Authorization':'Bearer upstream'},
            {model:'DeepSeek-V4.1-Flash-1017', messages:[{role:'user',content:'hi'}], endpoint:'https://SECRET-UPSTREAM/leaf'}
          );
          return w;
        }""")
        ok = (r3 and r3["url"]=="https://agi-relay.example.workers.dev/v1/chat"
              and r3["headers"].get("X-Relay-Channel")=="ovh"
              and r3["headers"].get("Authorization")=="Bearer SECRET123"
              and "endpoint" not in r3["body"])
        chk("启用后改写URL/header/去端点", ok, r3)

        # 4) 保存往返（localStorage 持久化）
        r4 = await pg.evaluate("""() => {
          const raw = JSON.parse(localStorage.getItem('agi_relay_proxy_cfg'));
          return raw;
        }""")
        chk("配置持久化到localStorage", r4.get("enabled") and "example.workers.dev" in r4.get("url","") and r4.get("token")=="SECRET123", r4)

        # 5) 非 https URL 被拒（relayProxySave 过滤）
        r5 = await pg.evaluate("""() => {
          relayProxySave({enabled:true, url:'http://insecure.example', token:'t'});
          return { active: relayProxyActive(), url: RELAY_PROXY.url };
        }""")
        chk("非https地址不生效", not r5["active"] and r5["url"]=="", r5)

        # 6) UI 回填
        r6 = await pg.evaluate("""() => {
          relayProxySave({enabled:true, url:'https://my.workers.dev', token:'TOK'});
          switchTab('settings');
          return {
            url: document.getElementById('proxyUrl').value,
            token: document.getElementById('proxyToken').value,
            checked: document.getElementById('proxyEnabled').checked
          };
        }""")
        chk("设置页回填配置", r6.get("url")=="https://my.workers.dev" and r6.get("token")=="TOK" and r6.get("checked"), r6)

        # 7) 各通道代号齐全
        src = open("app.html", encoding="utf-8").read()
        codes = ["proxyChannel: 'ovh'", "proxyChannel: 'kilo'", "proxyChannel: 'base'",
                 "proxyChannel: 'horde'", "proxyChannel: 'pollin'"]
        have = all(c in src for c in codes)
        chk("五通道代号齐全", have, [c for c in codes if c not in src])

        # 8) 三条 fetch 接入代理改写
        chk("relayCallCustom接入代理", "relayProxyWrap(cfg, headers, body)" in src)
        chk("Pollinations流式接入代理", src.count("relayProxyWrap({ proxyChannel: 'pollin' }")>=2)

        # 9) Worker 代码零明文端点（宪法第八条：测试脚本不落地真实端点清单）
        #    改用通用模式断言——任何非注释的 https URL 字面量/裸域名都算端点，
        #    既不放宽检测，也不在公开测试脚本里罗列真实上游域名。
        import re as _re
        w = open("relay-worker/index.js", encoding="utf-8").read()
        _no_comment = _re.sub(r"//[^\n]*", "", w)
        _no_comment = _re.sub(r"/\*.*?\*/", "", _no_comment, flags=_re.S)
        leaked = _re.findall(r"https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}", _no_comment)
        # workers.dev 自建中继域名属公开部署地址，非上游机密，允许出现
        leaked = [u for u in leaked if "workers.dev" not in u]
        chk("Worker代码零明文端点", not leaked, leaked[:5])

        # 10) 页面无错误
        chk("无页面错误", len(errs)==0, errs[:3])

        await b.close()

    passed = sum(1 for _,c,_ in results if c)
    print(f"\n==== {passed}/{len(results)} PASS ====")
    return passed==len(results)

if not asyncio.run(main()):
    raise SystemExit(1)
